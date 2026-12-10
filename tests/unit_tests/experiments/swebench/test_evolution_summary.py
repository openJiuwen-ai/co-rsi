# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
from hashlib import sha256

import pytest

from corsi.contracts.models import FileState
from corsi.reports.swebench_evolution_summary import audit_evolution, compare, verify_resume
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot


def write_json(root, path, value):
    destination = root / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(value).encode()
    destination.write_bytes(content)
    return sha256(content).hexdigest()


def prepared_run(root, reference=None):
    gate = {"value": {"$type": "Decision", "fields": {"accepted": False, "reason": "unchanged"}}}
    gate_path = "runtime/gate.json"
    gate_ref = {"path": gate_path, "sha256": write_json(root / "run", gate_path, gate)}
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
            dict(path=path, sha256=write_json(root / "run", path, reference)),
        ]
    write_json(root, "reports/report.json", run)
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
    prepared_run(autonomous)
    report = prepared_run(paired, ref)
    left = audit_evolution(autonomous)
    right = audit_evolution(paired, reference=ref)
    assert compare(left, right)["paired"]["outcome"] == "rejected_gate"
    assert right["candidate_scope"]["paths"] == ["prompts/system.md"]

    report["evaluations"][-1]["conditions"]["tasks"] = [["different", "other"]]
    write_json(paired, "reports/report.json", report)
    with pytest.raises(ValueError, match="different evaluation conditions"):
        compare(left, audit_evolution(paired, reference=ref))

    write_json(paired / "run", "executions/call/artifacts/paired-reference.json", {})
    with pytest.raises(ValueError, match="Artifact changed"):
        audit_evolution(paired, reference=ref)


def test_verify_resume_accepts_reuse_and_rejects_new_bill(tmp_path, monkeypatch):
    report = prepared_run(tmp_path)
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
        write_json(tmp_path, "reports/report.json", report)

    monkeypatch.setattr("subprocess.run", charged)
    with pytest.raises(ValueError, match="Resume changed"):
        verify_resume(tmp_path)
