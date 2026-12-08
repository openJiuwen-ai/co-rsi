# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Local HTTP model fixture for native Agent process behavior tests."""

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@contextmanager
def provider(
    *,
    editing=False,
    shell_command=None,
    failures=0,
    failure_status=500,
    failure_code=None,
    transform=None,
    observe_request=None,
    observe_headers=None,
    host="127.0.0.1",
    document_requests=None,
    document_response=None,
):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/v1/document" and document_requests is not None:
                document_requests.append((body, self.headers.get("Authorization")))
                status, result = (
                    document_response(body)
                    if document_response
                    else (
                        200,
                        {
                            "overall_success": True,
                            "semanticDocument": "Retrieved page evidence",
                        },
                    )
                )
                payload = json.dumps(result).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            requests.append({**body, "_test_path": self.path})
            if observe_request is not None:
                observe_request(body)
            if observe_headers is not None:
                observe_headers(self.headers)
            if len(requests) <= failures:
                payload = json.dumps(
                    {
                        "error": {
                            "message": "injected transport uncertainty",
                            "type": "server_error",
                            "code": failure_code,
                        }
                    }
                ).encode()
                self.send_response(failure_status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            tool_done = any(message["role"] == "tool" for message in body.get("messages", []))
            message = {"role": "assistant", "content": "42"}
            finish = "stop"
            if editing and not tool_done:
                message = {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "edit-1",
                            "type": "function",
                            "function": {
                                "name": "write_file",
                                "arguments": json.dumps({"path": "editable.txt", "content": "updated"}),
                            },
                        }
                    ],
                }
                finish = "tool_calls"
            if shell_command is not None and not tool_done:
                message = {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "shell-1",
                            "type": "function",
                            "function": {
                                "name": "shell",
                                "arguments": json.dumps({"command": shell_command}),
                            },
                        }
                    ],
                }
                finish = "tool_calls"
            response = {
                "id": "local-test",
                "object": "chat.completion",
                "created": 1,
                "model": "local-test",
                "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6},
            }
            if transform is not None:
                transform(response)
            payload = json.dumps(response).encode()
            streaming = body.get("stream") and "choices" in response
            if streaming:
                choice = response["choices"][0]
                delta = dict(choice["message"])
                if "tool_calls" in delta:
                    delta["tool_calls"] = [dict(tool, index=index) for index, tool in enumerate(delta["tool_calls"])]
                chunk = dict(
                    response,
                    object="chat.completion.chunk",
                    choices=[dict(index=0, delta=delta, finish_reason=choice["finish_reason"])],
                )
                payload = b"data: " + json.dumps(chunk).encode() + b"\n\ndata: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream" if streaming else "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            try:
                self.wfile.write(payload)
            except BrokenPipeError:
                pass

    server = ThreadingHTTPServer((host, 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    try:
        yield (
            {
                "api_key": "local-test-key",
                "base_url": f"http://127.0.0.1:{server.server_port}/v1",
                "model_name": "local-test",
                "max_tokens": 128,
            },
            requests,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
