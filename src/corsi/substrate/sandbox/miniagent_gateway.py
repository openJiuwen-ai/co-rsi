# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Serve MiniAgent model requests and configured document service calls."""

import hmac
import json
import os
import secrets
import signal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import httpx

from corsi.adapters.shared.request_options import uses_responses
from corsi.agents.miniagent.profiles.benchmark_runtime.model_gateway import Gateway, handler
from corsi.substrate.sandbox.responses_gateway import ResponsesGateway


def model_protocol(llm):
    return "responses" if uses_responses(
        llm.get("model_api", "auto"), llm.get("model_name", ""),
    ) else "chat_completions"


def client_settings(llm, base_url, token):
    return {
        "base_url": base_url,
        "api_key": token,
        "model_name": llm.get("model_name", "").removeprefix("openai/"),
        "protocol": model_protocol(llm),
        "llm_max_retries": llm.get("llm_max_retries", 1),
    }


class MiniAgentGateway(ResponsesGateway):
    def __init__(self, config, audit_path=None):
        llm = dict(config["llm"])
        protocol = model_protocol(llm)
        llm["model_name"] = llm["model_name"].removeprefix("openai/")
        responses = protocol == "responses"
        path = "/v1/responses" if responses else "/v1/chat/completions"
        super().__init__(dict(config, llm=llm, role="primary", request_path=path,
                              downstream_sse=responses, worker_responses=responses), audit_path)

    def _invoke(self, request, *, start_stream, observe_chunk):
        method = ResponsesGateway if self.config["downstream_sse"] else Gateway
        return method._invoke(self, request, start_stream=start_stream, observe_chunk=observe_chunk)


def request_handler(gateway, token):
    model_handler = handler(gateway)
    web = gateway.config.get("web") or {}
    web_routes = {}
    for name, option in (("web_fetch", "fetch_url"), ("web_search", "search_url")):
        address = web.get(option)
        if not address:
            continue
        url = urlsplit(address)
        if (
            not url.hostname or url.username or url.password or url.query or url.fragment
            or (url.scheme != "https" and not (
                url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1", "host.docker.internal")
            ))
        ):
            raise ValueError(f"Invalid configured web.{option} endpoint")
        web_routes["/v1/web/" + name] = address

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            header = self.headers.get("Authorization", "").encode()
            if not hmac.compare_digest(header, ("Bearer " + token).encode()):
                self.send_error(403)
                return
            if self.path in web_routes:
                self.document_service(web_routes[self.path])
                return
            if self.path != gateway.config["request_path"]:
                self.send_error(404)
                return
            model_handler.do_POST(self)

        def document_service(self, address):
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 1024 * 1024:
                    raise ValueError("Invalid document request size")
                timeout = min(gateway.config["timeout"], 60)
                self.connection.settimeout(timeout)
                request = json.loads(self.rfile.read(size))
                key = web.get("api_key")
                headers = {"Authorization": f"Bearer {key}"} if key else {}
                with httpx.Client(timeout=timeout, trust_env=False) as client:
                    with client.stream("POST", address, json=request, headers=headers) as response:
                        response.raise_for_status()
                        result = bytearray()
                        for chunk in response.iter_bytes():
                            result.extend(chunk)
                            if len(result) > 8 * 1024 * 1024:
                                raise ValueError("Document service response exceeds bound")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(result)))
                self.end_headers()
                self.wfile.write(result)
            except (ValueError, OSError, httpx.HTTPError):
                self.send_error(502, "Document service failed")

    return Handler


def local_gateway(llm, max_calls, timeout, *, web=None, debug_llm_io=False, upstream_stream=False):
    upstream = dict(llm)
    upstream.setdefault("model_name", "")
    upstream["base_url"] = llm.get("base_url") or "https://api.openai.com/v1"
    upstream["api_key"] = llm.get("api_key") or ""
    upstream.setdefault("max_tokens", 4096)
    gateway = MiniAgentGateway(dict(
        llm=upstream, max_calls=max_calls, timeout=timeout, web=web,
        debug_llm_io=debug_llm_io, upstream_stream=upstream_stream, retry_upstream_timeout=True,
    ))
    token = secrets.token_urlsafe(32)
    server = ThreadingHTTPServer(("127.0.0.1", 0), request_handler(gateway, token))
    settings = client_settings(llm, f"http://127.0.0.1:{server.server_port}/v1", token)
    return gateway, server, settings


def main():
    config = json.loads(os.environ.pop("CORSI_GATEWAY_CONFIG"))
    gateway = MiniAgentGateway(config, "/tmp/corsi-gateway-audit.json")
    server = ThreadingHTTPServer(("0.0.0.0", 8080), request_handler(gateway, "task-local-placeholder"))

    def stop(*_):
        gateway.settle(1)
        raise SystemExit

    signal.signal(signal.SIGTERM, stop)
    with server:
        server.serve_forever()


if __name__ == "__main__":
    main()
