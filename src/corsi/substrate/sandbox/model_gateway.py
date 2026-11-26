# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Standalone per-task model gateway, executed outside the candidate container.

No CONNECT tunnel, arbitrary upstream path, credentials or audit write access is
exposed to the candidate. The controller retrieves the audit through Docker.
"""

import http.client
import json
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

LIMIT = 8 * 1024 * 1024


class Gateway:
    def __init__(self, config, audit_path):
        self.config, self.audit_path = config, Path(audit_path)
        self.lock = threading.Lock()
        self.audit = dict(records=[], violations=[], stopped=False)
        self.save()

    def save(self):
        temporary = self.audit_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.audit), encoding="utf-8")
        temporary.replace(self.audit_path)
        if os.environ.get("CORSI_GATEWAY_AUDIT_STDOUT") == "1":
            print(json.dumps({"corsi_gateway_audit": self.audit}), flush=True)

    def reject(self, reason):
        with self.lock:
            if len(self.audit["violations"]) < 20:
                self.audit["violations"].append(reason)
            self.audit["stopped"] = True
            self.save()

    def invoke(self, request):
        with self.lock:
            if self.audit["stopped"] or len(self.audit["records"]) >= self.config["max_calls"]:
                raise ValueError("Trusted model request budget exhausted or gateway stopped")
            # Candidate controls task messages and tool interfaces, never routing,
            # model identity, output budget, reasoning mode or multiplicity.
            allowed = {
                "messages",
                "tools",
                "tool_choice",
                "parallel_tool_calls",
                "temperature",
                "top_p",
                "stop",
                "response_format",
                "seed",
                "presence_penalty",
                "frequency_penalty",
            }
            if not isinstance(request, dict) or not isinstance(request.get("messages"), list):
                raise ValueError("Invalid chat request")
            if (
                set(request)
                - allowed
                - {
                    "model",
                    "max_tokens",
                    "max_completion_tokens",
                    "reasoning_effort",
                    "stream",
                    "n",
                }
            ):
                raise ValueError("Unsupported model request fields")
            if request.get("stream") or request.get("n", 1) != 1:
                raise ValueError("Streaming and multiple completions are disabled")
            body = {key: value for key, value in request.items() if key in allowed}
            body.update(
                model=self.config["llm"]["model_name"],
                max_tokens=self.config["llm"]["max_tokens"],
                stream=False,
            )
            if "reasoning_effort" in self.config["llm"]:
                body["reasoning_effort"] = self.config["llm"]["reasoning_effort"]
            record = dict(model=body["model"], usage=None, error="incomplete model request")
            self.audit["records"].append(record)
            self.save()
            # Serial requests make the reservation and observed counters atomic.
            try:
                parsed = urlsplit(self.config["llm"]["base_url"])
                cls = (
                    http.client.HTTPSConnection
                    if parsed.scheme == "https"
                    else http.client.HTTPConnection
                )
                connection = cls(parsed.hostname, parsed.port, timeout=self.config["timeout"])
                try:
                    path = parsed.path.rstrip("/") + "/chat/completions"
                    connection.request(
                        "POST",
                        path,
                        json.dumps(body).encode(),
                        {
                            "Content-Type": "application/json",
                            "Authorization": "Bearer " + self.config["llm"]["api_key"],
                        },
                    )
                    response = connection.getresponse()
                    status, raw = response.status, response.read(LIMIT + 1)
                finally:
                    connection.close()
                if len(raw) > LIMIT:
                    raise ValueError("Model response exceeds bound")
                value = json.loads(raw)
                usage = value.get("usage", {})
                fields = ("prompt_tokens", "completion_tokens", "total_tokens")
                valid = isinstance(usage, dict) and all(
                    type(usage.get(k)) is int and usage[k] >= 0 for k in fields
                )
                valid = (
                    valid
                    and usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]
                )
                record["usage"] = usage if valid else None
                if not valid:
                    record["warning"] = "usage_unknown"
                    logging.getLogger(__name__).warning(
                        "usage_unknown: model gateway received incomplete usage"
                    )
                choices = value.get("choices", [])
                finish = (
                    choices[0].get("finish_reason")
                    if choices and isinstance(choices[0], dict)
                    else None
                )
                record.update(finish_reason=finish, status_code=status)
                record["error"] = (
                    "Model HTTP " + str(status)
                    if status != 200
                    else "Model generation did not complete: " + str(finish)
                    if finish not in ("stop", "tool_calls")
                    else None
                )
                if record["error"]:
                    self.audit["stopped"] = True
                self.save()
                # Provider error bodies may contain request diagnostics/secrets.
                if status != 200:
                    return (
                        status,
                        b'{"error":{"message":"Upstream model request failed","type":"gateway_error"}}',
                    )
                return status, raw
            except Exception:
                record["error"] = "Model transport/protocol failure"
                self.audit["stopped"] = True
                self.save()
                return 502, b'{"error":{"message":"Model gateway failed","type":"gateway_error"}}'


def handler(gateway):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            try:
                if self.path != "/v1/chat/completions" or self.headers.get("Transfer-Encoding"):
                    raise ValueError("Only chat completions are permitted")
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= LIMIT:
                    raise ValueError("Invalid model request size")
                status, raw = gateway.invoke(json.loads(self.rfile.read(size)))
            except (ValueError, TypeError):
                gateway.reject("Invalid request or trusted model budget exhausted")
                status, raw = (
                    403,
                    b'{"error":{"message":"Trusted model policy rejected request","type":"gateway_policy"}}',
                )
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            try:
                self.wfile.write(raw)
            except OSError:
                pass

        def do_CONNECT(self):
            gateway.reject("CONNECT is forbidden")
            self.send_error(403)

        def do_GET(self):
            self.send_error(403)

    return Handler


def main():
    config = json.loads(os.environ.pop("CORSI_GATEWAY_CONFIG"))
    gateway = Gateway(config, "/tmp/corsi-gateway-audit.json")
    with ThreadingHTTPServer(("model-egress", 8080), handler(gateway)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
