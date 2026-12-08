# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Standalone entry: python -m apps.rsi_lab.server --root <existing checkout>."""

import argparse
import importlib.util
import logging
import mimetypes
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qsl, unquote

from .http import JsonHandler, LocalServer

APP = Path(__file__).resolve().parent
LOGGER = logging.getLogger(__name__)


def load_api():
    path = APP / "tools/rsi_lab_api.py"
    spec = importlib.util.spec_from_file_location("standalone_lab_api", path)
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    return api


def make_server(root, port=8080, *, launcher=None):
    """Serve exactly one workspace using the same dispatcher as the plugin."""
    api = load_api()
    root = api.load_core().resolve_platform_root(root)
    ownership = api.load_ownership()
    ownership.acquire(root)

    class Handler(JsonHandler):
        def route(self, method, parsed, body):
            if parsed.path.startswith("/api/"):
                query = dict(parse_qsl(parsed.query))
                for params in (query, body):
                    if params.get("root") and Path(params["root"]).resolve() != root:
                        raise ValueError("该服务绑定了其他工作区，请使用页面默认目录或以 --root 重新启动服务")
                result = api.dispatch(
                    method, parsed.path, query, body,
                    default_root=str(root), native_agent=server.agent_launcher,
                )
                if parsed.path == "/api/meta":
                    result["runtime"] = "standalone"
                    result["capabilities"] = {"assistant": server.agent_enabled, "dataset_agent": server.agent_enabled}
                self.reply(result, 200 if result.get("success") else 400)
                return
            if method != "GET":
                self.reply(dict(success=False, error="未知接口"), 404)
                return
            relative = unquote(parsed.path).lstrip("/") or "index.html"
            if relative == "host-bridge.js":
                relative = "standalone-bridge.js"
            target = (APP / "frontend" / relative).resolve()
            if not target.is_relative_to((APP / "frontend").resolve()) or not target.is_file():
                self.reply(dict(success=False, error="文件不存在"), 404)
                return
            mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            self.bytes(target.read_bytes(), mime)

    server = LocalServer(("127.0.0.1", port), Handler)
    server.api, server.root = api, root

    def unavailable(*_args, **_kwargs):
        raise RuntimeError("Agent 服务未启用，请重新启动并移除 --no-agent")

    server.agent_launcher = launcher or unavailable
    server.agent_enabled = launcher is not None
    return server


def main():
    parser = argparse.ArgumentParser(description="Start standalone RSI Lab in your browser")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--agent-port", type=int, default=8081)
    parser.add_argument("--no-agent", action="store_true", help="Explicitly disable Agent features")
    parser.add_argument("--agent-command", help="JSON argv array for the Agent executable; defaults to codex")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from .agent_client import AgentClient
    agent = None
    # Bind ownership before launching a second service or changing any job state.
    server = make_server(args.root, args.port)
    try:
        if not args.no_agent:
            command = [
                sys.executable, "-m", "apps.rsi_lab.agent_service",
                "--root", str(server.root), "--port", str(args.agent_port),
            ]
            if args.agent_command:
                command += ["--command", args.agent_command]
            client = AgentClient(server.root, args.agent_port)
            if not client.ready():
                agent = subprocess.Popen(
                    command, cwd=APP.parents[1], start_new_session=os.name != "nt",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                )
                client.wait_ready(agent)
            server.agent_launcher = client.launch
            server.agent_enabled = True
        LOGGER.info("RSI Lab: http://127.0.0.1:%s  root=%s", server.server_port, server.root)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        server.api.load_ownership().release_all()
        # The Agent service deliberately survives a Web restart. Stop it explicitly
        # through its authenticated shutdown endpoint when no task is running.


if __name__ == "__main__":
    main()
