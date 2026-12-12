# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Consolidated SWE-bench evolution summary, historical reference, trace projection, and preflight contracts."""

import json
from hashlib import sha256

import pytest
import yaml

from adapters.benchmarks.swebench.official import EVALUATOR_VERSION
from corsi.contracts.models import FileState
from corsi.kernel.state.journal import Journal
from corsi.reports.swebench_evolution_summary import audit_evolution, compare, verify_resume
from corsi.run.run_format import FORMAT_FILE, validate
from corsi.run.swebench_reference import broker_readiness, child_config
from corsi.substrate.evaluation.evaluator import operator_feedback
from corsi.substrate.sandbox.client import BrokerClient
from corsi.substrate.sandbox.payload import TRANSPORT
from corsi.substrate.storage.archive import Archive, ArchiveError
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from corsi.views.swebench_reference import read_evaluation, read_historical_parent, read_reference
from corsi.views.swebench_trace import scored_trace
from tests.support.paths import PROJECT


def _write_json(root, path, value):
    destination = root / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(value).encode()
    destination.write_bytes(content)
    return sha256(content).hexdigest()


def _prepared_run(root, reference=None):
    gate = {"value": {"$type": "Decision", "fields": {"accepted": False, "reason": "unchanged"}}}
    gate_path = "runtime/gate.json"
    gate_ref = {"path": gate_path, "sha256": _write_json(root / "run", gate_path, gate)}
    store = SnapshotStore(root / "run", FileRules(lambda _: True, "test"))
    initial = store.save(
        build_snapshot(
            {
                "prompts/system.md": FileState(b"parent"),
                "configuration": FileState(b"fixed"),
            }
        )
    )
    candidate = store.save(
        build_snapshot(
            {
                "prompts/system.md": FileState(b"revised"),
                "configuration": FileState(b"fixed"),
            },
            parent=initial,
        )
    )
    terminal = dict(kind="attempt_finished", status="rejected_gate", reason="unchanged")
    run = dict(
        status="stopped",
        complete_read=True,
        run_id=root.name,
        root_id=initial.snapshot_id,
        selected_version=initial.snapshot_id,
        usage={"known_calls": 4, "known_tokens": 23},
        attempts=[
            dict(
                attempt_id="attempt-0",
                terminal=dict(event=terminal),
                records=[dict(event=dict(stage="gate", status="rejected", artifacts=[gate_ref]))],
            )
        ],
        evaluations=[
            dict(
                evaluation_id=name,
                split=split,
                complete=True,
                snapshot_id=candidate.snapshot_id if name.endswith(":candidate-val") else initial.snapshot_id,
                conditions=dict(grader="swebench:4.1.0", tasks=[[split, "content"]]),
                metrics=dict(resolved=0.0),
            )
            for name, split in (
                ("baseline", "val"),
                ("attempt-0:train", "train"),
                ("attempt-0:parent-val", "val"),
                ("attempt-0:candidate-val", "val"),
                ("test-audit", "test"),
            )
        ],
        call_artifacts={},
    )
    if reference is not None:
        path = "executions/call/artifacts/paired-reference.json"
        run["call_artifacts"]["attempt-0:diagnose"] = [
            dict(path=path, sha256=_write_json(root / "run", path, reference)),
        ]
    _write_json(root, "reports/report.json", run)
    return run


def test_summary_checks_gate_reference_and_matched_evaluations(tmp_path):
    ref = dict(
        run_id="dsh",
        evaluation_id="frozen-test",
        snapshot_id="dsh-root",
        items=[
            dict(task_id="train", content_id="content", repetition=0, resolved=1),
        ],
    )
    autonomous, paired = tmp_path / "autonomous", tmp_path / "paired"
    _prepared_run(autonomous)
    report = _prepared_run(paired, ref)
    left = audit_evolution(autonomous)
    right = audit_evolution(paired, reference=ref)
    assert compare(left, right)["paired"]["outcome"] == "rejected_gate"
    assert right["candidate_scope"]["paths"] == ["prompts/system.md"]

    report["evaluations"][-1]["conditions"]["tasks"] = [["different", "other"]]
    _write_json(paired, "reports/report.json", report)
    with pytest.raises(ValueError, match="different evaluation conditions"):
        compare(left, audit_evolution(paired, reference=ref))

    _write_json(paired / "run", "executions/call/artifacts/paired-reference.json", {})
    with pytest.raises(ValueError, match="Artifact changed"):
        audit_evolution(paired, reference=ref)


def test_verify_resume_accepts_reuse_and_rejects_new_bill(tmp_path, monkeypatch):
    report = _prepared_run(tmp_path)
    archive = tmp_path / "run" / "archive.jsonl"
    archive.write_bytes(b'{"sequence":1}\n')
    calls = []

    def invoke(command, *, check, timeout):
        calls.append(command)

    monkeypatch.setattr("subprocess.run", invoke)
    result = verify_resume(tmp_path)
    assert result["archive_unchanged"] is True
    assert result["known_calls"] == 4
    assert "--resume" in calls[0] and "--audit-final" in calls[0]

    def charged(command, *, check, timeout):
        report["usage"]["known_calls"] += 1
        _write_json(tmp_path, "reports/report.json", report)

    monkeypatch.setattr("subprocess.run", charged)
    with pytest.raises(ValueError, match="Resume changed"):
        verify_resume(tmp_path)


def _archived_reference(directory, *, evaluation_id, split, backend, named_patch=False):
    run = directory / "run"
    store = SnapshotStore(run, FileRules(lambda _: True, "fixture"))
    snapshot = store.save(build_snapshot({"solver.py": FileState(b"pass\n")}))
    archive = Archive(run, "old-run", snapshots={"old-run": store})
    snapshot_id = snapshot.snapshot_id
    journal = Journal(archive)
    journal.put(
        "recipe:identity",
        dict(
            run_id=archive.run_id,
            implementations={},
            config=dict(schema_version=1, orchestrator={}),
        ),
    )
    journal.put("recipe:root", dict(root_id=snapshot_id))
    journal.put("recipe:benchmark", dict(schema_version=1))
    archive.write_json_artifact(
        FORMAT_FILE,
        dict(
            schema_version=1,
            record_format="recipe-v1-orchestrator",
            framework_version="0.0.1",
        ),
    )

    grader = f"swebench:{EVALUATOR_VERSION}"
    output = dict(
        task_id="task",
        content_id="content",
        repetition=0,
        snapshot_id=snapshot_id,
        model_patch="preview" if named_patch else "fixed patch",
        trace=[dict(agent_id=backend)],
    )
    trace = archive.write_json_artifact("agent-outputs/result.json", output)
    execution = dict(status="completed", output=output, artifacts=[trace])
    if named_patch:
        patch = archive.write_artifact("agent-outputs/git.patch", b"fixed patch")
        execution["artifacts"].append(patch)
        execution["result_artifacts"] = {"git_patch": patch}
    grade = archive.write_json_artifact("swebench-grades/result.json", dict(resolved=1))
    report = archive.write_json_artifact(
        "evaluations/fixture/1.json",
        dict(
            kind="report",
            report=dict(
                run_id=archive.run_id,
                evaluation_id=evaluation_id,
                snapshot_id=snapshot_id,
                split=split,
                complete=True,
                conditions=dict(grader=grader, tasks=[["task", "content"]]),
                items=[
                    dict(
                        task_id="task",
                        snapshot_id=snapshot_id,
                        repetition=0,
                        status="graded",
                        score_source="graded",
                        scores=dict(resolved=1),
                        calls=[
                            dict(stage="execute", result=execution),
                            dict(stage="grade", result=dict(artifacts=[grade])),
                        ],
                    )
                ],
            ),
        ),
    )
    archive.append(
        dict(
            kind="evaluation_recorded",
            run_id=archive.run_id,
            record_id=f"fixture:{evaluation_id}",
            occurred_at="2026-11-19T15:00:00+08:00",
            evaluation_id=evaluation_id,
            snapshot=dict(run_id=archive.run_id, snapshot_id=snapshot_id),
            purpose=split,
            conditions=dict(
                split=split, task_ids=["task"], task_set_id="fixture", grader_id=grader, runtime_id="fixture"
            ),
            metrics=dict(resolved=1),
            metadata=dict(complete=True),
            artifacts=[report, grade],
        )
    )
    return snapshot_id, grade


@pytest.mark.parametrize(
    ("evaluation_id", "split", "backend", "named_patch"),
    [
        ("frozen-test", "test", "dsh", False),
        ("attempt-0:train", "train", "jiuwenswarm", True),
    ],
)
def test_reference_is_read_only_and_requires_committed_evidence(
    tmp_path,
    evaluation_id,
    split,
    backend,
    named_patch,
):
    snapshot_id, grade = _archived_reference(
        tmp_path,
        evaluation_id=evaluation_id,
        split=split,
        backend=backend,
        named_patch=named_patch,
    )
    run = tmp_path / "run"
    before = {path.relative_to(run): path.read_bytes() for path in run.rglob("*") if path.is_file()}

    def reference():
        if backend == "dsh":
            return read_reference(tmp_path, {"task"}, allow_subset=True)
        return read_historical_parent(tmp_path, {"task"})

    result = reference()
    assert (result["run_id"], result["snapshot_id"], result["evaluation_id"]) == (
        "old-run",
        snapshot_id,
        evaluation_id,
    )
    (item,) = result["items"]
    assert item["evidence"]["patch_sha256"] == sha256(b"fixed patch").hexdigest()
    assert item["evidence"]["grade"] == grade
    assert item["evidence"]["resolved"] == 1
    with pytest.raises(ValueError, match="record_format"):
        read_evaluation(tmp_path, evaluation_id)
    with pytest.raises(ValueError, match="record_format"):
        validate(run, None)
    assert {path.relative_to(run): path.read_bytes() for path in run.rglob("*") if path.is_file()} == before

    if named_patch:
        patch = run / "agent-outputs/git.patch"
        patch.write_bytes(b"changed patch")
        with pytest.raises(ValueError, match="differ|changed"):
            reference()
        patch.write_bytes(b"fixed patch")

    (run / grade["path"]).write_text('{"resolved":0}')
    with pytest.raises((ArchiveError, ValueError), match="changed"):
        reference()


def test_scored_pair_uses_only_final_successful_calls():
    error, status, stop_event = "transient target failure", "completed", "workspace_stop"
    old_ref = dict(path="agent-outputs/failed.json", sha256="old")
    old_grade = dict(path="swebench-grades/failed.json", sha256="old")
    trace = dict(path="agent-outputs/recovered.json", sha256="new")
    grade = dict(path="swebench-grades/recovered.json", sha256="new")
    output = dict(task_id="task", repetition=0, snapshot_id="root", content_id="input", model_patch="")
    failed_output = dict(output, trace=[dict(type=stop_event, reason="output_limit")])
    completed_output = dict(output, trace=[dict(type=stop_event, reason="turn_limit")])
    item = dict(
        task_id="task",
        repetition=0,
        snapshot_id="root",
        status="graded",
        score_source="graded",
        scores=dict(resolved=0),
        calls=[
            dict(stage="execute", error=error, result=dict(status=status, output=failed_output, artifacts=[old_ref])),
            dict(stage="execute", result=dict(status="completed", output=completed_output, artifacts=[trace])),
            dict(stage="grade", error="transient grader failure", result=dict(artifacts=[old_grade])),
            dict(stage="grade", result=dict(artifacts=[grade])),
        ],
    )
    private = scored_trace(item, backend="dsh", content_id="input", private_grade=True)
    assert (private["trace"], private["grade"], private["resolved"]) == (trace, grade, 0)
    assert private["termination"] == "turn_limit"
    public = operator_feedback(dict(split="train", items=[item]))["items"][0]
    assert scored_trace(public, backend="jiuwenswarm", content_id="input")["trace"] == trace
    assert scored_trace(public, backend="dsh", content_id="input", private_grade=True) is None
    item["calls"].pop(1)
    assert scored_trace(item, backend="dsh", content_id="input", private_grade=True) is None


def test_reference_preflight_checks_the_dsh_broker(monkeypatch, tmp_path):
    config = yaml.safe_load((PROJECT / "experiments/swebench/jiuwenswarm-trace-comparison-smoke.yaml").read_text())
    config["trace_reference"].update(
        broker_url_env="CORSI_DSH_BROKER_URL",
        broker_secret_file_env="CORSI_DSH_BROKER_SECRET_FILE",
    )
    monkeypatch.delenv("CORSI_DSH_BROKER_URL", raising=False)
    monkeypatch.delenv("CORSI_DSH_BROKER_SECRET_FILE", raising=False)
    monkeypatch.setenv("CORSI_BROKER_URL", "http://jiuwen.invalid")

    (missing,) = broker_readiness(config)
    assert missing["id"] == "broker.dsh_reference"
    assert missing["status"] == "fail"
    assert "CORSI_DSH_BROKER_URL" in missing["remediation"]

    secret = tmp_path / "auth"
    secret.write_text("a" * 32, encoding="utf-8")
    monkeypatch.setenv("CORSI_DSH_BROKER_URL", "http://dsh.invalid")
    monkeypatch.setenv("CORSI_DSH_BROKER_SECRET_FILE", str(secret))
    monkeypatch.setenv("MODEL_NAME", "model")
    capabilities = ["physical_max_calls"]

    def health(client):
        assert client.url.hostname == "dsh.invalid"
        return dict(transport=TRANSPORT, capabilities=capabilities, gateway_max_calls={"model": 24})

    monkeypatch.setattr(BrokerClient, "health", health)
    (unavailable,) = broker_readiness(config)
    assert unavailable["status"] == "fail"
    assert "transport capabilities" in unavailable["remediation"]
    capabilities.append("messages_sse")
    (ready,) = broker_readiness(config)
    assert ready["status"] == "pass"

    config["trace_reference"] = {"archive_env": "CORSI_SWEBENCH_PAIRED_ARCHIVE"}
    assert broker_readiness(config) == []


def test_reference_uses_its_own_gateway_and_inherits_workspace_cache(monkeypatch):
    config = yaml.safe_load((PROJECT / "experiments/swebench/jiuwenswarm-dsh-ahe-smoke.yaml").read_text())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fixture")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://host.docker.internal:8080/anthropic")
    monkeypatch.setenv("MODEL_NAME", "fixture")
    monkeypatch.setenv("CORSI_BROKER_URL", "http://primary.invalid")
    assert broker_readiness(config)[0]["status"] == "pass"
    child = child_config(config)
    assert child["broker"] == {"max_calls": 24}
    assert child["artifact_stores"] == {
        "CORSI_SWEBENCH_WORKSPACE_ARTIFACTS": {"dataset_cache": "workspaces"},
    }
    assert child["agent"]["target"]["api_key_env"] == "ANTHROPIC_API_KEY"
