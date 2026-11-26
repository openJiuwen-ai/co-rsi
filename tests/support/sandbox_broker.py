# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for sandbox broker."""

import base64
import io
import json
import tarfile
import threading
import time
from contextlib import contextmanager
from http.server import ThreadingHTTPServer

import pytest

from corsi.substrate.sandbox.broker import Broker
from corsi.substrate.sandbox.docker_api import DockerError
from corsi.substrate.sandbox.service import handler

SECRET = "test-broker-secret-" * 3


class NativeWorkerRecoveryProbe:
    def run(self, image, marker=None):
        import asyncio
        from pathlib import Path

        from corsi.adapters.workers.client import AgentClient

        worker = AgentClient(
            container_image=image, reasoning_effort="high", max_turns=1, timeout=30
        )
        result = asyncio.run(worker.invoke(instruction="Answer with 42."))
        if result["error"]:
            raise RuntimeError(result["error"])
        if marker is not None:
            Path(marker).write_text(result["sandbox"]["execution_id"])
            time.sleep(60)
        return result["output"].strip()


def request():
    return dict(
        run_id="run",
        execution_id="execution",
        task_id="task",
        profile="container",
        deadline=time.time() + 30,
        image="local:test",
        argv=["python", "-c", "print(1)"],
        files={"input.txt": base64.b64encode(b"input").decode()},
        result_paths=[],
        gateway_ref="model",
    )


def archive(name, data):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w") as tar:
        member = tarfile.TarInfo(name)
        member.size = len(data)
        tar.addfile(member, io.BytesIO(data))
    return output.getvalue()


class Engine:
    def __init__(self):
        self.resources, self.calls = {}, []
        self.conflict = False

    def json(self, method, path, body=None):
        raw = self.request(method, path, body)
        return json.loads(raw) if raw else {}

    def request(self, method, path, body=None, **kwargs):
        self.calls.append((method, path, body))
        if path.startswith("/images/"):
            return b'{"Id":"sha256:trusted-image"}'
        if path == "/networks/create":
            name = body["Name"]
            self.resources[name] = dict(Id=name + "-id", Labels=body["Labels"])
            return json.dumps(dict(Id=name + "-id")).encode()
        if path.startswith("/containers/create?name="):
            name = path.split("=", 1)[1]
            self.resources[name] = dict(
                Id=name + "-id",
                Config=body,
                State=dict(
                    Running=False, Status="created", ExitCode=0, Health=dict(Status="healthy")
                ),
            )
            return json.dumps(dict(Id=name + "-id")).encode()
        parts = path.split("/")
        name = parts[2].split("?", 1)[0]
        if name not in self.resources:
            raise DockerError(404)
        resource = self.resources[name]
        if method == "DELETE":
            if self.conflict:
                raise DockerError(409)
            del self.resources[name]
            return b""
        if path.endswith("/connect") or method == "PUT":
            return b""
        if path.endswith("/start"):
            resource["State"]["Status"] = "exited"
            if name.endswith("-gateway"):
                resource["State"]["Running"] = True
            return b""
        if path.endswith("/kill"):
            resource["State"].update(Running=False, Status="exited", ExitCode=137)
            return b""
        if "-gateway/logs?" in path:
            raw = (
                json.dumps(
                    dict(corsi_gateway_audit=dict(records=[], violations=[], stopped=False))
                ).encode()
                + b"\n"
            )
            return b"\x01\x00\x00\x00" + len(raw).to_bytes(4, "big") + raw
        if "logs?" in path:
            return b"\x01\x00\x00\x00\x00\x00\x00\x02ok"
        if "archive?" in path:
            return archive(
                "corsi-gateway-audit.json", b'{"records":[],"violations":[],"stopped":false}'
            )
        return json.dumps(resource).encode()


@pytest.fixture
def broker(tmp_path):
    return Broker(
        tmp_path,
        SECRET,
        {"model": dict(llm=dict(api_key="gateway-only-secret"))},
        ["local:test"],
        engine=Engine(),
    )


@contextmanager
def service(broker):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler(broker)) as server:
        worker = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join(timeout=5)
