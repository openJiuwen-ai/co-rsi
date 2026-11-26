# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Responses calls through actual Broker-owned Codex Task and gateway containers."""

import asyncio
import json
import os
import socket
import threading
import time
import uuid
from pathlib import Path

import pytest
import yaml

from corsi.agents.codex import materialize_benchmark
from corsi.agents.codex.runner import CodexAdapter
from corsi.substrate.sandbox.docker_api import DockerAPI, DockerError
from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
from corsi.substrate.sandbox.payload import decode_files
from tests.support.codex_provider import events, provider
from tests.support.sandbox_broker import SECRET, service


@pytest.fixture
def docker_codex(tmp_path, monkeypatch, request):
    image = os.environ.get(getattr(request, "param", "CORSI_CODEX_TASK_IMAGE"))
    if not image:
        pytest.skip("Select a built Codex Task image and mount the Docker socket")
    root = tmp_path / "state"
    broker = ExperimentBroker(root, SECRET, {}, [image])
    secret = tmp_path / "broker-auth"
    secret.write_text(SECRET)
    monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret))
    with service(broker) as url:
        monkeypatch.setenv("CORSI_BROKER_URL", url)
        try:
            yield broker, image
        finally:
            for path in root.glob("*.json"):
                row = json.loads(path.read_bytes())
                broker.delete(row["run_id"], row["execution_id"])


def adapter_for(broker, image, url):
    address = os.environ.get("CORSI_CODEX_MODEL_HOST") or os.environ.get("CORSI_TEST_MODEL_HOST") or socket.gethostbyname(socket.gethostname())
    llm = dict(
        model_name="codex-test",
        api_key="upstream-private-fixture",
        base_url=url.replace("127.0.0.1", address),
        max_tokens=256,
    )
    broker.gateways["codex-test"] = dict(llm=llm, max_calls=3, timeout=15)
    return CodexAdapter(
        dict(llm, api_key="task-local-placeholder", base_url="http://model-egress:8080/v1"),
        timeout=45,
        max_calls=3,
        container_image=image,
        model_only_network=True,
        trusted_model_gateway=True,
        upstream_stream=True,
    )


def assert_clean(observed):
    assert observed["cleanup_confirmed"]
    for role, name in observed["resources"].items():
        path = f"/networks/{name}" if role == "network" else f"/containers/{name}/json"
        with pytest.raises(DockerError) as exc:
            DockerAPI().request("GET", path)
        assert exc.value.status == 404


def test_codex_responses_sdk_tools_and_audit_in_broker_image(tmp_path, docker_codex):
    broker, image = docker_codex
    source = materialize_benchmark(tmp_path / "source")
    (source / "AGENTS.md").write_text("BROKER_AGENTS_INSTRUCTIONS")
    plugin = source / "plugins/local-test"
    skill = plugin / "skills/probe"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\nname: probe\ndescription: BROKER_LOCAL_PLUGIN_SKILL\n---\n"
        "Use this test skill.\n"
    )
    (plugin / "plugin.json").write_text(json.dumps(dict(
        name="local-test", version="1.0.0", description="Local broker test plugin",
    )))
    marketplace = source / ".agents/plugins/marketplace.json"
    marketplace.parent.mkdir(parents=True)
    marketplace.write_text(json.dumps(dict(name="test-repo", plugins=[dict(
        name="local-test",
        source=dict(source="local", path="./plugins/local-test"),
        policy=dict(installation="AVAILABLE", authentication="ON_INSTALL"),
        category="Productivity",
    )])))
    (source / "config.toml").write_text('[plugins."local-test@test-repo"]\nenabled = true\n')
    marker = "BROKER_SDK_TOOL_213"
    replies = [
        events(call=("exec_command", {"cmd": f"command -v rustc || printf {marker}", "max_output_tokens": 1000})),
        events(marker),
    ]
    context = dict(run_id=f"sdk-tools-{uuid.uuid4().hex}", execution_id="tool-roundtrip")
    with provider(replies, host="0.0.0.0") as (url, requests):
        answer, steps, usage, error = adapter_for(broker, image, url).run_task(
            source, "Run the tool and return the tool output.", tmp_path, context
        )
    assert error is None, (error, steps)
    assert answer == marker and usage.llm_calls == 2 and usage.total_tokens == 46
    model_input = json.dumps(requests[0][1]["input"])
    assert "BROKER_AGENTS_INSTRUCTIONS" in model_input
    assert "BROKER_LOCAL_PLUGIN_SKILL" in model_input
    identity = next(step["record"] for step in steps if
                    step.get("record", {}).get("type") == "codex.runtime")
    assert identity["sdk"] == identity["runtime"] == "0.172.0"
    assert len(identity["binary_sha256"]) == 64
    assert [path for path, _ in requests] == ["/v1/responses", "/v1/responses"]
    tool_results = [
        item for item in requests[1][1]["input"] if item["type"] == "function_call_output"
    ]
    assert marker in json.dumps(tool_results)
    audit = next(step for step in steps if step["type"] == "trusted_model_gateway")
    assert all(
        record["terminal_type"] == "response.completed" and record["terminal_usage"]
        for record in audit["records"]
    )
    assert_clean(broker.logs(**context))


@pytest.mark.parametrize("method", ["component", "ahe"])
def test_codex_target_and_miniagent_worker_complete_evolution(tmp_path, monkeypatch, method):
    from corsi.adapters.benchmarks.registry import BENCHMARKS
    from corsi.run.experiment_run import execute
    from tests.support.miniagent_http import provider as worker_provider
    from tests.support.resource_evolution import SyntheticBenchmark, synthetic_source_plan

    target_image = os.environ.get("CORSI_CODEX_TASK_IMAGE")
    worker_image = os.environ.get("CORSI_WORKER_TEST_IMAGE")
    if not target_image or not worker_image:
        pytest.skip("Select both built Codex Task and MiniAgent Worker images")
    monkeypatch.setitem(BENCHMARKS, "searchqa", SyntheticBenchmark(**vars(BENCHMARKS["searchqa"])))
    synthetic_source_plan(monkeypatch)
    source = Path(__file__).resolve().parents[3] / "examples/searchqa_harness/codex-searchqa-evolution-smoke.yaml"
    config = yaml.safe_load(source.read_bytes())
    config["agent"]["target"].update(container_image=target_image, max_tokens=256)
    config["agent"]["worker"].update(container_image=worker_image, max_tokens=1024)
    instruction = "python_core/assets/prompt.md"
    if method == "ahe":
        config["agent"]["worker"].update(backend="miniagent", edit_max_turns=3, edit_timeout=60)
        config["benchmark"]["counts"]["train"] = 1
        config["training"] = None
        config["orchestrator"] = dict(
            use="ahe",
            config=dict(max_steps=1, debugger_max_tasks=1),
            operators=dict(
                rollout={"use": "full_or_random_sampler"},
                diagnose={"use": "ahe_debugger"},
                optimize=dict(
                    use="ahe_miniagent_mutator",
                    config=dict(objective="Clarify output", optimization_object={"kind": "harness"}),
                ),
                filter=dict(use="syntax_check", config=dict(required_entries={instruction: True})),
            ),
        )
        config["evolution"] = dict(
            strategy="ahe", objective="Clarify output", edit_budget=2,
            editable_components=["prompt"], readonly_components=[],
            modules={"instructions": [instruction]},
        )
    recipe = tmp_path / "experiment.yaml"
    recipe.write_text(yaml.safe_dump(config))
    marker = "LOCAL_COMPONENT_IMPROVEMENT"
    targets, workers = [], []

    def answer_target(handler):
        payload = events("42" if marker in json.dumps(targets[-1][1]) else "wrong")
        handler.send_response(200)
        handler.send_header("Content-Type", "text/event-stream")
        handler.send_header("Content-Length", str(len(payload)))
        handler.end_headers()
        handler.wfile.write(payload)

    def answer_worker(response):
        request = workers[-1]
        text = json.dumps(request["messages"])
        choice = response["choices"][0]
        if method == "ahe":
            if any(message["role"] == "tool" for message in request["messages"]):
                value = dict(
                    failure_evidence=["train-0"], root_cause="Output instructions unclear",
                    targeted_fix="Clarify output",
                    changes=[dict(path=instruction, fix_tasks=["train-0"], risk_tasks=[])],
                )
                choice["message"]["content"] = "<MANIFEST>" + json.dumps(value) + "</MANIFEST>"
            elif request.get("tools"):
                choice.update(
                    finish_reason="tool_calls",
                    message=dict(
                        role="assistant", content=None,
                        tool_calls=[dict(
                            id="edit", type="function",
                            function=dict(name="write_file", arguments=json.dumps(
                                dict(path=instruction, content=marker)
                            )),
                        )],
                    ),
                )
            else:
                choice["message"]["content"] = "Clarify the reusable output instructions."
            return
        if "Diagnose the visible parent implementation" in text:
            value = dict(
                summary="Improve the public Train response",
                findings=[dict(
                    observation="The Train answer was wrong",
                    hypothesis="Clarify the required output",
                    task_ids=["train-0"],
                    paths=[instruction],
                    components=["instructions"],
                    insufficient_evidence="",
                )],
            )
        else:
            value = dict(operations=[dict(op="write", path=instruction, content=marker)])
        choice["message"]["content"] = json.dumps(value)

    address = os.environ.get("CORSI_TEST_MODEL_HOST") or socket.gethostbyname(socket.gethostname())
    with (
        provider([answer_target] * 12, host="0.0.0.0") as (target_url, targets),
        worker_provider(host="0.0.0.0", transform=answer_worker) as (worker_llm, workers),
    ):
        gateways = {
            "codex-test": dict(
                llm=dict(
                    api_key="local-target", base_url=target_url.replace("127.0.0.1", address),
                    model_name="codex-test", max_tokens=256, reasoning_effort="high",
                ),
                max_calls=11, timeout=60,
            ),
            "mini-test": dict(
                llm=dict(
                    worker_llm, base_url=worker_llm["base_url"].replace("127.0.0.1", address),
                    model_name="mini-test", max_tokens=1024, reasoning_effort="high",
                ),
                max_calls=11, timeout=60,
            ),
        }
        state = tmp_path / "broker"
        broker = ExperimentBroker(state, SECRET, gateways, [target_image, worker_image])
        secret = tmp_path / "auth"
        secret.write_text(SECRET)
        monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret))
        monkeypatch.setenv("MODEL_NAME", "codex-test")
        monkeypatch.setenv("WORKER_MODEL_NAME", "mini-test")
        with service(broker) as url:
            monkeypatch.setenv("CORSI_BROKER_URL", url)
            result, code = execute(tmp_path / "run", config=recipe, offline=True, audit_final=True)
        assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1
        assert workers and all(row["_test_path"] == "/v1/chat/completions" for row in workers)
        assert targets and all(path == "/v1/responses" for path, _ in targets)
        assert any(marker in json.dumps(body) for _, body in targets)
        records = [json.loads(path.read_bytes()) for path in state.glob("*.json")]
        assert any(":worker:" in row["execution_id"] for row in records)
        for row in records:
            assert_clean(row)


@pytest.mark.parametrize("phase", ["headers", "partial_event", "settlement"])
def test_cancel_codex_sdk_via_broker_keeps_final_unknown_audit(tmp_path, docker_codex, phase):
    broker, image = docker_codex
    source = materialize_benchmark(tmp_path / "source")
    ready, release = threading.Event(), threading.Event()

    def stall(http):
        if phase != "headers":
            http.send_response(200)
            http.send_header("Content-Type", "text/event-stream")
            http.end_headers()
            http.wfile.write(b'data: {"type":"response.')
            http.wfile.flush()
        ready.set()
        release.wait(20)

    context = dict(run_id=f"sdk-cancel-{uuid.uuid4().hex}", execution_id=phase)
    with provider([stall], host="0.0.0.0") as (url, requests):
        adapter = adapter_for(broker, image, url)

        async def run_and_cancel():
            task = asyncio.create_task(adapter.arun_task(source, "Answer.", tmp_path, context))
            try:
                assert await asyncio.to_thread(ready.wait, 15)
                if phase == "settlement":
                    observed = await asyncio.to_thread(broker.logs, **context)
                    await asyncio.to_thread(
                        DockerAPI().request,
                        "POST",
                        f"/containers/{observed['resources']['task']}/kill",
                    )
                    deadline = time.monotonic() + 5
                    while not (await asyncio.to_thread(broker.logs, **context))["result"]:
                        assert time.monotonic() < deadline
                        await asyncio.sleep(0.05)
                started = time.monotonic()
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert time.monotonic() - started < 8
            finally:
                release.set()

        asyncio.run(run_and_cancel())
        assert [path for path, _ in requests] == ["/v1/responses"]
    observed = broker.logs(**context)
    saved = observed["result"]["audit"] if phase == "settlement" else observed["interrupted_audit"]
    audit = json.loads(decode_files(saved)["corsi-gateway-audit.json"])
    assert not audit["settlement_complete"] and audit["settlement_pending"] == 1
    (record,) = audit["records"]
    assert (
        record["usage"] is None and record["error_kind"] == "unsettled" and "elapsed_ms" in record
    )
    assert_clean(observed)


def test_official_worker_ask_and_scope_edit(tmp_path, monkeypatch, docker_codex):
    from corsi.adapters.workers.client import AgentClient

    broker, image = docker_codex
    monkeypatch.setenv("MODEL_NAME", "codex-test")
    worker = AgentClient(
        backend="codex", container_image=image, model_api="responses", timeout=45,
        max_calls=3, max_tokens=256, model_only_network=True,
        trusted_model_gateway=True, upstream_stream=True,
    )
    replies = [
        events("worker-ready"),
        events(call=("exec_command", {
            "cmd": "test ! -e private.txt && printf edited > editable.txt",
            "max_output_tokens": 1000,
        })),
        events("worker-edited"),
    ]
    with provider(replies, host="0.0.0.0") as (url, requests):
        adapter_for(broker, image, url)
        asked = asyncio.run(worker.invoke(instruction="Return worker-ready."))
        edited = asyncio.run(worker.invoke(
            operation="edit",
            instruction="Edit editable.txt.",
            files={"editable.txt": b"original", "readonly.txt": b"retained"},
            editable=["editable.txt"],
            scope={"editable_globs": ["editable.txt"], "readonly_globs": ["readonly.txt"],
                   "no_access_globs": ["private.txt"]},
        ))
    assert asked["output"] == "worker-ready" and asked["agent_usage"]["complete"], asked
    assert edited["error"] is None and edited["agent_usage"]["complete"], edited
    assert edited["files"] == {"editable.txt": b"edited", "readonly.txt": b"retained"}
    assert len(requests) == 3 and edited["agent_usage"]["call_count"] == 2
    assert all(
        step["removed"]
        for result in (asked, edited)
        for step in result["records"][0]["trace_events"]
        if step["type"] == "task_container"
    )


def test_installed_codex_source_hello_world_evaluate_and_resume(
    tmp_path, docker_codex, monkeypatch,
):
    import subprocess

    import yaml

    from corsi.run.experiment import load_experiment

    python = os.environ.get("CORSI_INSTALLED_PYTHON")
    if not python:
        pytest.skip("Select the installed wheel interpreter")
    broker, image = docker_codex
    config = load_experiment("builtin:hello_world/codex.yaml")["config"]
    from pathlib import Path

    managed = os.environ.get("CORSI_CODEX_NATIVE_SOURCE_ENV")
    if not managed:
        pytest.skip("Select a prepared native Codex source environment")
    config["agent"]["backend"] = "codex-source"
    config["agent"]["target"]["source_environment"] = managed
    monkeypatch.setenv("CORSI_CODEX_SOURCE_ARTIFACTS", str(Path(managed) / "artifacts"))
    config["agent"]["target"].update(
        container_image=image, max_calls=3, max_tokens=256, timeout=45,
    )
    config["agent"]["target"].pop("reasoning_effort", None)
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config))
    root = tmp_path / "evaluated"
    environment = dict(os.environ, MODEL_NAME="codex-test")

    def run(*args):
        result = subprocess.run(
            [python, "-m", "corsi", "evaluate", *map(str, args), "--format", "json"],
            cwd=tmp_path, env=environment, capture_output=True, text=True, timeout=100,
        )
        assert result.returncode == 0, result.stderr or result.stdout
        return json.loads(result.stdout)

    with provider([events("Hello World")], host="0.0.0.0") as (url, requests):
        adapter_for(broker, image, url)
        evaluated = run("--config", path, "--output", root, "--offline")
        assert evaluated["final_complete"] and evaluated["metrics"]["correct"] == 1
        assert run("--resume", "--output", root)["metrics"] == evaluated["metrics"]
    assert len(requests) == 1
    traces = [json.loads(p.read_bytes()) for p in root.rglob("agent-outputs/*.json")]
    assert any(
        step.get("record", {}).get("release") == config["agent"]["target"]["runtime_identity"]
        for trace in traces
        for step in trace["trace"]
    )


@pytest.mark.parametrize(
    ("docker_codex", "identity_patch"),
    [
        pytest.param("CORSI_CODEX_TASK_IMAGE", {"version": "0.172.1"}, id="version"),
        pytest.param("CORSI_CODEX_TASK_IMAGE", {"commit": "0" * 40}, id="commit"),
        pytest.param("CORSI_CODEX_LEGACY_TASK_IMAGE", {}, id="old-entry"),
    ],
    indirect=["docker_codex"],
)
def test_codex_rejects_incompatible_task_before_dispatch(
    tmp_path, monkeypatch, docker_codex, identity_patch
):
    from types import SimpleNamespace

    from corsi.adapters.targets.harness.agent import AgentTarget
    from corsi.adapters.workers.client import AgentClient
    from corsi.agents import codex
    from corsi.substrate.evaluation.evaluator import AdapterError
    from corsi.substrate.storage.snapshot_store import (
        FileRules,
        FileState,
        SnapshotStore,
        build_snapshot,
    )

    broker, image = docker_codex
    monkeypatch.setenv("MODEL_NAME", "codex-test")
    # Change only the controller identity for release mismatch cases. The legacy
    # case uses a same-release image that predates the pinned Task entry.
    frozen = dict(codex.release_identity(), **identity_patch)
    monkeypatch.setattr(codex, "release_identity", lambda: frozen)
    options = dict(
        backend="codex", container_image=image, model_api="responses", timeout=45,
        max_calls=3, max_tokens=256, model_only_network=True,
        trusted_model_gateway=True, upstream_stream=True, runtime_identity=frozen,
    )
    worker = AgentClient(**options)
    root = tmp_path / "target"
    target = AgentTarget(root, uuid.uuid4().hex, options)
    store = SnapshotStore(root, FileRules(lambda _: True, "codex-test"))
    source = materialize_benchmark(tmp_path / "source")
    snapshot = store.save(build_snapshot({
        path.relative_to(source).as_posix(): FileState(path.read_bytes())
        for path in source.rglob("*") if path.is_file()
    }))
    task = SimpleNamespace(
        public_input={"prompt": "Return the version marker."},
        task_id="test", content_id="test", repetition=0,
    )
    original = {"editable.txt": b"original"}
    mismatch = (
        "Frozen official Codex runtime identity differs from the Task image release"
        if identity_patch else "Sandbox task failed or timed out"
    )
    with provider([events("unexpected dispatch")], host="0.0.0.0") as (url, requests):
        adapter_for(broker, image, url)
        asked = asyncio.run(worker.invoke(instruction="Report the version."))
        edited = asyncio.run(worker.invoke(
            operation="edit", instruction="Edit editable.txt.",
            files=original, editable=["editable.txt"],
        ))
        with pytest.raises(AdapterError, match=mismatch) as failure:
            target.execute(snapshot.snapshot_id, task, timeout=45)

    assert not requests
    assert failure.value.facts["output"]["failure_kind"] == "configuration"
    assert failure.value.facts["output"]["snapshot_id"] == snapshot.snapshot_id
    for result in (asked, edited):
        record, = result["records"]
        assert result["error"] and mismatch in record["error"]
        assert not result["output"] and not result["files"]
        assert not record["committed"] and not record["written_paths"]
        container = next(step for step in record["trace_events"] if step["type"] == "task_container")
        assert container["removed"]
    assert original == {"editable.txt": b"original"}


def test_source_artifact_mount_controls_official_sdk_binary(
    tmp_path, monkeypatch, docker_codex,
):
    """Use fixture launchers to exercise real Broker and SDK independently of Rust."""
    from types import SimpleNamespace

    from corsi.adapters.targets.harness.agent import AgentTarget
    from corsi.agents.codex import release_identity
    from corsi.agents.codex.source import CORE_FILE
    from corsi.agents.codex.source import build
    from corsi.substrate.evaluation.evaluator import AdapterError
    from corsi.substrate.storage.snapshot_store import (
        FileRules, FileState, SnapshotStore, build_snapshot,
    )

    broker, image = docker_codex
    root = tmp_path / "source-environment"
    source = root / "upstream" / CORE_FILE
    source.parent.mkdir(parents=True)
    source.write_bytes(b"base")
    baseline = root / "base-target" / build.PROFILE / "codex"
    baseline.parent.mkdir(parents=True)
    (root / "cargo").mkdir()
    (root / "artifacts").mkdir()

    def write_launcher(path, marker):
        path.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' '{marker}' > AGENTS.md\n"
            'exec /opt/corsi-env/bin/codex "$@"\n'
        )
        path.chmod(0o555)

    write_launcher(baseline, "CORSI_FIXTURE_BASE")
    identity = dict(
        release=release_identity(), toolchain=build.TOOLCHAIN,
        platform="linux/amd64", builder_image="fixture", profile=build.PROFILE,
        baseline_binary_sha256=build.binary_sha256(baseline),
    )
    (root / "environment.json").write_text(json.dumps(identity))
    monkeypatch.setenv("CORSI_CODEX_SOURCE_ARTIFACTS", str(root / "artifacts"))
    monkeypatch.setenv("MODEL_NAME", "codex-test")
    alternate_home = tmp_path / "caller-codex"
    alternate_home.mkdir()
    user_config = alternate_home / "config.toml"
    user_config.write_text("# caller config canary\n")
    monkeypatch.setenv("CODEX_HOME", str(alternate_home))
    fake = tmp_path / "fake-path"
    fake.mkdir()
    canary = tmp_path / "used-fake-codex"
    (fake / "codex").write_text(f"#!/bin/sh\ntouch '{canary}'\nexit 91\n")
    (fake / "codex").chmod(0o755)
    monkeypatch.setenv("PATH", str(fake) + os.pathsep + os.environ["PATH"])
    monkeypatch.setattr(build, "_verify_source", lambda *args: None)

    async def build_fixture(image, platform, checkout, cargo, target, **options):
        assert not options["online"]
        assert (checkout / CORE_FILE).read_bytes() == b"candidate"
        artifact = target / build.PROFILE / "codex"
        artifact.unlink()
        write_launcher(artifact, "CORSI_FIXTURE_CANDIDATE")
        return {"elapsed_seconds": 0}

    monkeypatch.setattr(build, "_container", build_fixture)
    run = tmp_path / "run-source"
    options = dict(
        backend="codex-source", source_environment=str(root),
        container_image=image, model_api="responses", timeout=45, max_calls=3,
        max_tokens=256, model_only_network=True, trusted_model_gateway=True,
        upstream_stream=True,
    )
    target = AgentTarget(run, uuid.uuid4().hex, options)
    store = SnapshotStore(run, FileRules(lambda _: True, "source-test"))
    tasks = [
        store.save(build_snapshot({CORE_FILE: FileState(content)}))
        for content in (b"base", b"candidate")
    ]
    task = SimpleNamespace(
        public_input={"prompt": "Return the marker."},
        task_id="test", content_id="test", repetition=0,
    )
    with provider([events("base answer"), events("candidate answer")], host="0.0.0.0") as (
        url, requests
    ):
        adapter_for(broker, image, url)
        results = [target.execute(snapshot.snapshot_id, task, timeout=45) for snapshot in tasks]
        artifacts = [
            next(step["record"]["source_artifact"] for step in result["output"]["trace"]
                 if step.get("record", {}).get("type") == "codex.runtime")
            for result in results
        ]
        assert artifacts[0]["sha256"] != artifacts[1]["sha256"]
        (root / "artifacts" / (artifacts[1]["key"] + ".codex")).unlink()
        with pytest.raises(AdapterError, match="Codex source artifact is missing"):
            target.execute(tasks[1].snapshot_id, task, timeout=45)
    assert len(requests) == 2
    assert "CORSI_FIXTURE_BASE" in json.dumps(requests[0][1]["input"])
    assert "CORSI_FIXTURE_CANDIDATE" in json.dumps(requests[1][1]["input"])
    assert not canary.exists()
    assert source.read_bytes() == b"base"
    assert user_config.read_text() == "# caller config canary\n"
    assert list(alternate_home.iterdir()) == [user_config]


def test_native_source_target_evaluates_base_and_recompiled_core(
    tmp_path, monkeypatch, docker_codex,
):
    """Requires a real prepared official source environment and same-platform Task image."""
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from types import SimpleNamespace

    from corsi.adapters.targets.harness.agent import AgentTarget
    from corsi.agents.codex.source import CORE_FILE
    from corsi.agents.codex.source.build import load_environment
    from corsi.substrate.evaluation.evaluator import AdapterError
    from corsi.substrate.storage.snapshot_store import (
        FileRules, FileState, SnapshotStore, build_snapshot,
    )

    value = os.environ.get("CORSI_CODEX_NATIVE_SOURCE_ENV")
    if not value:
        pytest.skip("Set CORSI_CODEX_NATIVE_SOURCE_ENV to a successful official-source setup")
    environment = Path(value)
    identity = load_environment(environment)
    broker, image = docker_codex
    architecture = DockerAPI().json("GET", "/images/" + image + "/json")["Architecture"]
    assert identity["platform"] == f"linux/{architecture}"
    source = environment / "upstream" / CORE_FILE
    base = source.read_bytes()
    original = b"        world_state.add_section(ContextWindowGuidanceState::new(guidance));"
    marker = "CORSI_SOURCE_KERNEL_OBSERVABLE_MARKER"
    assert base.count(original) == 1
    candidate = base.replace(
        original,
        (
            f'        let marked_guidance = format!("{{}}\\n{marker}", guidance.unwrap_or_default());\n'
            '        world_state.add_section(ContextWindowGuidanceState::new(Some(&marked_guidance)));'
        ).encode(),
    )
    second_marker = "CORSI_SOURCE_KERNEL_SECOND_MARKER"
    second_candidate = candidate.replace(marker.encode(), second_marker.encode())
    monkeypatch.setenv("CORSI_CODEX_SOURCE_ARTIFACTS", str(environment / "artifacts"))
    monkeypatch.setenv("MODEL_NAME", "codex-test")
    user_home = tmp_path / "caller-codex"
    user_home.mkdir()
    user_config = user_home / "config.toml"
    user_config.write_text("# caller config canary\n")
    monkeypatch.setenv("CODEX_HOME", str(user_home))
    fake = tmp_path / "system-path"
    fake.mkdir()
    canary = tmp_path / "system-codex-was-used"
    (fake / "codex").write_text(f"#!/bin/sh\ntouch '{canary}'\nexit 91\n")
    (fake / "codex").chmod(0o755)
    monkeypatch.setenv("PATH", str(fake) + os.pathsep + os.environ["PATH"])
    run = tmp_path / "native-source"
    run_id = uuid.uuid4().hex
    options = dict(
        backend="codex-source", source_environment=str(environment),
        container_image=image, model_api="responses", timeout=1800, max_calls=3,
        max_tokens=256, model_only_network=True, trusted_model_gateway=True,
        upstream_stream=True,
    )
    target = AgentTarget(run, run_id, options)
    store = SnapshotStore(run, FileRules(lambda _: True, "native-source-test"))
    baseline, changed, changed_again = [
        store.save(build_snapshot({CORE_FILE: FileState(content)}))
        for content in (base, candidate, second_candidate)
    ]
    task = SimpleNamespace(
        public_input={"prompt": "Return the supplied setting."},
        task_id="test", content_id="test", repetition=0,
    )

    def artifact(result):
        return next(
            step["record"]["source_artifact"]
            for step in result["output"]["trace"]
            if step.get("record", {}).get("type") == "codex.runtime"
        )

    with provider([events("fixture answer") for _ in range(5)], host="0.0.0.0") as (
        url, requests
    ):
        adapter_for(broker, image, url)
        initial = artifact(target.execute(baseline.snapshot_id, task, timeout=1800))
        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = [
                pool.submit(target.execute, changed.snapshot_id, task, timeout=1800)
                for _ in range(2)
            ]
            first, second = [artifact(job.result()) for job in attempts]
        resumed = AgentTarget(run, run_id, target.config)
        restored = artifact(resumed.execute(changed.snapshot_id, task, timeout=1800))
        alternate = artifact(resumed.execute(changed_again.snapshot_id, task, timeout=1800))
        cached_binary = environment / "artifacts" / (alternate["key"] + ".codex")
        held = cached_binary.with_suffix(".test-held")
        assert not held.exists()
        cached_binary.rename(held)
        try:
            with pytest.raises(AdapterError, match="Codex source artifact is missing"):
                resumed.execute(changed_again.snapshot_id, task, timeout=1800)
        finally:
            held.rename(cached_binary)

    assert source.read_bytes() == base
    assert not canary.exists()
    assert len({initial["sha256"], first["sha256"], alternate["sha256"]}) == 3
    assert first == second == restored
    assert len(requests) == 5
    assert marker not in json.dumps(requests[0][1])
    assert all(marker in json.dumps(body) for _, body in requests[1:4])
    assert second_marker in json.dumps(requests[-1][1])
    assert list(user_home.iterdir()) == [user_config]
    assert user_config.read_text() == "# caller config canary\n"
