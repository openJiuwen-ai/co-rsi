# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Broker protocol, ownership and crash windows; does not prove Docker isolation."""

import json

import pytest

from corsi.substrate.sandbox.broker import BrokerUncertain
from corsi.substrate.sandbox.client import BrokerClient, SandboxError
from corsi.substrate.sandbox.docker_api import DockerError
from tests.support.sandbox_broker import SECRET, Broker, Engine, request, service


@pytest.fixture
def broker(tmp_path):
    return Broker(
        tmp_path,
        SECRET,
        {"model": dict(llm=dict(api_key="gateway-only-secret"))},
        ["local:test"],
        engine=Engine(),
    )


def test_roundtrip_keeps_socket_and_key_out_of_task_and_cleans(broker):
    with service(broker) as url:
        result = BrokerClient(url, SECRET).execute(request())
    assert result["cleanup_confirmed"] and result["result"]["exit_code"] == 0
    assert not broker.engine.resources
    created = [
        body for _, path, body in broker.engine.calls if path.startswith("/containers/create")
    ]
    gateway, task = created
    assert gateway["HostConfig"]["ReadonlyRootfs"] is True
    assert "/tmp" in gateway["HostConfig"]["Tmpfs"]
    assert "gateway-only-secret" in json.dumps(gateway["Env"])
    assert "gateway-only-secret" not in json.dumps(task)
    assert not task["HostConfig"].get("Binds") and not task.get("Volumes")
    assert task["HostConfig"]["NetworkMode"].endswith("-network")
    assert "gateway-only-secret" not in "".join(
        p.read_text() for p in broker.directory.glob("*.json")
    )


def test_repeated_create_reuses_resource_and_conflicting_body_fails(broker):
    payload = request()
    first = broker.create(payload)
    count = len(broker.engine.calls)
    assert broker.create(payload) == first
    assert len(broker.engine.calls) == count
    with pytest.raises(ValueError, match="Conflicting"):
        broker.create(dict(payload, argv=["different"]))


def test_foreign_labels_prevent_resource_deletion(broker):
    state = broker.create(request())
    task = broker.engine.resources[state["resources"]["task"]]
    task["Config"]["Labels"]["corsi.run"] = "foreign"
    with pytest.raises(BrokerUncertain, match="ownership"):
        broker.delete("run", "execution")
    assert state["resources"]["task"] in broker.engine.resources


def test_creation_intent_survives_response_loss_without_recreation(broker):
    payload = request()
    original = broker.engine.request

    def fail(method, path, body=None, **kwargs):
        result = original(method, path, body, **kwargs)
        if path.startswith("/containers/create"):
            raise ConnectionError("response lost")
        return result

    broker.engine.request = fail
    with pytest.raises(ConnectionError):
        broker.create(payload)
    count = len(broker.engine.calls)
    assert broker.create(payload)["status"] == "setup_failed"
    assert len(broker.engine.calls) == count
    broker.engine.request = original
    assert broker.delete("run", "execution")["cleanup_confirmed"]
    assert not broker.engine.resources


def test_cleanup_failure_never_reports_success(broker):
    broker.create(request())
    broker.engine.conflict = True
    with pytest.raises(DockerError):
        broker.delete("run", "execution")
    assert not broker.logs("run", "execution")["cleanup_confirmed"]


def test_authentication_and_whitelist_block_without_docker_calls(broker):
    with service(broker) as url:
        client = BrokerClient(url, "wrong-secret" * 4)
        with pytest.raises(SandboxError, match="403"):
            client.call("create", request())
        with pytest.raises(ValueError):
            client.call("exec", request())
    assert not broker.engine.calls


@pytest.mark.parametrize(
    "extra",
    [dict(privileged=True), dict(mounts=["/"]), dict(profile="restricted"), dict(deadline=0)],
)
def test_denied_setup_never_starts_task(broker, extra):
    with pytest.raises((ValueError, TimeoutError)):
        broker.create(dict(request(), **extra))
    assert not broker.engine.calls


def test_gateway_failure_terminates_running_task(broker):
    state = broker.create(request())
    broker.start("run", "execution")
    task = broker.engine.resources[state["resources"]["task"]]
    task["State"].update(Running=True, Status="running")
    broker.engine.resources[state["resources"]["gateway"]]["State"]["Running"] = False
    broker.wait("run", "execution")
    assert task["State"]["Running"] is False
    with pytest.raises(BrokerUncertain, match="gateway failed"):
        broker.wait("run", "execution")
    assert broker.delete("run", "execution")["cleanup_confirmed"]


def test_run_policy_cannot_change_between_executions(broker):
    payload = request()
    broker.create(payload)
    broker.delete("run", "execution")
    broker.gateways["model"]["llm"]["model_name"] = "changed"
    with pytest.raises(ValueError, match="policy changed"):
        broker.create(dict(payload, execution_id="next"))
    assert not broker.engine.resources


def test_cancelled_client_confirms_owned_cleanup(broker):
    with service(broker) as url:
        with pytest.raises(SandboxError, match="cancelled"):
            BrokerClient(url, SECRET).execute(request(), cancelled=lambda: True)
    assert not broker.engine.resources
    assert broker.logs("run", "execution")["cleanup_confirmed"]


def test_delete_before_create_prevents_late_orphan(broker):
    payload = request()
    assert broker.delete("run", "execution")["cleanup_confirmed"]
    with pytest.raises(ValueError, match="Conflicting"):
        broker.create(payload)
    assert not broker.engine.calls


def test_executor_blocks_until_broker_cleanup_is_confirmed(broker, tmp_path, monkeypatch):
    from corsi.kernel.execution.supervisor import ExecutionUncertain, ProcessExecutor

    auth = tmp_path / "auth"
    auth.write_text(SECRET)
    monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(auth))
    broker.engine.conflict = True
    with service(broker) as url:
        monkeypatch.setenv("CORSI_BROKER_URL", url)
        executor = ProcessExecutor(tmp_path / "executions")
        with pytest.raises(ExecutionUncertain, match="Sandbox resource cleanup"):
            executor.execute(
                "outer",
                dict(module="tests.support.container_cleanup", name="ContainerWorker"),
                "run",
                [request()],
                timeout=5,
            )
        assert broker.engine.resources
        broker.engine.conflict = False
        assert executor.recover("outer")["status"] == "failed"
        assert not broker.engine.resources
