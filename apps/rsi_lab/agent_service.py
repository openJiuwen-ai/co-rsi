# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Persistent local task service backed by a Codex CLI session per Lab task.

The configured executable speaks Codex exec's JSONL protocol. Credentials and
model selection remain in that executable's configuration, never in the browser.
"""

import argparse
import hashlib
import hmac
import json
import logging
import os
import secrets
import shutil
import signal
import sqlite3
import subprocess
import threading
from pathlib import Path
from urllib.parse import parse_qs

from .http import JsonHandler, LocalServer
from .server import load_api

LOGGER = logging.getLogger(__name__)


class Tasks:
    """Own durable sessions and idempotent requests; interrupted calls are not replayed."""

    def __init__(self, root, command=None):
        self.root = Path(root).resolve()
        self.directory = self.root / "local_runs/.rsi_lab/agent-service"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.processes = {}
        self.command = command or [shutil.which("codex") or "codex"]
        valid_argv = isinstance(self.command, list) and bool(self.command)
        if not valid_argv or not all(isinstance(item, str) and item for item in self.command):
            raise ValueError("Agent command 必须是非空 JSON argv 数组")
        self.db = sqlite3.connect(self.directory / "tasks.sqlite3", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE IF NOT EXISTS sessions (directory TEXT PRIMARY KEY, session_id TEXT)")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, directory TEXT, "
            "action TEXT, request TEXT, status TEXT, code INTEGER, error TEXT)"
        )
        self.db.execute(
            "UPDATE tasks SET status='interrupted', code=1, "
            "error='Agent 服务中断，请核对工作区后重新提交' "
            "WHERE status IN ('running','queued','cancelling')"
        )
        self.db.commit()

    def job(self, raw):
        directory = Path(raw).resolve()
        base = self.root / "local_runs/.rsi_lab"
        valid_name = len(directory.name) == 32 and all(c in "0123456789abcdef" for c in directory.name)
        workspace = directory / "workspace"
        valid_workspace = workspace.is_dir() and workspace.resolve().is_relative_to(directory)
        parents = (base / "experiment-assistant", base / "dataset-imports")
        if directory.parent not in parents or not valid_name or not valid_workspace:
            raise ValueError("无效的受管 Agent 任务目录")
        return directory

    def get(self, task_id):
        with self.lock:
            row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row is None:
                raise ValueError("Agent 任务不存在")
            result = dict(row)
            session = self.db.execute(
                "SELECT session_id FROM sessions WHERE directory=?",
                (row["directory"],),
            ).fetchone()
            result["session_id"] = session[0] if session else None
            return result

    def submit(self, raw, action, request):
        directory = self.job(raw)
        if action not in ("run", "revise", "repair") or not isinstance(request, str) or len(request) > 1_000_000:
            raise ValueError("无效的 Agent 请求")
        # Retrying after a lost HTTP response attaches to the same request.
        task_id = hashlib.sha256(json.dumps([str(directory), action, request], ensure_ascii=False).encode()).hexdigest()
        with self.lock:
            if self.db.execute("SELECT id FROM tasks WHERE id=?", (task_id,)).fetchone():
                return self.get(task_id)
            active = self.db.execute(
                "SELECT id FROM tasks WHERE directory=? AND status IN ('queued','running','cancelling')",
                (str(directory),),
            ).fetchone()
            if active:
                raise ValueError("该会话已有执行中的请求")
            interrupted = self.db.execute(
                "SELECT id FROM tasks WHERE directory=? AND status='interrupted'",
                (str(directory),),
            ).fetchone()
            if interrupted:
                raise ValueError("原 Agent 执行状态未知，请核对并停止原进程后新建任务")
            self.db.execute(
                "INSERT INTO tasks VALUES (?,?,?,?, 'queued',NULL,NULL)",
                (task_id, str(directory), action, request),
            )
            self.db.commit()
            threading.Thread(target=self.run, args=(task_id,), daemon=True).start()
            return self.get(task_id)

    def update(self, task_id, status, code=None, error=None):
        self.db.execute("UPDATE tasks SET status=?,code=?,error=? WHERE id=?", (status, code, error, task_id))
        self.db.commit()

    def run(self, task_id):
        task = self.get(task_id)
        directory = Path(task["directory"])
        code, error = 1, None
        try:
            argv = [*self.command, "exec", "--json", "--sandbox", "workspace-write", "--skip-git-repo-check"]
            if task["session_id"]:
                argv = [
                    *self.command,
                    "exec",
                    "--sandbox",
                    "workspace-write",
                    "resume",
                    "--json",
                    "--skip-git-repo-check",
                    task["session_id"],
                ]
            argv += ["-"]
            with self.lock:
                if self.get(task_id)["status"] == "cancelled":
                    return
                process = subprocess.Popen(
                    argv,
                    cwd=directory / "workspace",
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    start_new_session=os.name != "nt",
                )
                self.processes[task_id] = process
                self.update(task_id, "running")
            process.stdin.write(task["request"])
            process.stdin.close()
            with (directory / f"standalone-{task_id[:12]}.jsonl").open("w", encoding="utf-8") as log:
                for line in process.stdout:
                    log.write(line)
                    log.flush()
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if event.get("type") == "thread.started" and event.get("thread_id"):
                        with self.lock:
                            self.db.execute(
                                "INSERT OR REPLACE INTO sessions VALUES (?,?)",
                                (str(directory), event["thread_id"]),
                            )
                            self.db.commit()
            code = process.wait()
        except Exception as exc:
            error = str(exc)
        finally:
            with self.lock:
                process = self.processes.pop(task_id, None)
                if process and process.poll() is None:
                    process.kill()
                    process.wait()
                cancelled = self.get(task_id)["status"] in ("cancelled", "cancelling")
                status = "cancelled" if cancelled else "completed" if code == 0 else "failed"
                self.update(task_id, status, 130 if cancelled else code, error)

    def cancel(self, task_id):
        with self.lock:
            task = self.get(task_id)
            if task["status"] not in ("queued", "running", "cancelling"):
                return task
            process = self.processes.get(task_id)
            self.update(task_id, "cancelling" if process else "cancelled", None if process else 130)
            if process:
                # Terminate descendants as well: tool commands must not outlive cancellation.
                if os.name == "nt":
                    system_root = Path(os.environ.get("SystemRoot", "C:/Windows"))
                    taskkill = system_root / "System32" / "taskkill.exe"
                    subprocess.run(
                        [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                        capture_output=True,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        check=False,
                    )
                else:
                    os.killpg(process.pid, signal.SIGTERM)
            return self.get(task_id)


def make_server(root, port=8081, command=None):
    root = load_api().load_core().resolve_platform_root(root)
    # The listening port is bound before Tasks reconciles running records.
    server = LocalServer(("127.0.0.1", port), JsonHandler)
    try:
        api = load_api()
        ownership = api.load_ownership()
        ownership.acquire(root, "agent-service.lock")
        tasks = Tasks(root, command)
        token_file = tasks.directory / "token"
        if not token_file.exists():
            token_file.write_text(secrets.token_urlsafe(32), encoding="ascii")
            if os.name != "nt":
                token_file.chmod(0o600)
        token = token_file.read_text(encoding="ascii")

        class Handler(JsonHandler):
            def route(self, method, parsed, body):
                if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + token):
                    self.reply(dict(success=False, error="Agent 服务认证失败"), 403)
                    return
                if parsed.path == "/health" and method == "GET":
                    self.reply(dict(success=True, root=str(root)))
                elif parsed.path == "/tasks" and method == "POST":
                    task = tasks.submit(body["directory"], body["action"], body["request"])
                    self.reply(dict(success=True, task=task))
                elif parsed.path == "/task" and method == "GET":
                    self.reply(dict(success=True, task=tasks.get(parse_qs(parsed.query).get("id", [""])[0])))
                elif parsed.path == "/cancel" and method == "POST":
                    self.reply(dict(success=True, task=tasks.cancel(body["id"])))
                elif parsed.path == "/shutdown" and method == "POST":
                    with tasks.lock:
                        active = tasks.db.execute(
                            "SELECT id FROM tasks WHERE status IN ('queued','running','cancelling')"
                        ).fetchone()
                        if active:
                            raise ValueError("Agent 仍有任务执行中，请等待完成或先取消")
                        self.reply(dict(success=True))
                        threading.Thread(target=server.shutdown, daemon=True).start()
                else:
                    self.reply(dict(success=False, error="未知 Agent 接口"), 404)

        server.RequestHandlerClass = Handler
        server.tasks = tasks
        return server
    except Exception:
        server.server_close()
        raise


def main():
    parser = argparse.ArgumentParser(description="Persistent RSI Lab Agent service")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--command", help="JSON argv array; default: codex")
    parser.add_argument("--stop", action="store_true", help="Stop an idle Agent service")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.stop:
        from .agent_client import AgentClient

        AgentClient(args.root, args.port).request("/shutdown", {})
        return
    server = make_server(args.root, args.port, json.loads(args.command) if args.command else None)
    LOGGER.info("RSI Lab Agent: 127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
