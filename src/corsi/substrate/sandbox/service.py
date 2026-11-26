# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Authenticated, finite HTTP control scope for a containerized Broker."""

import hmac
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .broker import Broker, BrokerUncertain, scope_token
from .payload import MAX_BYTES


def handler(broker):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            self.connection.settimeout(10)
            status = 200
            try:
                operation = self.path.removeprefix("/v1/")
                if self.path != "/v1/" + operation or operation not in {
                    "create",
                    "start",
                    "wait",
                    "logs",
                    "delete",
                    "health",
                }:
                    raise ValueError("Unsupported Broker operation")
                if self.headers.get("Transfer-Encoding"):
                    raise ValueError("Chunked control requests are not accepted")
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= MAX_BYTES * 2:
                    raise ValueError("Invalid Broker request size")
                request = json.loads(self.rfile.read(size))
                if not isinstance(request, dict):
                    raise ValueError("Expected Broker request object")
                run_id, execution_id = request.get("run_id"), request.get("execution_id")
                if any(
                    not isinstance(v, str) or not v or len(v) > 512 for v in (run_id, execution_id)
                ):
                    raise ValueError("Invalid Broker scope")
                expected = "Bearer " + scope_token(broker.secret, run_id, execution_id)
                if not hmac.compare_digest(self.headers.get("Authorization", ""), expected):
                    status, result = 403, dict(error="Broker authorization failed")
                elif operation == "create":
                    result = broker.create(request)
                elif operation == "health" and set(request) == {"run_id", "execution_id"}:
                    result = broker.health() if hasattr(broker, "health") else {}
                else:
                    if set(request) != {"run_id", "execution_id"}:
                        raise ValueError("Unexpected Broker control arguments")
                    result = getattr(broker, operation)(run_id, execution_id)
            except BrokerUncertain:
                status, result = (
                    409,
                    dict(error="Execution state is uncertain; reconcile owned resources"),
                )
            except TimeoutError:
                status, result = 408, dict(error="Sandbox deadline reached")
            except (ValueError, TypeError, KeyError):
                status, result = 400, dict(error="Invalid sandbox request")
            except Exception:
                status, result = (
                    503,
                    dict(error="Broker operation failed; retain execution identity"),
                )
            raw = json.dumps(result).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            try:
                self.wfile.write(raw)
            except OSError:
                pass  # The execution journal, not the response, owns the result.

    return Handler


def expire(broker, stopped):
    """A lost client cannot extend a persisted task deadline."""
    while not stopped.wait(0.2):
        for path in broker.directory.glob("*.json"):
            record = {}
            try:
                record = json.loads(path.read_text())
                if record["cleanup_confirmed"] or time.time() < record["deadline"]:
                    continue
                run_id, execution_id = record["run_id"], record["execution_id"]
                if record["status"] in ("running", "starting"):
                    outcome = broker.wait(run_id, execution_id)
                    if "result" not in outcome:
                        continue
                broker.delete(run_id, execution_id)
            except Exception:
                # Missing business results must not leave an expired task alive.
                # delete still checks recorded ownership and confirms termination.
                try:
                    if record.get("deadline", float("inf")) <= time.time():
                        broker.delete(record["run_id"], record["execution_id"])
                except Exception:
                    continue


def main():
    configuration = json.loads(Path(os.environ["CORSI_BROKER_CONFIG"]).read_text())
    secret = Path(os.environ["CORSI_BROKER_SECRET_FILE"]).read_text().strip()
    broker = Broker(
        os.environ.get("CORSI_BROKER_STATE", "/state"),
        secret,
        configuration["gateways"],
        configuration["images"],
    )
    stopped = threading.Event()
    watcher = threading.Thread(target=expire, args=(broker, stopped), daemon=True)
    watcher.start()
    try:
        with ThreadingHTTPServer(
            (os.environ.get("CORSI_BROKER_BIND", "127.0.0.1"), 8081), handler(broker)
        ) as server:
            server.serve_forever()
    finally:
        stopped.set()
        watcher.join(timeout=10)


if __name__ == "__main__":
    main()
