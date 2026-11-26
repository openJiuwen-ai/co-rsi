# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Gateway failure policy and native Codex/MiniAgent Broker settlement.

Real runtime subprocesses and gateways; only models and Docker transport are replaced.
"""

import base64
import http.client
import json
from copy import deepcopy
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler

import pytest

from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark
from corsi.adapters.targets.harness import broker as broker_target
from corsi.adapters.targets.harness.agent import AgentTarget
from corsi.agents.codex import materialize_benchmark as materialize_codex
from corsi.agents.codex.runner import CodexAdapter
from corsi.agents.miniagent import materialize_benchmark as materialize_miniagent
from corsi.agents.miniagent.profiles.benchmark_runtime.model_gateway import handler
from corsi.agents.miniagent.runner import MiniAgentAdapter
from corsi.substrate.evaluation.evaluator import Evaluator, Task
from corsi.substrate.sandbox.payload import decode_files
from corsi.substrate.sandbox.responses_gateway import ResponsesGateway
from corsi.substrate.storage._archive_storage import artifact_digest
from corsi.substrate.storage.snapshot_store import FileRules, FileState, SnapshotStore, build_snapshot
from tests.support.codex_provider import events, serve
from tests.support.miniagent_http import provider


def _local_transport(tmp_path, working, gateway, make_adapter):
    native_results = []

    class LocalTransport:
        def execute(self, request, **kwargs):
            # Consume the actual Broker payload, but run the task locally instead of Docker.
            payload = json.loads(decode_files(request["files"])["corsi-task-request.json"])
            unpacked = tmp_path / "dispatched-source"
            unpacked.mkdir()
            for name, data in decode_files(payload["files"]).items():
                path = unpacked / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            inner = make_adapter(payload)
            answer, steps, usage, error = inner.run_task(unpacked, payload["question"], working)
            value = dict(output=answer, steps=steps, usage=asdict(usage), error=error)
            native_results.append(value)
            raw = json.dumps(value).encode()
            frame = b"\x01\x00\x00\x00" + len(raw).to_bytes(4, "big") + raw
            audit = base64.b64encode(json.dumps(gateway.audit).encode()).decode()
            return dict(
                result=dict(
                    exit_code=0,
                    timed_out=False,
                    logs=base64.b64encode(frame).decode(),
                    audit={"corsi-gateway-audit.json": audit},
                ),
                resources=dict(task="mock-task", gateway="mock-gateway", network="mock-network"),
                run_id=request["run_id"],
                image_id="mock-transport-no-docker",
                cleanup_confirmed=True,
            )

    return LocalTransport, native_results


def _install_local_transport(monkeypatch, tmp_path, working, gateway, make_adapter):
    transport, native_results = _local_transport(tmp_path, working, gateway, make_adapter)
    monkeypatch.setattr(broker_target, "client_from_environment", transport)
    return native_results


@pytest.mark.parametrize(
    "fail_first",
    [
        pytest.param(False, id="first-request-succeeds"),
        pytest.param(True, id="502-stops-before-provider-retry"),
    ],
)
def test_codex_gateway_failure_agrees_with_broker_settlement(tmp_path, monkeypatch, fail_first):
    pytest.importorskip("openai_codex")
    expected_answer = "Worcester Cathedral"
    requests, native_results = [], []

    class Model(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            status = 502 if fail_first and len(requests) == 1 else 200
            raw = (
                b'{"error":{"message":"synthetic temporary upstream failure"}}'
                if status == 502
                else events(expected_answer)
            )
            self.send_response(status)
            self.send_header(
                "Content-Type", "application/json" if status == 502 else "text/event-stream"
            )
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    source = materialize_codex(tmp_path / "source")
    working = tmp_path / "task"
    working.mkdir()
    with serve(Model) as upstream:
        config = dict(model_name="mock-model", api_key="fixture", base_url=upstream, max_tokens=128)
        gateway = ResponsesGateway(
            dict(llm=config, max_calls=3, timeout=5, downstream_sse=True),
            tmp_path / "gateway-audit.json",
        )
        with serve(handler(gateway)) as routed:
            native_results = _install_local_transport(
                monkeypatch,
                tmp_path,
                working,
                gateway,
                lambda payload: CodexAdapter(
                    dict(payload["config"], base_url=routed),
                    timeout=payload["timeout"],
                    max_calls=payload["max_calls"],
                    allow_web_search=payload["allow_web_search"],
                    _isolated_task=True,
                ),
            )
            adapter = CodexAdapter(
                config,
                timeout=20,
                container_image="mock:unused",
                model_only_network=True,
                trusted_model_gateway=True,
                upstream_stream=True,
                max_calls=3,
            )
            answer, steps, usage, error = adapter.run_task(
                source,
                "Context: King John is buried in Worcester Cathedral. "
                "Question: In which English cathedral is the tomb of King John? Return only the short answer.",
                working,
            )

    assert len(native_results) == 1
    native = native_results[0]
    records = gateway.audit["records"]
    assert [r["status_code"] for r in records] == ([502] if fail_first else [200])
    assert len(requests) == len(records) == 1
    assert gateway.audit["stopped"] is fail_first
    if fail_first:
        assert not native["output"] and "502" in native["error"]
        assert not answer and "Model HTTP 502" in error
        assert records[0]["error"] == "Model HTTP 502" and records[0]["usage"] is None
        assert usage.total_tokens == 0
    else:
        assert native["output"] == answer == expected_answer and native["error"] is error is None
        assert not gateway.audit["violations"]
        assert any(
            s.get("record", {}).get("type") == "codex.completed"
            and s["record"].get("status") == "completed"
            for s in native["steps"]
        )
        assert records[0]["error"] is None and records[0]["terminal_type"] == "response.completed"
        assert records[0]["terminal_usage"] is True and usage.total_tokens == 23
    assert usage.llm_calls == len(requests)
    assert usage.missing_usage_calls == int(fail_first) and usage.usage_unknown is fail_first
    assert next(s for s in steps if s["type"] == "trusted_model_gateway")["records"] == records
    evidence = dict(
        fail_first=fail_first,
        upstream_statuses=[r["status_code"] for r in records],
        native_answer=native["output"],
        native_error=native["error"],
        broker_answer=answer,
        broker_error=error,
        usage=asdict(usage),
    )
    (tmp_path / "reproduction.json").write_text(json.dumps(evidence, indent=2))
    print(json.dumps(evidence))


@pytest.mark.parametrize("expected", ["42", "43"])
def test_miniagent_timeout_retries_inside_logical_step(tmp_path, monkeypatch, expected):
    source = materialize_miniagent(tmp_path / "source")
    original = http.client.HTTPConnection

    with provider(editing=True) as (llm, requests):
        attempts = []

        class TimeoutOnce(original):
            def getresponse(self):
                attempts.append(1)
                if len(attempts) == 1:
                    raise TimeoutError("injected upstream timeout")
                return super().getresponse()

        monkeypatch.setattr(http.client, "HTTPConnection", TimeoutOnce)
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        target = AgentTarget(
            tmp_path, "run",
            dict(backend="miniagent", model_api="chat_completions", max_turns=2,
                 timeout=20, llm_max_retries=2, enable_file_tools=True, max_calls=3,
                 trusted_model_gateway=True, upstream_stream=True),
        )
        store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
        snapshot = store.save(build_snapshot({
            path.relative_to(source).as_posix(): FileState(path.read_bytes())
            for path in source.rglob("*") if path.is_file()
        }))
        task = Task("task", "content", "test", {"prompt": "Edit editable.txt, then answer."})
        answers = tmp_path / "answers.json"
        answers.write_text(json.dumps({
            task.task_id: dict(split=task.split, content_id=task.content_id,
                               expected=expected, grading="exact")
        }))
        benchmark = ReferenceAnswerBenchmark(
            tmp_path, "runtime",
            dict(path=answers.name, sha256=artifact_digest(tmp_path, answers.name)),
        )
        report = Evaluator((task,), target, benchmark, lambda _: None).evaluate(
            run_id="run", evaluation_id="test", snapshot_id=snapshot.snapshot_id, split="test",
        )

    assert report["valid"] == 1 and report["failure_scored"] == 0
    assert report["metrics"]["correct"] == int(expected == "42")
    result = report["items"][0]["calls"][0]["result"]
    assert result["token_usage"]["complete"] is False
    output = result["output"]
    assert output["answer"] == "42" and output["error"] is None
    usage = output["usage"]
    assert len(attempts) == usage["llm_calls"] == 3
    assert usage["missing_usage_calls"] == 1 and usage["total_tokens"] == 12
    turns = {
        step["record"]["turn"] for step in output["trace"]
        if step["type"] == "runtime_event" and step["record"]["kind"] == "model_turn"
    }
    assert turns == {1, 2}
    audit = next(step for step in output["trace"] if step["type"] == "trusted_model_gateway")
    assert audit["records"][0]["retryable_timeout"]
    assert [row["finish_reason"] for row in audit["records"][1:]] == ["tool_calls", "stop"]
    assert requests[-1]["messages"][-1]["role"] == "tool"
    assert next(
        step for step in output["trace"] if step["type"] == "trusted_model_gateway"
    )["max_calls"] == 3


@pytest.mark.parametrize("upstream_stream", [False, True])
@pytest.mark.parametrize("fail_first", [False, True])
def test_miniagent_http_502_recovery_boundary(tmp_path, upstream_stream, fail_first):
    source = materialize_miniagent(tmp_path / "source")
    working = tmp_path / "task"
    working.mkdir()
    with provider(failures=int(fail_first), failure_status=502) as (llm, requests):
        adapter = MiniAgentAdapter(
            dict(llm, model_api="chat_completions", llm_max_retries=2),
            max_turns=2, max_calls=3, timeout=20,
            trusted_model_gateway=upstream_stream, upstream_stream=upstream_stream,
        )
        answer, steps, usage, error = adapter.run_task(source, "Return only 42.", working)
    audit = next(step for step in steps if step["type"] == "trusted_model_gateway")
    assert len(requests) == usage.llm_calls == len(audit["records"]) == 1
    record = audit["records"][0]
    if fail_first:
        assert not answer and "Model HTTP 502" in error
        assert record["status_code"] == 502 and record["usage"] is None
        assert audit["violations"]
        assert usage.usage_unknown and usage.missing_usage_calls == 1
    else:
        assert (answer, error) == ("42", None)
        assert not audit["violations"]
        assert usage.total_tokens == 6 and not usage.usage_unknown


@pytest.mark.parametrize(
    "fault",
    [
        "http401",
        "http429",
        "http502",
        "failed",
        "incomplete",
        "missing_usage",
        "invalid_usage",
        "truncated",
        "invalid_json",
        "content_type",
    ],
)
def test_failed_request_stops_dispatch_and_preserves_audit(tmp_path, fault):
    requests = []
    raw = events()
    if fault in ("failed", "incomplete", "missing_usage"):
        kind = fault if fault in ("failed", "incomplete") else "completed"
        response = dict(id="test", status=kind)
        if fault != "missing_usage":
            response["usage"] = dict(input_tokens=20, output_tokens=3, total_tokens=23)
        if fault == "failed":
            response["error"] = dict(code="server_error", message="fixture")
        if fault == "incomplete":
            response["incomplete_details"] = dict(reason="max_output_tokens")
        raw = (
            b"data: "
            + json.dumps(dict(type="response." + kind, response=response)).encode()
            + b"\n\n"
        )
    elif fault == "invalid_usage":
        raw = raw.replace(b'"total_tokens": 23', b'"total_tokens": 24')
    elif fault == "truncated":
        raw = b'data: {"type":"response.created"}\n\n'
    elif fault == "invalid_json":
        raw = b"data: not-json\n\n"

    class Model(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            requests.append(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(int(fault[4:]) if fault.startswith("http") else 200)
            self.send_header(
                "Content-Type",
                "application/json" if fault == "content_type" else "text/event-stream",
            )
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    audit_path = tmp_path / "audit.json"
    with serve(Model) as url:
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
                max_calls=3,
                timeout=5,
            ),
            audit_path,
        )
        status, result = gateway.invoke(dict(input=[], stream=True))
        before = deepcopy(gateway.audit["records"])
        assert before[0]["error"]
        assert gateway.audit["stopped"] and json.loads(audit_path.read_text())["stopped"]
        with pytest.raises(ValueError, match="gateway stopped"):
            gateway.invoke(dict(input=[], stream=True))
        assert len(requests) == 1 and gateway.audit["records"] == before
        if fault in ("failed", "incomplete"):
            assert status == 200 and json.loads(result)["response"] == response
            assert before[0]["usage"]["total_tokens"] == 23
        else:
            assert status == (int(fault[4:]) if fault.startswith("http") else 502)
            assert before[0]["usage"] is None


@pytest.mark.parametrize(
    "failure,expected_error",
    [
        ("ConnectTimeout", "APITimeoutError"),
        ("ConnectError", "APIConnectionError"),
    ],
)
def test_transport_failure_stops_before_reconnect(tmp_path, monkeypatch, failure, expected_error):
    import httpx2

    connections = []

    async def fail_connect(self, request):
        connections.append(request)
        raise getattr(httpx2, failure)("synthetic transport failure", request=request)

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", fail_connect)
    gateway = ResponsesGateway(
        dict(
            llm=dict(
                model_name="test",
                api_key="fixture",
                base_url="http://unused.invalid/v1",
                max_tokens=128,
            ),
            max_calls=3,
            timeout=5,
        ),
        tmp_path / "audit.json",
    )
    status, _ = gateway.invoke(dict(input=[], stream=True))
    assert status == 502 and gateway.audit["records"][0]["error_type"] == expected_error
    with pytest.raises(ValueError, match="gateway stopped"):
        gateway.invoke(dict(input=[], stream=True))
    assert gateway.audit["stopped"] and len(connections) == 1


@pytest.mark.parametrize(
    "reason,cap,retries,expected_attempts",
    [
        pytest.param("max_output_tokens", 32, 1, 2, id="output-limit-recovers-in-new-execution"),
        pytest.param(None, 32, 1, 1, id="unexplained-protocol-error-does-not-retry"),
        pytest.param("max_output_tokens", 16, 1, 1, id="output-limit-at-cap-does-not-retry"),
        pytest.param("max_output_tokens", 32, 0, 1, id="recovery-disabled-does-not-retry"),
    ],
)
def test_contradictory_terminal_preserves_independent_recovery(
    tmp_path, monkeypatch, reason, cap, retries, expected_attempts
):
    from corsi.adapters.targets.harness.agent import AgentTarget, classify_failure
    from corsi.substrate.evaluation.evaluator import Evaluator, Recovery, Task
    from corsi.substrate.storage.snapshot_store import (
        FileRules,
        FileState,
        SnapshotStore,
        build_snapshot,
    )
    from tests.support.codex_provider import provider as responses_provider
    from tests.support.codex_provider import wire_events
    from tests.support.evaluation import Benchmark

    terminal = dict(
        type="response.completed",
        response=dict(
            id="limited",
            status="incomplete",
            usage=dict(input_tokens=20, output_tokens=3, total_tokens=23),
            incomplete_details=dict(reason=reason) if reason else None,
        ),
    )
    source = materialize_codex(tmp_path / "source")
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "codex-recovery"))
    snapshot = store.save(
        build_snapshot(
            {
                p.relative_to(source).as_posix(): FileState(p.read_bytes())
                for p in source.rglob("*")
                if p.is_file()
            }
        )
    )
    monkeypatch.setenv("MODEL_NAME", "mock-model")
    target = AgentTarget(
        tmp_path / "run",
        "recovery",
        dict(
            backend="codex",
            max_tokens=16,
            max_retry_tokens=cap,
            failure_policy="score",
            timeout=20,
            max_calls=3,
            container_image="mock:unused",
            model_only_network=True,
            trusted_model_gateway=True,
            upstream_stream=True,
        ),
    )
    attempts, facts = [], []

    class AnswerBenchmark(Benchmark):
        failure_scores = {"score": 0}

        def grade(self, task, output, *, timeout):
            assert output["output"]["answer"] == "42"
            return {"score": 1}

    with responses_provider([wire_events(terminal), events("42")]) as (upstream, requests):

        class LocalTransport:
            def execute(self, request, **kwargs):
                payload = json.loads(decode_files(request["files"])["corsi-task-request.json"])
                directory = tmp_path / ("execution-" + str(len(attempts)))
                working = directory / "task"
                working.mkdir(parents=True)
                gateway = ResponsesGateway(
                    dict(
                        llm=dict(payload["config"], base_url=upstream, api_key="fixture"),
                        max_calls=3,
                        timeout=5,
                        downstream_sse=True,
                    ),
                    directory / "audit.json",
                )
                attempts.append(dict(execution_id=request["execution_id"], gateway=gateway))
                with serve(handler(gateway)) as routed:
                    transport, native = _local_transport(
                        directory,
                        working,
                        gateway,
                        lambda task: CodexAdapter(
                            dict(task["config"], base_url=routed),
                            timeout=task["timeout"],
                            max_calls=task["max_calls"],
                            allow_web_search=task["allow_web_search"],
                            _isolated_task=True,
                        ),
                    )
                    result = transport().execute(request, **kwargs)
                attempts[-1]["native"] = native[0]
                return result

        monkeypatch.setattr(broker_target, "client_from_environment", LocalTransport)
        evaluator = Evaluator(
            [Task("question", "question", "test", {"prompt": "Return only 42."})],
            target,
            AnswerBenchmark(),
            facts.append,
        )
        report = evaluator.evaluate(
            run_id="recovery",
            evaluation_id="eval",
            snapshot_id=snapshot.snapshot_id,
            split="test",
            recovery=Recovery(max_retries=retries, initial_delay=0, max_delay=0),
        )

    calls = [call for call in report["items"][0]["calls"] if call["stage"] == "execute"]
    failure = calls[0]["failure_facts"]["output"]
    expected_kind = "output_limit" if reason else "execution"
    assert (
        failure["failure_kind"]
        == classify_failure(failure["error"], failure["trace"])
        == expected_kind
    )
    assert "Upstream Responses protocol error" in failure["error"]
    assert not failure["answer"] and failure["usage"]["total_tokens"] == 23
    first = attempts[0]["gateway"]
    (record,) = first.audit["records"]
    assert first.audit["stopped"] and record["finish_reason"] == (
        reason or "upstream_protocol_error"
    )
    assert (
        record["response_status"] == "incomplete"
        and record["incomplete_details"] == terminal["response"]["incomplete_details"]
    )
    status, error = first.invoke(dict(input=[], stream=True))
    assert status == 400 and json.loads(error)["error"]["code"] == "upstream_protocol_error"
    assert len(calls) == len(attempts) == len(requests) == expected_attempts
    assert len({attempt["execution_id"] for attempt in attempts}) == expected_attempts
    assert all(len(attempt["gateway"].audit["records"]) == 1 for attempt in attempts)
    assert [body["max_output_tokens"] for _, body in requests] == [16, 32][:expected_attempts]
    assert sum(fact["kind"] == "recovery" for fact in facts) == expected_attempts - 1
    if expected_attempts == 2:
        assert calls[1]["result"]["output"]["answer"] == "42"
        assert not attempts[1]["gateway"].audit["stopped"]
        assert report["metrics"]["score"] == 1
    else:
        assert report["failure_scored"] == 1 and report["metrics"]["score"] == 0
