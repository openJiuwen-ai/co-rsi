# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C transport extends the Broker; the original ownership checks stay real."""

import base64
import hashlib
import json
import time
from types import SimpleNamespace

import pytest

from corsi.adapters.shared.broker_task import ExperimentClient
from corsi.substrate.sandbox.client import SandboxError
from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
from corsi.substrate.sandbox.payload import TRANSPORT
from tests.support.paths import PROJECT
from tests.support.sandbox_broker import SECRET, Engine, request, service


@pytest.mark.parametrize("result_kind", ["legacy", "text", "git_patch"])
def test_git_workspace_request_mounts_both_verified_artifacts(tmp_path, monkeypatch, result_kind):
    from corsi.agents.jiuwenswarm import source
    from corsi.substrate.sandbox import git_workspace

    def publish(environment, name):
        root = tmp_path / name
        root.mkdir()
        content = name.encode()
        key = hashlib.sha256(content).hexdigest()
        receipt = dict(key=key, sha256=key)
        (root / f"{key}.json").write_text(json.dumps(receipt))
        artifact = root / f"{key}.tar.gz"
        artifact.write_bytes(content)
        monkeypatch.setenv(environment, str(root))
        return receipt, artifact

    candidate, candidate_archive = publish("CORSI_JIUWENSWARM_SOURCE_ARTIFACTS", "candidate")
    frozen, frozen_archive = publish(git_workspace.LEGACY_WORKSPACE_STORE, "frozen")
    workspace, workspace_archive = publish(git_workspace.WORKSPACE_STORE, "workspace")
    broker = ExperimentBroker(tmp_path, SECRET, {}, ["local:test"], engine=Engine())
    payload = dict(backend="jiuwenswarm-source", source_artifact=candidate)
    if result_kind == "legacy":
        payload["swebench_workspace"] = dict(artifact=frozen, base_commit="a" * 40)
        workspace_archive, target = frozen_archive, git_workspace.LEGACY_WORKSPACE_ARCHIVE
    else:
        payload["execution"] = dict(workspace={"kind": "git"}, result={"kind": result_kind})
        payload["execution_input"] = {"workspace": dict(artifact=workspace, base_commit="a" * 40)}
        target = git_workspace.WORKSPACE_ARCHIVE

    def mounts(task):
        data = base64.b64encode(json.dumps(task).encode()).decode()
        return broker.task_mounts({"files": {"corsi-task-request.json": data}})

    assert mounts(payload) == [
        dict(Type="bind", Source=str(candidate_archive), Target=str(source.ARTIFACT), ReadOnly=True),
        dict(Type="bind", Source=str(workspace_archive), Target=target, ReadOnly=True),
    ]
    with pytest.raises(ValueError, match="supported Harness Target"):
        mounts(dict(payload, worker_operation="edit"))
    workspace_archive.write_bytes(b"changed")
    with pytest.raises(ValueError, match="artifact content differs from receipt"):
        mounts(payload)


def test_gateway_audit_uses_complete_latest_docker_log_record(tmp_path):
    class FragmentedEngine(Engine):
        def request(self, method, path, body=None, **kwargs):
            if "-gateway/logs?" not in path:
                return super().request(method, path, body, **kwargs)
            audit = dict(records=[{"id": n} for n in range(24)], violations=[], stopped=False)
            message = json.dumps({"corsi_gateway_audit": audit}).encode() + b"\n"

            def frame(data):
                return b"\x01\x00\x00\x00" + len(data).to_bytes(4, "big") + data

            tail = frame(message[100:])
            return tail if path.endswith("tail=1") else frame(message[:100]) + tail

    engine = FragmentedEngine()
    gateway = dict(llm=dict(api_key="fixture", model_name="model"), max_calls=24, timeout=5)
    broker = ExperimentBroker(tmp_path, SECRET, {"model": gateway}, ["local:test"], engine=engine)
    # Use the test fixture's trusted base Broker to prepare the owned resources.
    from corsi.substrate.sandbox.broker import Broker

    Broker.create(broker, request())
    broker.start("run", "execution")
    result = Broker.wait(broker, "run", "execution")["result"]
    encoded = result["audit"]["corsi-gateway-audit.json"]
    assert len(json.loads(base64.b64decode(encoded))["records"]) == 24


def test_public_broker_policy_loads_runtime_references_without_model_calls(monkeypatch):
    from corsi.substrate.sandbox.experiment_broker import configuration

    for key, value in [
        ("OPENAI_API_KEY", "synthetic"),
        ("OPENAI_BASE_URL", "https://provider.invalid/v1"),
        ("MODEL_NAME", "synthetic-model"),
    ]:
        monkeypatch.setenv(key, value)
    images, gateways = configuration(PROJECT / "config/broker.yaml")
    assert images == [
        "corsi-corsi:latest",
        "corsi-jiuwenswarm:latest",
        "corsi-codex:0.172.0",
        "corsi-dsh:0.2.2rc2",
        "corsi-pi:1.6.0",
        "corsi-claude:2.1.332",
    ]
    assert gateways["synthetic-model"]["llm"]["max_tokens"] == 65536
    assert gateways["synthetic-model"]["max_calls"] == 11
    assert gateways["synthetic-model"]["timeout"] == 900


def test_swebench_dsh_policy_uses_anthropic_environment(monkeypatch, tmp_path):
    import yaml

    from corsi.run.broker_environment import local_request, model_call_cap, requirements
    from corsi.run.experiment import plan_experiment
    from corsi.run.swebench_reference import child_config

    monkeypatch.setenv("OPENAI_API_KEY", "chat-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://provider.invalid")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "messages-key")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://provider.invalid/anthropic")
    monkeypatch.setenv("MODEL_NAME", "synthetic-model")
    parent = yaml.safe_load((PROJECT / "experiments/swebench/jiuwenswarm-trace-comparison-smoke.yaml").read_bytes())
    child = tmp_path / "reference.yaml"
    child.write_text(yaml.safe_dump(child_config(parent)))
    plan = plan_experiment(child, tmp_path / "input")
    with model_call_cap(parent["broker"]["max_calls"]):
        images, capabilities, policy = local_request(list(requirements(plan["recipe"])))

    assert images == {"corsi-dsh:0.2.2rc2"}
    assert "messages_sse" in capabilities
    gateway = policy["gateways"]["synthetic-model"]
    assert gateway["llm"]["api_key"] == "messages-key"
    assert gateway["llm"]["base_url"] == "https://provider.invalid/anthropic"
    assert gateway["max_calls"] == 24


@pytest.mark.parametrize(
    "change",
    [
        dict(max_calls=True),
        dict(max_tokens=0),
        dict(timeout=float("inf")),
        dict(max_call=3),
        dict(model_env=""),
    ],
)
def test_service_policy_rejects_invalid_limits_and_typos_before_reading_credentials(tmp_path, change):
    from corsi.substrate.sandbox.experiment_broker import configuration

    model = dict(
        api_key_env="UNSET_TEST_KEY",
        base_url_env="UNSET_TEST_URL",
        model_env="UNSET_TEST_MODEL",
        max_tokens=16384,
        max_calls=10,
        reasoning_effort="high",
        timeout=300,
    )
    model.update(change)
    path = tmp_path / "broker.yaml"
    path.write_text(json.dumps(dict(images=["local:test"], model=model)))
    with pytest.raises(ValueError):
        configuration(path)


class AuditEngine(Engine):
    def __init__(self):
        super().__init__()
        self.pending = True
        self.settles_on_stop = True

    def request(self, method, path, body=None, **kwargs):
        if method == "GET" and path == "/version":
            return b"{}"
        if self.settles_on_stop and method == "POST" and path.endswith("-gateway/stop?t=3"):
            self.pending = False
        if "-gateway/logs?" in path:
            record = (
                dict(model="model", usage=None, error="incomplete model request")
                if self.pending
                else dict(
                    model="model",
                    usage=dict(prompt_tokens=4, completion_tokens=2, total_tokens=6),
                    error=None,
                )
            )
            raw = (
                json.dumps(dict(corsi_gateway_audit=dict(records=[record], violations=[], stopped=False))).encode()
                + b"\n"
            )
            return b"\x01\x00\x00\x00" + len(raw).to_bytes(4, "big") + raw
        return super().request(method, path, body, **kwargs)


def scene(tmp_path):
    engine = AuditEngine()
    gateway = dict(
        llm=dict(
            api_key="synthetic-secret",
            base_url="http://synthetic.invalid/v1",
            model_name="model",
            max_tokens=512,
            reasoning_effort="high",
        ),
        max_calls=10,
        timeout=5,
    )
    broker = ExperimentBroker(tmp_path, SECRET, {"model": gateway}, ["local:test"], engine=engine)
    payload = request()
    task = dict(
        config=dict(model_name="model", max_tokens=128, reasoning_effort="high"),
        max_turns=2,
        upstream_stream=True,
    )
    payload["files"] = {"corsi-task-request.json": base64.b64encode(json.dumps(task).encode()).decode()}
    return broker, engine, payload


def test_authenticated_external_budget_preflight_preserves_backend_limits(tmp_path, monkeypatch):
    from corsi.agents.registry import HARNESSES
    from corsi.run.broker_environment import check_external_budgets
    from corsi.substrate.sandbox.client import BrokerClient

    broker, _, _ = scene(tmp_path)
    monkeypatch.setenv("MODEL_NAME", "model")
    with service(broker) as url:
        client = BrokerClient(url, SECRET)
        with pytest.raises(ValueError, match="max_turns requested 11; Broker allows 1 through 10"):
            check_external_budgets(client, [(dict(backend="liteagent", max_turns=11), HARNESSES["liteagent"])])
        check_external_budgets(
            client, [(dict(backend="jiuwenswarm", max_turns=11, max_calls=10), HARNESSES["jiuwenswarm"])]
        )
        with pytest.raises(SandboxError, match="HTTP 403"):
            check_external_budgets(BrokerClient(url, "x" * 32), [])


def test_external_broker_without_health_limits_requires_upgrade():
    from corsi.run.broker_environment import check_external_budgets

    with pytest.raises(ValueError, match="Upgrade the external Broker.*before dispatch"):
        check_external_budgets(SimpleNamespace(health=lambda: {}), [])


def test_create_preserves_security_and_effective_task_budgets(tmp_path):
    broker, engine, payload = scene(tmp_path)
    broker.gateways["model"]["web"] = dict(
        fetch_url="https://documents.example.test/fetch",
        api_key="tool-secret",
    )
    result = broker.create(payload)
    assert result["corsi_transport"] == TRANSPORT
    bodies = [body for _, path, body in engine.calls if path.startswith("/containers/create")]
    gateway, task = bodies
    config = json.loads(next(x.split("=", 1)[1] for x in gateway["Env"] if x.startswith("CORSI_GATEWAY_CONFIG=")))
    assert config["upstream_stream"] and config["max_calls"] == 10 and config["llm"]["max_tokens"] == 128
    from corsi.substrate.sandbox.experiment_broker import CHAT_ENTRYPOINT

    assert config["service_routes"] == [[18080, "documents.example.test", 443]]
    assert "tool-secret" not in json.dumps(gateway)
    services = json.loads(next(v.split("=", 1)[1] for v in task["Env"] if v.startswith("CORSI_TASK_SERVICES=")))
    assert services == dict(
        fetch_url="https://documents.example.test/fetch", ports={"fetch_url": 18080}, api_key="tool-secret"
    )
    assert CHAT_ENTRYPOINT in gateway["Entrypoint"][4]
    assert gateway["Entrypoint"][5] == "corsi-gateway:chat"
    assert gateway["HostConfig"]["ReadonlyRootfs"] and gateway["HostConfig"]["CapDrop"] == ["ALL"]
    assert "synthetic-secret" not in json.dumps(task) and "/var/run/docker.sock" not in json.dumps(task)
    assert broker.gateways["model"]["max_calls"] == 10  # no shared-policy mutation
    broker.delete(payload["run_id"], payload["execution_id"])
    assert not engine.resources


@pytest.mark.parametrize(
    "field,value",
    [
        ("max_turns", 11),
        ("max_tokens", 513),
        ("reasoning_effort", "low"),
        ("upstream_stream", "yes"),
    ],
)
def test_invalid_task_policy_fails_before_container_creation(tmp_path, field, value):
    broker, engine, payload = scene(tmp_path)
    task = json.loads(base64.b64decode(payload["files"]["corsi-task-request.json"]))
    (task["config"] if field in ("max_tokens", "reasoning_effort") else task)[field] = value
    payload["files"]["corsi-task-request.json"] = base64.b64encode(json.dumps(task).encode()).decode()
    with pytest.raises(ValueError):
        broker.create(payload)
    assert not engine.resources


def test_logical_budget_cannot_bypass_service_limit_with_a_lower_physical_limit(tmp_path):
    broker, engine, payload = scene(tmp_path)
    task = json.loads(base64.b64decode(payload["files"]["corsi-task-request.json"]))
    task.update(max_turns=11, max_calls=10)
    payload["files"]["corsi-task-request.json"] = base64.b64encode(json.dumps(task).encode()).decode()
    with pytest.raises(ValueError, match="max_turns requested 11; Broker allows 1 through 10"):
        broker.create(payload)
    assert not engine.resources


def test_nonblocking_settlement_survives_restart_and_retains_failed_task(tmp_path):
    broker, engine, payload = scene(tmp_path)
    broker.create(payload)
    broker.start(payload["run_id"], payload["execution_id"])
    _, record = broker._load(payload["run_id"], payload["execution_id"])
    engine.resources[record["resources"]["task"]]["State"]["ExitCode"] = 137
    result = broker.wait(payload["run_id"], payload["execution_id"])
    assert result["settling"] and "result" not in result
    _, before = broker._load(payload["run_id"], payload["execution_id"])
    restored = ExperimentBroker(tmp_path, SECRET, broker.gateways, ["local:test"], engine=engine)
    engine.pending = False
    result = restored.wait(payload["run_id"], payload["execution_id"])
    assert result["result"]["exit_code"] == 137
    assert result["result"]["logs"] == before["result"]["logs"]
    assert result["result"]["audit"] != before["result"]["audit"]
    assert restored.delete(payload["run_id"], payload["execution_id"])["cleanup_confirmed"]


def test_settlement_expires_with_unknown_usage(tmp_path):
    broker, engine, payload = scene(tmp_path)
    engine.settles_on_stop = False
    broker.settlement_seconds = 0
    broker.create(payload)
    broker.start(payload["run_id"], payload["execution_id"])
    result = broker.wait(payload["run_id"], payload["execution_id"])
    audit = json.loads(base64.b64decode(result["result"]["audit"]["corsi-gateway-audit.json"]))
    assert audit["records"][0]["usage"] is None
    assert audit["records"][0]["error_kind"] == "unsettled"
    broker.delete(payload["run_id"], payload["execution_id"])


def test_client_cancellation_during_settlement_cleans_scope(tmp_path):
    broker, engine, payload = scene(tmp_path)
    with service(broker) as url:
        client = ExperimentClient(url, SECRET)

        # Initial dispatch is permitted; cancel only after Task has stopped.
        def cancelled():
            path = broker.directory / (broker._key(payload["run_id"], payload["execution_id"]) + ".json")
            return path.exists() and "settlement_deadline" in json.loads(path.read_text())

        with pytest.raises(SandboxError, match="cancelled during billing settlement"):
            client.execute(payload, cancelled=cancelled)
    assert not engine.resources


def test_client_rejects_plain_broker_and_cleans_created_scope(tmp_path):
    from corsi.substrate.sandbox.broker import Broker

    broker, engine, payload = scene(tmp_path)
    plain = Broker(tmp_path / "plain", SECRET, broker.gateways, ["local:test"], engine=engine)
    with service(plain) as url:
        with pytest.raises(SandboxError, match="experiment Broker"):
            ExperimentClient(url, SECRET).execute(payload)
    assert not engine.resources


def test_running_reply_crossing_deadline_still_collects_broker_terminal_result(monkeypatch):
    from corsi.substrate.sandbox.client import BrokerClient

    monkeypatch.delenv("CORSI_SANDBOX_SCOPES", raising=False)
    operations, waits = [], []

    def call(self, operation, scope):
        operations.append(operation)
        if operation == "create":
            return dict(corsi_transport=TRANSPORT, corsi_capabilities=["liteagent_task_gateway"])
        if operation == "delete":
            return dict(cleanup_confirmed=True)
        if operation == "wait":
            waits.append(operation)
            if len(waits) == 1:
                time.sleep(0.03)  # Server observed running just before expiry.
                return dict(status="running")
            if len(waits) == 2:
                return dict(timed_out=True)
            return dict(result=dict(exit_code=137, timed_out=True))
        return {}

    monkeypatch.setattr(BrokerClient, "call", call)
    payload = request()
    payload["deadline"] = time.time() + 0.01
    client = ExperimentClient("http://localhost", SECRET)
    result = client.execute(payload)
    assert result["result"] == dict(exit_code=137, timed_out=True)
    assert result["cleanup_confirmed"] and operations.count("create") == operations.count("start") == 1
    assert operations[-1] == "delete" and len(waits) == 3
    assert not hasattr(client, "wait_deadline") and not hasattr(client, "cancelled")


@pytest.mark.parametrize("allowed", [None, False, True])
def test_responses_search_policy_reaches_gateway(tmp_path, allowed):
    broker, engine, payload = scene(tmp_path)
    task = json.loads(base64.b64decode(payload["files"]["corsi-task-request.json"]))
    task.update(backend="codex", max_turns=None, max_calls=2)
    if allowed is not None:
        task["allow_web_search"] = allowed
    payload["files"]["corsi-task-request.json"] = base64.b64encode(json.dumps(task).encode()).decode()
    result = broker.create(payload)
    gateway = engine.resources[result["resources"]["gateway"]]["Config"]
    assert "corsi.substrate.sandbox.gateways.responses" in gateway["Entrypoint"][4]
    assert "corsi.substrate.sandbox.responses_gateway" in gateway["Entrypoint"][4]
    assert gateway["Entrypoint"][5] == "corsi-gateway:responses"
    config = json.loads(next(x.split("=", 1)[1] for x in gateway["Env"] if x.startswith("CORSI_GATEWAY_CONFIG=")))
    assert config["allow_web_search"] is (allowed is True)
    assert config["wire_api"] == "responses"
    assert "responses_tool_policy" in result["corsi_capabilities"]
    assert "allow_web_search" not in broker.gateways["model"]
    broker.delete(payload["run_id"], payload["execution_id"])


def test_restarted_broker_stops_legacy_responses_gateway_before_collecting_audit(tmp_path):
    broker, engine, payload = scene(tmp_path)
    task = json.loads(base64.b64decode(payload["files"]["corsi-task-request.json"]))
    task.update(backend="codex", max_turns=None, max_calls=2)
    payload["files"]["corsi-task-request.json"] = base64.b64encode(json.dumps(task).encode()).decode()
    scope = {key: payload[key] for key in ("run_id", "execution_id")}
    result = broker.create(payload)
    broker.start(**scope)
    name = result["resources"]["gateway"]
    engine.resources[name]["Config"]["Entrypoint"] = [
        "/opt/corsi-env/bin/python",
        "-B",
        "-u",
        "-m",
        "corsi.adapters.broker.responses_gateway",
    ]

    restored = ExperimentBroker(tmp_path, SECRET, broker.gateways, ["local:test"], engine=engine)
    assert restored.delete(**scope)["cleanup_confirmed"]
    assert ("POST", f"/containers/{name}/stop?t=3", None) in engine.calls
    saved = restored.logs(**scope)["interrupted_audit"]
    audit = json.loads(base64.b64decode(saved["corsi-gateway-audit.json"]))
    assert audit["records"][0]["usage"]["total_tokens"] == 6
    assert not engine.resources


def test_broker_rejects_nonboolean_responses_search_policy(tmp_path):
    broker, engine, payload = scene(tmp_path)
    task = json.loads(base64.b64decode(payload["files"]["corsi-task-request.json"]))
    task.update(backend="codex", max_turns=None, max_calls=2, allow_web_search="false")
    payload["files"]["corsi-task-request.json"] = base64.b64encode(json.dumps(task).encode()).decode()
    with pytest.raises(ValueError, match="allow_web_search must be boolean"):
        broker.create(payload)
    assert not engine.resources


def test_old_broker_cannot_ignore_responses_search_policy(tmp_path):
    class OldBroker(ExperimentBroker):
        def create(self, value):
            result = super().create(value)
            result["corsi_capabilities"].remove("responses_tool_policy")
            return result

    broker, engine, payload = scene(tmp_path)
    old = OldBroker(tmp_path / "old", SECRET, broker.gateways, ["local:test"], engine=engine)
    task = json.loads(base64.b64decode(payload["files"]["corsi-task-request.json"]))
    task.update(backend="codex", max_turns=None, max_calls=2, allow_web_search=False)
    payload["files"]["corsi-task-request.json"] = base64.b64encode(json.dumps(task).encode()).decode()
    with service(old) as url, pytest.raises(SandboxError, match="capabilities"):
        ExperimentClient(url, SECRET).execute(payload)
    record = old._load(payload["run_id"], payload["execution_id"])[1]
    assert not any(
        method == "POST" and path == f"/containers/{record['resources']['task']}/start"
        for method, path, _ in engine.calls
    )
    assert record["cleanup_confirmed"] and not engine.resources
