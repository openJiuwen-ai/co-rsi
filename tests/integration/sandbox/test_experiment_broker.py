# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real Linux Docker/Broker transport, public Experiment flow, local HTTP only."""

import base64
import json
import os
import threading
import time
import uuid
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
import yaml

from corsi.adapters.targets.harness.broker import ExperimentClient
from corsi.substrate.sandbox.docker_api import DockerAPI, DockerError
from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
from corsi.substrate.sandbox.payload import decode_files
from tests.support.benchmark_sources import searchqa_source as searchqa_source
from tests.support.experiment_configs import write_config
from tests.support.miniagent_http import provider
from tests.support.sandbox_broker import SECRET, service
from tests.support.task_container import address

pytestmark = pytest.mark.skipif(
    not os.environ.get("CORSI_TASK_IMAGE"), reason="Requires a prepared Docker image"
)


def assert_removed(engine, resources):
    for role, name in resources.items():
        with pytest.raises(DockerError) as error:
            engine.json(
                "GET", f"/networks/{name}" if role == "network" else f"/containers/{name}/json"
            )
        assert error.value.status == 404


@contextmanager
def automatic_wheel_broker(tmp_path, monkeypatch):
    from corsi.substrate.sandbox.local_broker import docker, owned_container, source_root

    repository = os.environ.get("CORSI_TEST_WHEEL_REPOSITORY")
    if not repository or source_root() is not None:
        pytest.skip("Requires an installed wheel and local release-labelled images")
    runtime = tmp_path / "automatic-broker"
    monkeypatch.setenv("CORSI_RUNTIME_DIR", str(runtime))
    monkeypatch.setenv("CORSI_IMAGE_REPOSITORY", repository)
    monkeypatch.delenv("CORSI_BROKER_URL", raising=False)
    monkeypatch.delenv("CORSI_BROKER_SECRET_FILE", raising=False)
    try:
        yield
    finally:
        for policy in runtime.glob("*/policy.json"):
            identity = policy.parent.name
            container = owned_container("corsi-broker-" + identity[:32], identity)
            if container is None:
                continue
            volumes = [
                mount["Name"] for mount in container["Mounts"]
                if mount["Type"] == "volume" and mount["Destination"] == "/state"
            ]
            docker("rm", "-f", container["Id"])
            for volume in volumes:
                docker("volume", "rm", volume)


def gateway(llm):
    return dict(
        llm=dict(llm, model_name="target-test", max_tokens=16384, reasoning_effort="high"),
        max_calls=10,
        timeout=5,
    )


@pytest.mark.parametrize(("model", "endpoint"), [
    ("chat-fixture", "/v1/chat/completions"),
    ("openai/gpt-fixture", "/v1/responses"),
])
def test_auto_native_worker_uses_the_host_worker_protocol(tmp_path, monkeypatch, model, endpoint):
    import asyncio

    from corsi.adapters.workers.client import AgentClient

    image = os.environ.get("CORSI_WORKER_TEST_IMAGE")
    if not image:
        pytest.skip("Requires an image containing the current native Worker entry")
    with provider(host="0.0.0.0") as (llm, calls):
        policy = gateway(address(llm))
        policy["llm"]["model_name"] = model
        broker = ExperimentBroker(tmp_path / "broker", SECRET, {model: policy}, [image])
        with service(broker) as url:
            secret = tmp_path / "auth"
            secret.write_text(SECRET)
            for name, value in dict(
                CORSI_BROKER_URL=url, CORSI_BROKER_SECRET_FILE=str(secret),
                MODEL_NAME=model, OPENAI_API_KEY=llm["api_key"], OPENAI_BASE_URL=llm["base_url"],
            ).items():
                monkeypatch.setenv(name, value)
            config = dict(model_api="auto", max_turns=1, timeout=30, reasoning_effort="high")
            host = asyncio.run(AgentClient(**config).invoke(instruction="Answer with 42."))
            container = asyncio.run(AgentClient(
                **config, container_image=image
            ).invoke(instruction="Answer with 42."))
        assert host["error"] is None and container["error"] is None
        assert host["output"].strip() == container["output"].strip() == "42"
        assert [call["_test_path"] for call in calls] == [endpoint, endpoint]
        assert [call["model"] for call in calls] == [model.removeprefix("openai/")] * 2
        assert container["agent_usage"]["complete"]


def test_ahe_native_worker_edits_scoped_files_in_real_container(tmp_path, monkeypatch):
    import asyncio

    from corsi.adapters.workers.client import AgentClient

    image = os.environ.get("CORSI_WORKER_TEST_IMAGE")
    if not image:
        pytest.skip("Requires an image containing the current native Worker entry")
    parent = "parent-snapshot"
    with provider(host="0.0.0.0", editing=True) as (llm, calls):
        broker = ExperimentBroker(tmp_path / "broker", SECRET, {"target-test": gateway(address(llm))}, [image])
        with service(broker) as url:
            secret = tmp_path / "auth"
            secret.write_text(SECRET)
            for name, value in {
                "CORSI_BROKER_URL": url,
                "CORSI_BROKER_SECRET_FILE": str(secret),
                "CORSI_WORKER_RUN_ID": "ahe-container-worker-acceptance",
                "CORSI_WORKER_PARENT": parent,
                "MODEL_NAME": "target-test",
            }.items():
                monkeypatch.setenv(name, value)
            client = AgentClient(
                container_image=image,
                model_api="chat_completions",
                reasoning_effort="high",
                upstream_stream=True,
                edit_max_turns=3,
                edit_timeout=60,
                max_turns=1,
            )
            result = asyncio.run(client.invoke(
                operation="edit",
                instruction="Write updated to the editable file.",
                files={"editable.txt": b"before", "readonly.txt": b"preserved"},
                editable=["editable.txt"],
                scope=dict(editable_globs=["editable.txt"], readonly_globs=["readonly.txt"], no_access_globs=[]),
            ))
        assert result["error"] is None
        assert result["files"] == {"editable.txt": b"updated", "readonly.txt": b"preserved"}
        assert result["sandbox"]["parent"] == parent
        assert result["records"][0]["committed"]
        assert result["agent_usage"]["complete"]
        assert result["agent_usage"]["call_count"] == len(calls) == 2
        records = list((tmp_path / "broker").glob("*.json"))
        assert len(records) == 1
        receipt = json.loads(records[0].read_bytes())
        assert receipt["execution_id"] == result["sandbox"]["execution_id"]
        assert receipt["cleanup_confirmed"]
        assert_removed(DockerAPI(), receipt["resources"])


def test_cancelling_one_native_worker_leaves_another_run_live(tmp_path, monkeypatch):
    import asyncio

    from corsi.adapters.workers.client import AgentClient

    image = os.environ.get("CORSI_WORKER_TEST_IMAGE")
    if not image:
        pytest.skip("Requires an image containing the current native Worker entry")
    slow_entered, release_slow = threading.Event(), threading.Event()
    calls = []

    def reply(response):
        if "SLOW_RUN" in json.dumps(calls[-1]["messages"]):
            slow_entered.set()
            release_slow.wait(10)

    async def exercise():
        client = AgentClient(
            container_image=image, reasoning_effort="high", max_turns=1, timeout=30
        )
        monkeypatch.setenv("CORSI_WORKER_RUN_ID", "slow-worker")
        slow = asyncio.create_task(client.invoke(instruction="SLOW_RUN"))
        try:
            assert await asyncio.to_thread(slow_entered.wait, 15)
            monkeypatch.setenv("CORSI_WORKER_RUN_ID", "fast-worker")
            fast = asyncio.create_task(client.invoke(instruction="FAST_RUN"))
            await asyncio.sleep(0)
            slow.cancel()
            result = await fast
            assert result["error"] is None and result["output"].strip() == "42"
            with pytest.raises(asyncio.CancelledError):
                await slow
        finally:
            release_slow.set()
            if not slow.done():
                slow.cancel()
                await asyncio.gather(slow, return_exceptions=True)

    with provider(host="0.0.0.0", transform=reply) as (llm, calls):
        broker = ExperimentBroker(tmp_path / "broker", SECRET, {"target-test": gateway(address(llm))}, [image])
        with service(broker) as url:
            secret = tmp_path / "auth"
            secret.write_text(SECRET)
            monkeypatch.setenv("CORSI_BROKER_URL", url)
            monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret))
            monkeypatch.setenv("MODEL_NAME", "target-test")
            asyncio.run(exercise())
        records = [json.loads(path.read_bytes()) for path in (tmp_path / "broker").glob("*.json")]
        assert {record["run_id"] for record in records} == {"slow-worker", "fast-worker"}
        assert len(calls) == 2
        for record in records:
            assert record["cleanup_confirmed"]
            assert_removed(DockerAPI(), record["resources"])


@pytest.mark.parametrize("recovery_point", ["running", "delivery", "outer_result"])
def test_managed_native_worker_recovery_uses_execution_ownership(
    tmp_path, monkeypatch, recovery_point
):
    from corsi.kernel.execution.supervisor import ProcessExecutor

    image = os.environ.get("CORSI_WORKER_TEST_IMAGE")
    if not image:
        pytest.skip("Requires an image containing the current native Worker entry")
    entered, release = threading.Event(), threading.Event()
    calls = []

    def delay_first(response):
        if recovery_point == "running" and len(calls) == 1:
            entered.set()
            release.wait(20)

    with provider(host="0.0.0.0", transform=delay_first) as (llm, calls):
        broker = ExperimentBroker(tmp_path / "broker", SECRET, {"target-test": gateway(address(llm))}, [image])
        with service(broker) as url:
            secret = tmp_path / "auth"
            secret.write_text(SECRET)
            for name, value in {
                "CORSI_BROKER_URL": url,
                "CORSI_BROKER_SECRET_FILE": str(secret),
                "CORSI_WORKER_RUN_ID": "managed-native-recovery",
                "MODEL_NAME": "target-test",
            }.items():
                monkeypatch.setenv(name, value)
            executor = ProcessExecutor(tmp_path / "executions")
            operator = dict(module="tests.support.sandbox_broker", name="NativeWorkerRecoveryProbe")
            marker = tmp_path / "delivery-taken"
            args = [image, str(marker)] if recovery_point == "delivery" else [image]

            def cancelled():
                return entered.is_set() or marker.is_file()

            try:
                first = executor.execute("first", operator, "run", args, timeout=30, cancelled=cancelled)
            finally:
                release.set()
            recovered = executor.recover("first")
            assert len(calls) == 1
            records = list((tmp_path / "broker").glob("*.json"))
            assert len(records) == 1
            old = json.loads(records[0].read_bytes())
            assert old["cleanup_confirmed"]
            assert_removed(DockerAPI(), old["resources"])
            if recovery_point == "outer_result":
                assert first["status"] == recovered["status"] == "completed"
                assert recovered["value"] == "42"
            else:
                assert first["status"] == recovered["status"] == "failed"
                assert "value" not in recovered
                if recovery_point == "delivery":
                    assert marker.read_text() == old["execution_id"]
                    assert "result" in old
                replay = executor.execute("replacement", operator, "run", [image], timeout=30)
                assert replay["status"] == "completed" and replay["value"] == "42"
                assert len(calls) == 2


@pytest.mark.parametrize("failures", [1, 2])
def test_native_worker_model_failures_deliver_no_files_and_release_resources(
    tmp_path, monkeypatch, failures
):
    import asyncio

    from corsi.adapters.workers.client import AgentClient

    image = os.environ.get("CORSI_WORKER_TEST_IMAGE")
    if not image:
        pytest.skip("Requires an image containing the current native Worker entry")
    with provider(host="0.0.0.0", failures=failures, failure_status=401) as (llm, calls):
        broker = ExperimentBroker(tmp_path / "broker", SECRET, {"target-test": gateway(address(llm))}, [image])
        with service(broker) as url:
            secret = tmp_path / "auth"
            secret.write_text(SECRET)
            monkeypatch.setenv("CORSI_BROKER_URL", url)
            monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret))
            monkeypatch.setenv("MODEL_NAME", "target-test")
            client = AgentClient(
                container_image=image, reasoning_effort="high", max_turns=1, timeout=30
            )
            for _ in range(failures):
                receipt = asyncio.run(client.invoke(
                    operation="edit", instruction="Edit the allowed file.",
                    files={"editable.txt": b"original"}, editable=["editable.txt"],
                ))
                assert receipt["error"] and receipt["files"] == {}
                assert not receipt["agent_usage"]["complete"]
            recovery = asyncio.run(client.invoke(instruction="Answer with 42."))
            assert recovery["error"] is None and recovery["output"].strip() == "42"
        assert len(calls) == failures + 1
        for path in (tmp_path / "broker").glob("*.json"):
            record = json.loads(path.read_bytes())
            assert record["cleanup_confirmed"]
            assert_removed(DockerAPI(), record["resources"])


@pytest.mark.parametrize("settle", [True, False])
@pytest.mark.parametrize("deadline_kill", [False, True])
def test_real_timeout_keeps_late_usage_but_never_late_answer(
    tmp_path, monkeypatch, settle, deadline_kill
):
    image = os.environ["CORSI_TASK_IMAGE"]
    entered = threading.Event()
    if deadline_kill:
        # Expire the persisted deadline only after a model request really starts.
        # This avoids testing cold Docker startup speed instead of late billing.
        from corsi.substrate.sandbox import broker as lifecycle

        monkeypatch.setattr(
            lifecycle,
            "time",
            SimpleNamespace(
                time=lambda: time.time() + (60 if entered.is_set() else 0),
                monotonic=time.monotonic,
                sleep=time.sleep,
            ),
        )

    def delay(response):
        entered.set()
        time.sleep(3 if deadline_kill else 1.2)

    with provider(host="0.0.0.0", transform=delay) as (llm, calls):
        broker = ExperimentBroker(tmp_path, SECRET, {"target-test": gateway(address(llm))}, [image])
        if deadline_kill:
            broker.gateways["target-test"]["timeout"] = 8
        broker.settlement_seconds = (5 if deadline_kill else 2) if settle else 0.05
        task_code = """import urllib.request,json,time
request=urllib.request.Request('http://model-egress:8080/v1/chat/completions',json.dumps({'messages':[{'role':'user','content':'q'}]}).encode(),{'Content-Type':'application/json'})
urllib.request.urlopen(request,timeout=.1)
print('LATE_ANSWER_MUST_NOT_BE_ACCEPTED')
"""
        if deadline_kill:
            task_code = task_code.replace("timeout=.1", "timeout=8")
        task = dict(
            config=dict(model_name="target-test", max_tokens=128, reasoning_effort="high"),
            max_turns=1,
            upstream_stream=True,
        )
        request = dict(
            run_id="timeout-acceptance",
            execution_id=uuid.uuid4().hex,
            task_id="one",
            profile="container",
            deadline=time.time() + 30,
            image=image,
            argv=["/opt/corsi-env/bin/python", "-c", task_code],
            files={"corsi-task-request.json": base64.b64encode(json.dumps(task).encode()).decode()},
            result_paths=[],
            gateway_ref="target-test",
        )
        with service(broker) as url:
            observed = ExperimentClient(url, SECRET).execute(request)
        result = observed["result"]
        assert observed["cleanup_confirmed"] and result["exit_code"] != 0
        assert result["timed_out"] is deadline_kill
        assert (
            broker._load(request["run_id"], request["execution_id"])[1]["deadline"]
            == request["deadline"]
        )
        audit = json.loads(decode_files(result["audit"])["corsi-gateway-audit.json"])
        assert len(calls) == len(audit["records"]) == 1 and calls[0]["stream"]
        assert b"LATE_ANSWER_MUST_NOT_BE_ACCEPTED" not in base64.b64decode(result["logs"])
        if settle:
            assert audit["records"][0]["usage"]["total_tokens"] == 6
        else:
            assert audit["records"][0]["usage"] is None
            assert audit["records"][0]["error_kind"] == "unsettled"
        assert_removed(DockerAPI(), observed["resources"])


@pytest.mark.parametrize("container_worker,real_searchqa,automatic", [
    (False, False, False), (True, False, False), (True, True, False), (True, True, True),
])
def test_public_gepa_baseline_evolution_frozen_transfer_with_real_broker(
    tmp_path, monkeypatch, container_worker, real_searchqa, automatic, searchqa_source
):
    import re
    import shutil
    import subprocess
    import sys

    from corsi.adapters.benchmarks.registry import BENCHMARKS
    from corsi.run.experiment_run import execute
    from tests.support.resource_evolution import SyntheticBenchmark, synthetic_source_plan
    from tools.verify_experiment_pair import verify

    dataset = {}
    if real_searchqa:
        from corsi.adapters.benchmarks.searchqa import data

        source = data.definition()
        cache = tmp_path / "cache"
        shutil.copytree(searchqa_source, cache / source["cache_key"])
        fixture = tmp_path / "fixture-runtime"
        fixture.mkdir()
        (fixture / "sitecustomize.py").write_text(
            "from corsi.adapters.benchmarks.searchqa import data\n"
            f"data.definition = lambda: {source!r}\n"
        )
        monkeypatch.syspath_prepend(str(fixture))
        dataset["dataset_cache"] = cache
    else:
        monkeypatch.setitem(BENCHMARKS, "searchqa", SyntheticBenchmark(**vars(BENCHMARKS["searchqa"])))
        synthetic_source_plan(monkeypatch)

    def run_experiment(output, *, evaluate_only=False, config=None, resume=False, audit_final=False):
        if not real_searchqa:
            return execute(
                output, config=config, resume=resume, offline=True,
                evaluate_only=evaluate_only, audit_final=audit_final,
            )
        command = [
            sys.executable, "-m", "corsi", "evaluate" if evaluate_only else "run",
            "--output", str(output), "--format", "json", "--offline",
        ]
        command += ["--resume"] if resume else ["--config", str(config)]
        if audit_final:
            command += ["--audit-final"]
        if not resume:
            command += ["--dataset-cache", str(dataset["dataset_cache"])]
        result = subprocess.run(
            command, cwd=tmp_path, capture_output=True, text=True, timeout=90,
            env=dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, sys.path))),
        )
        assert result.returncode == 0, result.stderr or result.stdout
        return json.loads(result.stdout), result.returncode
    image = "corsi-corsi:latest" if automatic else os.environ["CORSI_TASK_IMAGE"]
    if container_worker and not automatic and not os.environ.get("CORSI_WORKER_TEST_IMAGE"):
        pytest.skip("Requires an image containing the current native Worker entry")
    marker = "BROKER_REUSABLE_RULE"
    calls, workers = [], []
    worker_model = "gpt-worker-fixture" if real_searchqa else "worker-test"

    def reply(response):
        request = calls[-1]
        text = str(request.get("messages", request.get("input")))
        if request["model"] == worker_model:
            workers.append(request)
            assert "GATE_QUESTION_" not in text and "SEALED_QUESTION_" not in text
            assert "dev question" not in text and "test question" not in text
            if "[GEPA: diagnose]" in text:
                content = dict(
                    summary="Improve using Train",
                    findings=[
                        dict(
                            observation="Train failed",
                            hypothesis="Apply a reusable rule",
                            task_ids=["train-0"],
                            paths=["prompts/system.md"],
                            components=["instruction"],
                            insufficient_evidence="",
                        )
                    ],
                )
            else:
                content = dict(
                    operations=[
                        dict(
                            op="write",
                            path="prompts/system.md",
                            content="Follow the requested format. " + marker,
                        )
                    ]
                )
            if real_searchqa:
                response["output"][0]["content"][0]["text"] = json.dumps(content)
            else:
                response["choices"][0]["message"]["content"] = json.dumps(content)
        else:
            answer = "42"
            if real_searchqa:
                match = re.search(r"(?:train|dev|test) question (\d+)\?", text)
                assert match
                answer = "alias " + match[1]
            response["choices"][0]["message"]["content"] = answer if marker in text else "wrong"

    options = dict(
        benchmark=dict(counts=dict(train=2, gate=1, test=1)),
        agent=dict(
            target=dict(
                container_image=image, max_tokens=256, max_turns=1, max_calls=10, timeout=30
            ),
            worker=dict(max_tokens=4096, upstream_stream=True),
        ),
        evaluation=dict(execution_timeout=60, total_timeout=300),
    )
    worker_image = os.environ.get("CORSI_WORKER_TEST_IMAGE")
    if not automatic:
        if container_worker:
            options["agent"]["worker"]["container_image"] = worker_image
        else:
            options["agent"]["worker"]["execution"] = "process"
    if real_searchqa:
        options["agent"]["worker"].update(model_api="auto", upstream_stream=False)
    base = write_config(tmp_path / "baseline.yaml", mode="baseline", dataset="sampled", overrides=options)
    evolution = write_config(
        tmp_path / "evolution.yaml",
        method="gepa",
        dataset="sampled",
        overrides=dict(
            orchestrator=dict(config=dict(num_epochs=1, reflection_minibatch_size=2)),
            **options,
        ),
    )
    with provider(host="0.0.0.0", transform=reply) as (llm, recorded):
        calls = recorded
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=address(llm)["base_url"] if automatic else llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME=worker_model,
        ).items():
            monkeypatch.setenv(key, value)
        gateways = {"target-test": gateway(address(llm))}
        if container_worker:
            gateways[worker_model] = gateway(address(llm))
            gateways[worker_model]["llm"]["model_name"] = worker_model
        if automatic:
            connection = automatic_wheel_broker(tmp_path, monkeypatch)
        else:
            broker = ExperimentBroker(
                tmp_path / "broker", SECRET, gateways,
                list({image, worker_image} if container_worker else {image}),
            )
            connection = service(broker)
        with connection as url:
            if not automatic:
                secret = tmp_path / "auth"
                secret.write_text(SECRET)
                monkeypatch.setenv("CORSI_BROKER_URL", url)
                monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret))
            baseline, code = run_experiment(
                tmp_path / "baseline", config=base, evaluate_only=True
            )
            assert code == 0 and baseline["metrics"]["correct"] == 0
            assert baseline["usage_context"]["incomplete_usage"] == 0
            assert baseline["usage_context"]["unknown_call_counts"] == 0
            result, code = run_experiment(
                tmp_path / "evolution", config=evolution, audit_final=True
            )
            assert code == 0 and result["metrics"]["correct"] == 1
            assert result["usage_context"]["incomplete_usage"] == 0
            assert result["usage_context"]["unknown_call_counts"] == 0
            assert result["usage_context"]["deterministic_grading_records"] > 0
            assert "用量记录不完整" not in (tmp_path / "evolution/README.md").read_text()
            assert verify(tmp_path / "baseline", tmp_path / "evolution", require_complete=True)[
                "passed"
            ]
            before = len(calls)
            _, code = run_experiment(tmp_path / "evolution", resume=True, audit_final=True)
            assert code == 0 and len(calls) == before
            transfer = tmp_path / "transfer.yaml"
            transfer_config = yaml.safe_load(evolution.read_text(encoding="utf-8"))
            transfer_config.update(
                mode="transfer",
                training=None,
                transfer_from=str(tmp_path / "evolution/run"),
                transfer_resources=["prompt"],
                transfer_method="gepa",
            )
            transfer_config["loop"]["max_attempts"] = 0
            transfer_config["orchestrator"] = dict(use="evaluation", config={}, operators={})
            transfer.write_text(yaml.safe_dump(transfer_config), encoding="utf-8")
            worker_calls = len(workers)
            migrated, code = run_experiment(
                tmp_path / "transfer", config=transfer, evaluate_only=True
            )
            assert (
                code == 0 and migrated["metrics"]["correct"] == 1 and len(workers) == worker_calls
            )
            if automatic:
                from corsi.substrate.sandbox.local_broker import docker, owned_container

                info = json.loads((tmp_path / "evolution/reports/local-broker.json").read_bytes())
                assert info["source"] is None and info["images"] == {image: info["broker_image"]}
                identity = info["identity"]
                owner = owned_container("corsi-broker-" + identity[:32], identity)
                inspect_workers = """import json
from pathlib import Path
for path in Path('/state').glob('*.json'):
    row = json.loads(path.read_text())
    if ':worker:' in row['execution_id']:
        print(json.dumps({key: row[key] for key in ('image_id','cleanup_confirmed','resources')}))
"""
                receipts = docker(
                    "exec", owner["Id"], "/opt/corsi-env/bin/python", "-c", inspect_workers
                )
                assert receipts
                for line in receipts.splitlines():
                    receipt = json.loads(line)
                    assert receipt["image_id"] == info["broker_image"] and receipt["cleanup_confirmed"]
                    assert_removed(DockerAPI(), receipt["resources"])
        assert workers
        if real_searchqa:
            assert all(call["_test_path"] == "/v1/responses" and not call["stream"] for call in workers)
            assert all(call["reasoning"]["effort"] == "high" for call in workers)
        else:
            assert all(call["stream"] for call in calls)
            assert all(call["reasoning_effort"] == "high" for call in workers)
        assert all(call["max_tokens"] == 256 for call in calls if call["model"] == "target-test")
        assert all(call["reasoning_effort"] == "high" for call in calls if call["model"] == "target-test")
        worker_receipts = 0
        for path in (tmp_path / "broker").glob("*.json"):
            record = json.loads(path.read_text())
            if ":worker:" in record["execution_id"]:
                worker_receipts += 1
            assert record["cleanup_confirmed"]
            assert_removed(DockerAPI(), record["resources"])
        if not automatic:
            assert (worker_receipts > 0) == container_worker
