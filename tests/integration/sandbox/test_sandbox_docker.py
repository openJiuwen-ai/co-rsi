# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Opt-in real Docker boundary checks using an explicitly prepared local image.

CORSI_SANDBOX_TEST_IMAGE must provide /opt/corsi-env/bin/python (stdlib suffices).
No image is pulled and no model provider is contacted by this test.
"""

import base64
import json
import os
import time
import uuid

import pytest

from corsi.substrate.sandbox.broker import Broker
from corsi.substrate.sandbox.docker_api import DockerAPI, DockerError
from corsi.substrate.sandbox.payload import decode_files
from tests.support.container_cleanup import assert_outer_timeout_cleanup


@pytest.mark.skipif(
    not os.environ.get("CORSI_SANDBOX_TEST_IMAGE"),
    reason="Requires an explicit local sandbox test image",
)
def test_real_container_network_credentials_readonly_gateway_and_cleanup(tmp_path):
    image = os.environ["CORSI_SANDBOX_TEST_IMAGE"]
    engine = DockerAPI()
    from urllib.parse import quote

    image_id = engine.json("GET", "/images/" + quote(image, safe="") + "/json")["Id"]
    provider = "corsi-sb-provider-" + uuid.uuid4().hex
    marker = "synthetic-gateway-secret"
    code = """from http.server import BaseHTTPRequestHandler, HTTPServer
import json
class Handler(BaseHTTPRequestHandler):
 def log_message(self, *args): pass
 def do_POST(self):
  assert self.headers['Authorization'] == 'Bearer synthetic-gateway-secret'
  self.rfile.read(int(self.headers['Content-Length']))
  body=json.dumps({'model':'fixture','choices':[{'finish_reason':'stop','message':{'content':'ok'}}], 'usage':{'prompt_tokens':4,'completion_tokens':2,'total_tokens':6}}).encode()
  self.send_response(200); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
HTTPServer(('0.0.0.0',8080),Handler).serve_forever()
"""
    engine.json(
        "POST",
        "/containers/create?name=" + provider,
        dict(
            Image=image_id,
            Entrypoint=["/opt/corsi-env/bin/python", "-u", "-c", code],
            Cmd=[],
            HostConfig=dict(NetworkMode="bridge", ReadonlyRootfs=True, CapDrop=["ALL"]),
            Labels={"corsi.acceptance": provider},
        ),
    )
    broker = None
    try:
        engine.json("POST", f"/containers/{provider}/start")
        address = engine.json("GET", f"/containers/{provider}/json")["NetworkSettings"]["Networks"][
            "bridge"
        ]["IPAddress"]
        gateway = dict(
            llm=dict(
                api_key=marker,
                base_url=f"http://{address}:8080/v1",
                model_name="fixture",
                max_tokens=16,
            ),
            max_calls=2,
            timeout=3,
        )
        broker = Broker(
            tmp_path,
            "acceptance-only-auth-secret-" * 2,
            {"fixture": gateway},
            [image],
            engine=engine,
        )
        task_code = """import os, pathlib, socket, urllib.request, json
assert not pathlib.Path('/var/run/docker.sock').exists()
assert os.environ['OPENAI_API_KEY'] == 'task-local-placeholder'
assert pathlib.Path('input.txt').read_text() == 'input'
try:
 connection=socket.create_connection((UPSTREAM,8080),1)
except OSError:
 direct=False
else:
 connection.close(); direct=True
assert not direct, 'Task reached upstream without gateway'
req=urllib.request.Request('http://model-egress:8080/v1/chat/completions',json.dumps({'messages':[{'role':'user','content':'hello'}]}).encode(),{'Content-Type':'application/json'})
response=json.load(urllib.request.urlopen(req,timeout=5))
pathlib.Path('output.json').write_text(json.dumps({'gateway':response['choices'][0]['message']['content'],'direct':direct}))
print('completed')
""".replace("UPSTREAM", repr(address))
        payload = dict(
            run_id="docker-acceptance",
            execution_id=uuid.uuid4().hex,
            task_id="one",
            profile="container",
            deadline=time.time() + 30,
            image=image,
            argv=["/opt/corsi-env/bin/python", "-c", task_code],
            files={"input.txt": base64.b64encode(b"input").decode()},
            result_paths=["output.json"],
            gateway_ref="fixture",
        )
        created = broker.create(payload)
        resources = created["resources"]
        task_info = engine.json("GET", f"/containers/{resources['task']}/json")
        assert task_info["Mounts"] == []
        gateway_info = engine.json("GET", f"/containers/{resources['gateway']}/json")
        assert gateway_info["HostConfig"]["ReadonlyRootfs"]
        probe = engine.json(
            "POST",
            f"/containers/{resources['gateway']}/exec",
            dict(
                Cmd=[
                    "/opt/corsi-env/bin/python",
                    "-c",
                    "from pathlib import Path; Path('/rootfs-probe').write_text('denied')",
                ],
                AttachStdout=True,
                AttachStderr=True,
            ),
        )["Id"]
        engine.request("POST", f"/exec/{probe}/start", dict(Detach=False, Tty=False))
        assert engine.json("GET", f"/exec/{probe}/json")["ExitCode"] != 0
        broker.start(payload["run_id"], payload["execution_id"])
        for _ in range(150):
            result = broker.wait(payload["run_id"], payload["execution_id"])
            if "result" in result:
                break
            time.sleep(0.1)
        else:
            pytest.fail("Sandbox task did not finish")
        assert result["result"]["exit_code"] == 0
        assert json.loads(decode_files(result["result"]["files"])["output.json"]) == dict(
            gateway="ok", direct=False
        )
        audit = json.loads(decode_files(result["result"]["audit"])["corsi-gateway-audit.json"])
        assert audit["records"][0]["usage"]["total_tokens"] == 6
        assert broker.delete(payload["run_id"], payload["execution_id"])["cleanup_confirmed"]
        for role, name in resources.items():
            with pytest.raises(DockerError) as error:
                engine.json(
                    "GET", f"/networks/{name}" if role == "network" else f"/containers/{name}/json"
                )
            assert error.value.status == 404
    finally:
        if broker is not None:
            for path in tmp_path.glob("*.json"):
                record = json.loads(path.read_text())
                broker.delete(record["run_id"], record["execution_id"])
        # The fixture creates this exact provider and verifies its label before deletion.
        info = engine.json("GET", f"/containers/{provider}/json")
        assert info["Config"]["Labels"]["corsi.acceptance"] == provider
        engine.request("DELETE", f"/containers/{provider}?force=1&v=1")


@pytest.mark.parametrize("defect", ["stale", "overlap"])
def test_external_edit_bridge_rejects_invalid_results_before_writeback(tmp_path, monkeypatch, defect):
    import base64
    from types import SimpleNamespace

    from corsi.substrate.sandbox.agentic import execute_edit

    root = tmp_path / "edit"
    (root / "workspace").mkdir(parents=True)
    (root / "state").mkdir()
    original = root / "workspace/main.py"
    original.write_text("before")
    records = {}
    context = SimpleNamespace(
        config={"run_id": "edit-test"},
        call_id="edit-task",
        record=lambda name, value: records.setdefault(name, value),
    )

    def execute(request):
        audit = base64.b64encode(b'{"violations":[],"records":[]}').decode()
        return dict(
            run_id=request["run_id"],
            execution_id="old-execution" if defect == "stale" else request["execution_id"],
            task_id=request["task_id"],
            cleanup_confirmed=True,
            result=dict(
                timed_out=False,
                exit_code=0,
                audit={"corsi-gateway-audit.json": audit},
                files={"workspace/main.py": "YWZ0ZXI=", "workspace/main.py/child": "YmFk"},
            ),
        )

    monkeypatch.setattr(
        "corsi.substrate.sandbox.agentic.client_from_environment", lambda: SimpleNamespace(execute=execute)
    )
    reason = "different sandbox execution" if defect == "stale" else "overlapping files"
    with pytest.raises(ValueError, match=reason):
        execute_edit(
            dict(timeout=20, sandbox=dict(image="test", gateway_ref="fixture")),
            dict(argv=["editor"], workspace=str(root / "workspace"), stdin=None),
            root,
            context,
        )
    assert original.read_text() == "before"


@pytest.mark.skipif(
    not os.environ.get("CORSI_SANDBOX_TEST_IMAGE"),
    reason="Requires an explicit local sandbox test image",
)
def test_external_edit_bridge_roundtrip(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from corsi.substrate.sandbox.agentic import execute_edit
    from corsi.substrate.sandbox.client import BrokerClient
    from tests.support.sandbox_broker import service

    image = os.environ["CORSI_SANDBOX_TEST_IMAGE"]
    secret = "acceptance-edit-auth-secret-" * 2
    broker = Broker(
        tmp_path / "broker",
        secret,
        {
            "fixture": dict(
                llm=dict(
                    api_key="synthetic",
                    base_url="http://127.0.0.1:9/v1",
                    model_name="fixture",
                    max_tokens=16,
                ),
                max_calls=2,
                timeout=1,
            )
        },
        [image],
    )
    root = tmp_path / "edit"
    (root / "workspace").mkdir(parents=True)
    (root / "state").mkdir()
    (root / "workspace/main.py").write_text("before")
    (root / "state/TASK.md").write_text("WORKSPACE: " + str(root / "workspace"))
    records = {}
    context = SimpleNamespace(
        config={"run_id": "edit-test"},
        call_id="edit-task",
        record=lambda name, value: records.setdefault(name, value),
    )
    command = dict(
        argv=[
            "/opt/corsi-env/bin/python",
            "-c",
            "from pathlib import Path; assert Path('../state/TASK.md').read_text() == 'WORKSPACE: /tmp/task/workspace'; Path('main.py').write_text('after'); print('edit complete')",
        ],
        workspace=str(root / "workspace"),
        stdin=None,
    )
    try:
        with service(broker) as url:
            monkeypatch.setattr(
                "corsi.substrate.sandbox.agentic.client_from_environment",
                lambda: BrokerClient(url, secret),
            )
            result = execute_edit(
                dict(timeout=20, sandbox=dict(image=image, gateway_ref="fixture")),
                command,
                root,
                context,
            )
        assert result["status"] == "completed"
        assert (root / "workspace/main.py").read_text() == "after"
        assert "edit complete" in (root / "state/agent.log").read_text()
        assert records["agentic-sandbox"]["cleanup_confirmed"]
        assert records["agentic-gateway-usage"]["records"] == []
    finally:
        for path in (tmp_path / "broker").glob("*.json"):
            record = json.loads(path.read_text())
            broker.delete(record["run_id"], record["execution_id"])


@pytest.mark.skipif(
    not os.environ.get("CORSI_SANDBOX_TEST_IMAGE"),
    reason="Requires an explicit local sandbox test image",
)
def test_outer_worker_timeout_reconciles_container_before_return(tmp_path, monkeypatch):
    assert_outer_timeout_cleanup(
        tmp_path, monkeypatch, broker_type=Broker, image=os.environ["CORSI_SANDBOX_TEST_IMAGE"]
    )
