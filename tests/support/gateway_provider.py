# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for gateway provider."""

import json
import threading
import urllib.request
from contextlib import contextmanager
from http.server import ThreadingHTTPServer

from corsi.agents.miniagent.profiles.benchmark_runtime.model_gateway import Gateway, handler


@contextmanager
def server(tmp_path, llm, max_calls=1, gateway_class=Gateway):
    gateway = gateway_class(
        dict(
            llm=dict(llm, model_name="fixed-task", max_tokens=512, reasoning_effort="high"),
            max_calls=max_calls,
            timeout=10,
        ),
        tmp_path / "audit.json",
    )
    with ThreadingHTTPServer(("127.0.0.1", 0), handler(gateway)) as service:
        thread = threading.Thread(target=service.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield gateway, "http://127.0.0.1:" + str(service.server_port)
        finally:
            service.shutdown()
            thread.join()


def call(url, data):
    request = urllib.request.Request(
        url + "/v1/chat/completions",
        json.dumps(data).encode(),
        {"Content-Type": "application/json"},
    )
    return json.loads(urllib.request.urlopen(request).read())


def body(**overrides):
    return dict(
        messages=[dict(role="user", content="Return 42")],
        model="candidate-override",
        max_tokens=999999,
        reasoning_effort="none",
        **overrides,
    )
