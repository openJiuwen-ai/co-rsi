# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Attach shared assistant and dataset workflows to the durable Agent service."""

import json
import threading
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlunsplit
from urllib.request import ProxyHandler, Request, build_opener

_RECEIPT_LOCK = threading.RLock()


def save_receipt(receipt, state):
    """Publish atomically, tolerating short Windows reads from status polling."""
    with _RECEIPT_LOCK:
        temporary = receipt.with_suffix(f".{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            for attempt in range(10):
                try:
                    temporary.replace(receipt)
                    return
                except PermissionError:
                    if attempt == 9:
                        raise
                    time.sleep(0.02)
        finally:
            temporary.unlink(missing_ok=True)


class AgentClient:
    def __init__(self, root, port=8081):
        self.root, self.port = Path(root).resolve(), port
        self.token_file = self.root / "local_runs/.rsi_lab/agent-service/token"
        self.opener = build_opener(ProxyHandler({}))

    def request(self, path, body=None):
        token = self.token_file.read_text(encoding="ascii")
        request = Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        )
        try:
            with self.opener.open(request, timeout=10) as response:
                result = json.load(response)
        except HTTPError as error:
            with error:
                result = json.load(error)
        if not result.get("success"):
            raise RuntimeError(result.get("error", "Agent 请求失败"))
        return result

    def ready(self):
        try:
            return self.request("/health").get("root") == str(self.root)
        except (OSError, URLError, ValueError):
            return False

    def wait_ready(self, process):
        for _ in range(100):
            if self.ready():
                return
            if process.poll() is not None:
                raise RuntimeError("Agent 服务启动失败，请核对端口及启动日志")
            time.sleep(0.1)
        raise RuntimeError("Agent 服务启动超时")

    def launch(self, directory, _gateway_port=0, *, action="run"):
        """Wait for an idempotent task; the Agent process survives this caller."""
        directory = Path(directory)
        receipt = directory / "agent-session.json"
        with _RECEIPT_LOCK:
            prior = json.loads(receipt.read_text(encoding="utf-8")) if receipt.is_file() else {}
        if action != "cancel" and (directory / "native-session.json").is_file() and not prior:
            raise RuntimeError("该助手会话由 WorkSwarm 创建，请在原入口继续或新建独立任务")
        if action != "cancel" and (directory / "cancel.request").exists():
            return 130
        if action == "cancel":
            if not prior.get("task_id"):
                return 0
            task = self.request("/cancel", {"id": prior["task_id"]})["task"]
        else:
            payload = dict(
                directory=str(directory),
                action=action,
                request=(directory / "request.txt").read_text(encoding="utf-8"),
            )
            task = self.request("/tasks", payload)["task"]
        while True:
            state = dict(
                provider="standalone",
                project_id=directory.name,
                session_id=task.get("session_id"),
                task_id=task["id"],
                title="RSI Lab Agent",
                progress="Agent 正在执行" if task["code"] is None else "Agent 任务已结束",
            )
            save_receipt(receipt, state)
            if task["code"] is not None:
                if task.get("error"):
                    raise RuntimeError(task["error"])
                return 0 if action == "cancel" and task["code"] == 130 else task["code"]
            if (directory / "cancel.request").exists() and task["status"] != "cancelling":
                task = self.request("/cancel", {"id": task["id"]})["task"]
            time.sleep(0.3)
            task_url = urlunsplit(("", "", "/task", urlencode({"id": task["id"]}), ""))
            task = self.request(task_url)["task"]
