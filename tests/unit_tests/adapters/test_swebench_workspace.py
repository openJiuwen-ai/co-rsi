# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import asyncio
import base64
import hashlib
import json
import struct
import subprocess
import tarfile
from contextlib import nullcontext
from time import time
from types import SimpleNamespace

import pytest

from adapters.targets.harness import dsh, jiuwenswarm
from corsi.adapters.shared import broker_task
from corsi.adapters.targets.harness.agent import (
    AgentTarget,
    classify_failure,
)
from corsi.agents.jiuwenswarm import (
    SWEBENCH_RESOURCE_PROFILE,
    materialize_benchmark,
    validate_container_resources,
)
from corsi.agents.jiuwenswarm.runner import load_agent_resources
from corsi.agents.jiuwenswarm.source import task as source_task
from corsi.substrate.evaluation.evaluator import AdapterError
from corsi.substrate.sandbox import git_workspace, task_workspace
from corsi.substrate.sandbox.git_workspace import export_patch
from tests.support.paths import git_executable


@pytest.mark.parametrize("source_build,settled,error", [(False, True, None)])
def test_jiuwen_repository_runner_keeps_runtime_files_outside_patch(
    tmp_path,
    monkeypatch,
    source_build,
    settled,
    error,
):
    private = tmp_path / "private"
    candidate = tmp_path / "candidate"
    checkout = tmp_path / "checkout"
    for directory in (private, candidate, checkout):
        directory.mkdir()

    executable = git_executable()

    def git(*args):
        return subprocess.check_output([executable, *args], cwd=checkout, text=True).strip()

    git("init", "-q")
    tracked = checkout / "tracked.txt"
    tracked.write_text("original\n")
    git("add", "tracked.txt")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    archive = tmp_path / "workspace.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        stream.add(checkout, arcname=".")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    descriptor = dict(base_commit=base, artifact=dict(key=digest, sha256=digest))
    patches = []

    class Adapter:
        def __init__(self, config, *, runs_root=None, **options):
            self.runtime = runs_root / "jw_de123456"

        def run_task(self, source, question, working, *, ctx):
            assert working.parent == private
            assert working != checkout
            assert self.runtime.parent == private / "runs"
            self.runtime.mkdir(parents=True)
            (self.runtime / "runtime.log").write_text("runtime output\n")
            assert export_patch(working, base, timeout=10) == b""
            (working / "tracked.txt").write_text("modified\n")
            (working / "new.txt").write_text("new\n")
            steps = [
                dict(
                    type="process_lifecycle",
                    lifecycle=dict(
                        process_exited=True,
                        scope_closed=settled,
                    ),
                )
            ]
            return "", steps, jiuwenswarm.native.UsageStats(), error

        def verify_artifact_tree(self):
            pass

    def write_patch(task, path, *, timeout, legacy):
        assert task == descriptor and not legacy
        patches.append(export_patch(path, base, timeout=timeout))

    monkeypatch.setattr(git_workspace, "WORKSPACE_ARCHIVE", archive)
    monkeypatch.setattr(git_workspace, "write_patch_result", write_patch)
    monkeypatch.setattr(jiuwenswarm.native, "JiuwenSwarmAdapter", Adapter)
    monkeypatch.setattr(source_task, "source_runtime", lambda *args: (Adapter, {}))
    monkeypatch.setattr(jiuwenswarm.native, "load_agent_resources", lambda *args: ((), ()))
    monkeypatch.setattr(
        jiuwenswarm,
        "preflight",
        lambda task, *, source_build: (
            {},
            {"source_dir": tmp_path, "python_executable": "python"},
            task["deadline"],
        ),
    )
    request = dict(
        backend="jiuwenswarm-source" if source_build else "jiuwenswarm",
        source_artifact={},
        max_turns=1,
        deadline=time() + 15,
        timeout=15,
        execution={"workspace": {"kind": "git"}, "result": {"kind": "git_patch"}},
        execution_input={"workspace": descriptor},
    )
    result = task_workspace._execute(
        request,
        "Repair",
        candidate,
        tmp_path,
        private,
        task_workspace._prepare(request),
    )
    assert tracked.read_text() == "original\n"
    assert not (checkout / "new.txt").exists()
    if settled:
        assert result["error"] is None and len(patches) == 1
        assert [line for line in patches[0].splitlines() if line.startswith(b"diff --git")] == [
            b"diff --git a/new.txt b/new.txt",
            b"diff --git a/tracked.txt b/tracked.txt",
        ]
    else:
        assert result["error"] == error and not patches


def test_patch_applies_and_leaves_checkout_index_unchanged(tmp_path, monkeypatch):
    checkout = tmp_path / "original"
    checkout.mkdir()
    executable = git_executable()

    def git(*args):
        return subprocess.check_output([executable, *args], cwd=checkout)

    git("init", "-q")
    git("config", "core.autocrlf", "false")
    (checkout / "remove.txt").write_bytes(b"old\n")
    (checkout / "latin1.txt").write_bytes(b"caf\xe9\n")
    git("add", "remove.txt", "latin1.txt")
    git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "base")
    base = git("rev-parse", "HEAD").decode().strip()
    archive = tmp_path / "repo.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        stream.add(checkout, arcname=".")
    monkeypatch.setattr(git_workspace, "WORKSPACE_ARCHIVE", archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    task = {"artifact": {"key": digest, "sha256": digest}, "base_commit": base}
    second = git_workspace.stage_workspace(task, tmp_path / "second", timeout=10)
    checkout = git_workspace.stage_workspace(task, tmp_path / "first", timeout=10)
    assert export_patch(checkout, base, timeout=10) == b""

    (checkout / "remove.txt").unlink()
    (checkout / "new.bin").write_bytes(b"\x00new")
    (checkout / "latin1.txt").write_bytes(b"caf\xe9 cr\xe8me\n")
    assert (second / "remove.txt").read_bytes() == b"old\n"
    assert not (second / "new.bin").exists()
    status = git("status", "--porcelain")
    patch = export_patch(checkout, base, timeout=10)
    assert git("status", "--porcelain") == status

    (checkout / "new.bin").unlink()
    git("checkout", "--", "remove.txt", "latin1.txt")
    patch_path = tmp_path / "result.patch"
    patch_path.write_bytes(patch)
    git("apply", "--binary", str(patch_path))
    assert not (checkout / "remove.txt").exists()
    assert (checkout / "new.bin").read_bytes() == b"\x00new"
    assert (checkout / "latin1.txt").read_bytes() == b"caf\xe9 cr\xe8me\n"

    dirty_archive = tmp_path / "dirty.tar.gz"
    with tarfile.open(dirty_archive, "w:gz") as stream:
        stream.add(checkout, arcname=".")
    monkeypatch.setattr(git_workspace, "WORKSPACE_ARCHIVE", dirty_archive)
    dirty_digest = hashlib.sha256(dirty_archive.read_bytes()).hexdigest()
    dirty_task = dict(task, artifact={"key": dirty_digest, "sha256": dirty_digest})
    with pytest.raises(ValueError, match="contains changes relative to its base"):
        git_workspace.stage_workspace(dirty_task, tmp_path / "dirty", timeout=10)


def test_jiuwen_classifies_native_stops():
    native = '{"code":"TURN_LIMIT_EXCEEDED"}'
    assert jiuwenswarm._settled_stop(native) == "turn_limit"
    assert (
        jiuwenswarm._settled_stop(
            '{"code":"RUNTIME_ERROR","message":"Agent tool allowlist denied: bash"}',
        )
        == "tool_denied"
    )
    generation_stop = '{"code":"RUNTIME_ERROR","message":"APIError: Incomplete model response"}'
    assert jiuwenswarm._settled_stop(generation_stop) == "pending_gateway_stop"
    assert not jiuwenswarm._settled_stop('{"code":"RUNTIME_ERROR"}')


def test_swebench_candidate_keeps_the_selected_repair_skill(tmp_path):
    root = materialize_benchmark(tmp_path / "source", profile=SWEBENCH_RESOURCE_PROFILE)
    tools = jiuwenswarm.WORKSPACE_TOOLS
    validate_container_resources(root, allowed_tools=tools)
    assert (root / "skills/repository_repair/SKILL.md").is_file()
    jiuwenswarm._select_workspace_tools(root)
    assert load_agent_resources(root, tools) == (
        list(tools),
        ["repository_repair"],
    )


def test_swebench_skill_change_reaches_instructions_without_changing_tools(tmp_path):
    evidence = []
    tools = jiuwenswarm.WORKSPACE_TOOLS
    for name in ("first", "second"):
        root = materialize_benchmark(tmp_path / name, profile=SWEBENCH_RESOURCE_PROFILE)
        path = root / "skills/repository_repair/SKILL.md"
        with path.open("a", encoding="utf-8") as stream:
            stream.write(f"\n{name} candidate marker.\n")
        jiuwenswarm._select_workspace_tools(root)
        _, skills = load_agent_resources(root, tools)
        bound = jiuwenswarm._bind_skill_instructions(root, skills)
        instructions = (root / "prompts/system.md").read_bytes()
        assert f"{name} candidate marker".encode() in instructions
        assert bound["instructions_sha256"] == hashlib.sha256(instructions).hexdigest()
        assert load_agent_resources(root, tools) == (list(tools), [])
        evidence.append(bound)
    assert evidence[0]["files"] != evidence[1]["files"]
    assert evidence[0]["instructions_sha256"] != evidence[1]["instructions_sha256"]


def test_repository_workspace_guards_reject_worker_and_missing_image(tmp_path):
    from corsi.adapters.targets.harness.dispatch import dispatch_task

    with pytest.raises(ValueError, match="supported Harness Target"):
        asyncio.run(
            broker_task.run_task(
                SimpleNamespace(name="jiuwenswarm"),
                tmp_path,
                "Repair",
                {"repository_workspace": {}},
                worker_operation="edit",
            )
        )
    with pytest.raises(ValueError, match="requires a Broker Task image"):
        asyncio.run(
            dispatch_task(
                SimpleNamespace(container_image=None), tmp_path, "Repair", tmp_path, {"repository_workspace": {}}
            )
        )


def test_dsh_limit_requires_native_settlement_and_trusted_billing():
    steps = [{"type": "dsh_workspace_settled", "finish_reason": "error"}]
    ledger = dict(
        violations=["Trusted Messages call limit reached"],
        records=[dict(error=None, usage=dict(total_tokens=2))],
    )
    assert dsh.workspace_patch_stop(steps, ledger, 1) == "physical_call_limit"
    assert not dsh.workspace_patch_stop(steps, ledger, 2)
    assert not dsh.workspace_patch_stop([], ledger, 1)
    ledger["records"][0]["error"] = "upstream closed early"
    assert not dsh.workspace_patch_stop(steps, ledger, 1)
    ledger["violations"] = []
    ledger["records"][0].update(
        finish_reason="max_tokens",
        error="Messages generation stopped: max_tokens",
    )
    steps[0]["finish_reason"] = "max-tokens"
    assert dsh.workspace_patch_stop(steps, ledger, 1) == "output_limit"

    role_steps = [dict(type="dsh_workspace_settled", finish_reason="error")]
    role_ledger = dict(
        violations=[],
        records=[dict(error=None, usage=dict(total_tokens=2))],
        role_budget_rejections={"reader": {"reason": "model_role_call_budget", "count": 1}},
    )
    assert dsh.workspace_patch_stop(role_steps, role_ledger, 1) is None
    role_ledger.update(budget_exhausted=True, task_budget_rejections={"default": 1})
    assert dsh.workspace_patch_stop(role_steps, role_ledger, 1) == "physical_call_limit"
    assert dsh.workspace_patch_stop(role_steps, dict(role_ledger, violations=["policy violation"]), 1) is None


def test_jiuwen_output_limit_requires_native_settlement_and_trusted_billing():
    steps = [dict(type="jiuwen_workspace_settled", reason="pending_gateway_stop")]
    usage = dict(prompt_tokens=10, completion_tokens=32, total_tokens=42)
    last = dict(status_code=200, usage=usage, finish_reason="length", error="Model generation did not complete: length")
    audit = dict(violations=[], records=[dict(usage=usage, error=None), last])
    assert jiuwenswarm.workspace_patch_stop(steps, audit, 2) == "output_limit"
    assert not jiuwenswarm.workspace_patch_stop([], audit, 2)
    assert not jiuwenswarm.workspace_patch_stop(steps, dict(audit, violations=["policy violation"]), 2)
    last["usage"] = None
    assert not jiuwenswarm.workspace_patch_stop(steps, audit, 2)
    last.update(usage=usage, error="Model transport/protocol failure")
    assert not jiuwenswarm.workspace_patch_stop(steps, audit, 2)


def test_swebench_failure_classification_retryable_and_permanent():
    transport = [dict(type="model_usage", error_kind="transport", error_stage="request")]
    assert classify_failure("gateway error", transport, scoreable_workspace=True) == "transient"
    assert classify_failure("gateway error", transport) == "execution"

    record = dict(type="model_usage", status_code=200, error_kind="http_protocol", error_stage="response_stream")
    assert classify_failure("gateway error", [record], scoreable_workspace=True) == "transient"
    record["status_code"] = 403
    assert classify_failure("gateway error", [record], scoreable_workspace=True) == "configuration"

    tls_trace = [
        dict(type="model_usage", error_stage="request", error_kind="transport", network_error_type="tls_certificate")
    ]
    assert classify_failure("gateway error", tls_trace, scoreable_workspace=True) == "configuration"
    invalid_trace = [
        dict(type="model_usage", status_code=200, error_stage="response_json", error_kind="invalid_response")
    ]
    assert classify_failure("gateway error", invalid_trace, scoreable_workspace=True) == "execution"
    stream_trace = [dict(type="model_usage", error_stage="response_stream", error_kind="invalid_json", status_code=200)]
    assert classify_failure("gateway error", stream_trace, scoreable_workspace=True) == "transient"
    assert classify_failure("gateway error", stream_trace) == "execution"


def test_model_request_deadline_classification_uses_the_configured_policy():
    record = dict(type="model_usage", error_stage="response_headers", error_kind="timeout")
    assert classify_failure("gateway error", [record], model_request_timeout=5) == "model_request_timeout"
    record["request_policy"] = {"model_request_timeout": 3}
    assert classify_failure("gateway error", [record]) == "model_request_timeout"
    assert classify_failure("gateway error", [record], scoreable_workspace=True) == "transient"


@pytest.mark.parametrize("has_model_request", [True])
def test_swebench_timeout_retry_requires_empty_gateway_audit(has_model_request):
    trace = [
        dict(
            type="process_lifecycle",
            lifecycle=dict(
                returncode=124,
                process_exited=True,
                scope_closed=True,
            ),
        ),
        dict(type="task_container", removed=True),
        dict(type="trusted_model_gateway", violations=[], records=[{"status_code": 200}] if has_model_request else []),
    ]
    error = '{"code":"TIMEOUT","message":"Command timed out."}'
    assert jiuwenswarm.workspace_retry(error, trace, usage_complete=False) is (not has_model_request)


@pytest.mark.parametrize("case", ["settled_stop", "unclean_patch"])
def test_workspace_failure_requires_clean_container_and_settled_audit(
    tmp_path,
    monkeypatch,
    case,
):
    record = dict(
        status_code=200,
        error=None,
        usage=dict(prompt_tokens=8, completion_tokens=2, total_tokens=10),
    )
    records = [dict(record, finish_reason="tool_calls"), dict(record, finish_reason="stop")]
    if case == "settled_tool_calls":
        records[-1]["finish_reason"] = "tool_calls"
    if case in ("unsettled", "missing_finish"):
        records[-1]["finish_reason"] = None
    if case == "unsettled":
        records[-1].update(
            error="Model request unsettled after Target exit",
            error_kind="unsettled",
            error_stage="target_exit",
        )
    if case == "missing_usage":
        records[-1]["usage"] = None
    if case == "gateway_error":
        records[-1].update(status_code=402, error="Model HTTP 402")
    error = "Sandbox task failed or timed out"
    timed_out, exit_code, logs, patch = case != "not_timed_out", 1 if case == "other_exit" else 137, "", b"\x00"
    if case == "unclean_patch":
        # A complete native receipt and gateway limit are insufficient without Broker cleanup.
        error = "Native generation limit"
        native = json.dumps(
            dict(
                output="",
                error=error,
                steps=[
                    dict(type="jiuwen_workspace_settled", reason="pending_gateway_stop"),
                ],
            )
        ).encode()
        timed_out, exit_code = False, 0
        logs = base64.b64encode(struct.pack(">BxxxI", 1, len(native)) + native).decode()
        patch = b"--- a/file.txt\n+++ b/file.txt\n@@ -1 +1 @@\n-before\n+after\n"
        records[-1].update(finish_reason="length", error="Model generation did not complete: length")
    audit = dict(records=records, violations=["policy violation"] if case == "violation" else [])
    result = dict(
        timed_out=timed_out,
        exit_code=exit_code,
        logs=logs,
        files={task_workspace.LEGACY_PATCH_RESULT: base64.b64encode(patch).decode()},
        audit={"corsi-gateway-audit.json": base64.b64encode(json.dumps(audit).encode()).decode()},
    )

    def execute(request, *, cancelled):
        return dict(
            run_id=request["run_id"],
            resources={"task": "task-container"},
            image_id="test-image",
            cleanup_confirmed=case not in ("unclean", "unclean_patch"),
            result=result,
        )

    backend = "jiuwenswarm-source"
    monkeypatch.setattr(broker_task, "client_from_environment", lambda: SimpleNamespace(execute=execute))
    llm = dict(api_key="test-key", base_url="http://localhost", model_name="test-model", max_tokens=32)
    broker_adapter = SimpleNamespace(
        name=backend,
        llm_config=llm,
        timeout=10,
        upstream_stream=True,
        max_calls=24,
        container_image="test-image",
    )

    def run_task(resources, prompt, working, *, ctx):
        return asyncio.run(broker_task.run_task(broker_adapter, resources, prompt, ctx))

    target = AgentTarget.__new__(AgentTarget)
    target.config = dict(backend=backend, failure_policy="fail", provider="test")
    target.run_id = "test-run"
    adapter = SimpleNamespace(run_task=run_task)
    resources = materialize_benchmark(tmp_path / "candidate")
    store = SimpleNamespace(materialize=lambda _: nullcontext(resources))
    snapshot = SimpleNamespace(snapshot_id="candidate")
    task = SimpleNamespace(
        task_id="task",
        content_id="content",
        repetition=0,
        public_input={} if case == "not_swebench" else {"swebench_workspace": {}},
    )
    archive = SimpleNamespace(write_json_artifact=lambda path, _: {"path": path})

    with pytest.raises(AdapterError, match=error) as raised:
        target._execute(adapter, store, snapshot, archive, task, "task", llm, ())

    retryable = case in ("settled_stop", "settled_tool_calls")
    assert raised.value.retryable is retryable
    assert raised.value.fatal is not retryable
    facts = raised.value.facts
    assert facts["status"] == "failed"
    assert "model_patch" not in facts["output"]
    assert not any(
        step.get("type") in (task_workspace.LEGACY_STOP_EVENT, task_workspace.WORKSPACE_STOP_EVENT)
        for step in facts["output"]["trace"]
    )
    if retryable:
        assert facts["output"]["failure_kind"] == "transient"
        assert facts["token_usage"]["usage"] == dict(input_tokens=16, output_tokens=4)
    container = next(step for step in facts["output"]["trace"] if step["type"] == "task_container")
    assert container["timed_out"] is result["timed_out"]
    assert container["exit_code"] == result["exit_code"]


@pytest.mark.parametrize("missing", [None])
def test_swebench_incomplete_run_recovers_only_a_settled_noninteractive_round(missing):
    rows = {
        "interaction": dict(type="upstream_record", record=dict(event_type="interaction.auto_denied")),
        "round_error": dict(
            type="upstream_record",
            record=dict(
                event_type="execution.error",
                payload=dict(code="round_execution_error"),
            ),
        ),
        "process": dict(type="process_lifecycle", lifecycle=dict(process_exited=True, scope_closed=True)),
        "audit": dict(type="trusted_model_gateway", violations=[]),
    }
    trace = [row for name, row in rows.items() if name != missing]
    trace.append(
        dict(
            type="model_usage",
            agent_id="trusted-gateway",
            status_code=200,
            usage=None if missing == "usage" else {"total_tokens": 16},
        )
    )
    error = '{"code":"INCOMPLETE_RUN","message":"Runtime stream ended without a completion event."}'
    expected = "transient" if missing is None else "execution"
    target = AgentTarget.__new__(AgentTarget)
    target.config = dict(backend="jiuwenswarm")
    assert target._failure_kind(error, trace, workspace={}, usage_complete=True) == expected
    assert target._failure_kind(error, trace, workspace=None, usage_complete=True) == "execution"
    target.config = dict(backend="dsh")
    assert target._failure_kind(error, trace, workspace={}, usage_complete=True) == "execution"
