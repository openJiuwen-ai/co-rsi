# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for codex provider."""

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def events(text="answer", call=None):
    item = dict(
        type="message",
        id="msg_test",
        role="assistant",
        content=[dict(type="output_text", text=text)],
    )
    if call:
        item = dict(
            type="function_call",
            id="fc_test",
            call_id="call_test",
            name=call[0],
            arguments=json.dumps(call[1]),
        )
    values = [
        dict(type="response.created", response=dict(id="resp_test")),
        dict(type="response.output_item.done", item=item),
        dict(
            type="response.completed",
            response=dict(
                id="resp_test",
                status="completed",
                usage=dict(
                    input_tokens=20,
                    output_tokens=3,
                    total_tokens=23,
                    input_tokens_details=dict(cached_tokens=5),
                    output_tokens_details=dict(reasoning_tokens=1),
                ),
            ),
        ),
    ]
    return wire_events(*values)


def wire_events(*values):
    return b"".join(b"data: " + json.dumps(value).encode() + b"\n\n" for value in values)


@contextmanager
def serve(handler_type, host="127.0.0.1"):
    server = ThreadingHTTPServer((host, 0), handler_type)
    thread = threading.Thread(
        target=server.serve_forever, kwargs=dict(poll_interval=0.01), daemon=True
    )
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)


@contextmanager
def provider(replies, *, host="127.0.0.1"):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            requests.append(
                (self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            )
            raw = replies.pop(0) if replies else events("unexpected")
            if callable(raw):
                raw(self)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with serve(Handler, host=host) as url:
        yield url, requests
