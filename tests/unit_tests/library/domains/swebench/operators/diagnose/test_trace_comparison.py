# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest
import yaml

from adapters.benchmarks.swebench.lite import validate_selection
from corsi.run.experiment import load_experiment
from corsi.run.swebench_reference import child_config, validate
from corsi.substrate.evaluation.evaluator import operator_feedback
from corsi.views.swebench_trace import scored_trace, tool_actions
from library.domains.swebench.operators.diagnose.trace_comparison import (
    TraceComparisonDiagnose,
    trace_excerpt,
)
from tests.support.paths import PROJECT


def test_native_tool_calls_keep_arguments_and_trace_positions():
    jiuwen = dict(
        type="upstream_record",
        record=dict(
            event_type="chat.tool_call",
            payload=dict(
                tool_call=dict(
                    tool_call_id="read",
                    name="read_file",
                    arguments='{"file_path":"module.py"}',
                )
            ),
        ),
    )
    dsh = dict(
        type="runtime_event",
        record=dict(
            type="tool/call",
            data=dict(callId="bash", name="bash", arguments='{"command":"cat module.py"}'),
        ),
    )
    assert tool_actions([{}, jiuwen], "jiuwenswarm") == [
        dict(trace_index=1, phase="call", call_id="read", tool="read_file", action="inspect", file_path="module.py"),
    ]
    assert tool_actions([dsh], "dsh")[0]["command"] == "cat module.py"


def test_scored_zero_is_kept_and_facility_failure_is_excluded():
    trace = dict(path="agent-outputs/trace.json", sha256="trace")
    grade = dict(path="swebench-grades/grade.json", sha256="grade")
    item = dict(
        task_id="task",
        repetition=0,
        snapshot_id="root",
        status="graded",
        score_source="graded",
        scores=dict(resolved=0),
        calls=[
            dict(
                stage="execute",
                result=dict(
                    artifacts=[trace],
                    output=dict(
                        task_id="task",
                        repetition=0,
                        snapshot_id="root",
                        content_id="input",
                        model_patch="",
                    ),
                ),
            ),
            dict(stage="grade", result=dict(artifacts=[grade])),
        ],
    )
    scored = scored_trace(item, backend="jiuwenswarm", content_id="input", private_grade=True)
    assert (scored["resolved"], scored["trace"], scored["grade"]) == (0, trace, grade)
    assert scored["patch_empty"] is True
    public = operator_feedback(dict(split="train", items=[item]))["items"][0]
    assert scored_trace(public, backend="jiuwenswarm", content_id="input")["resolved"] == 0
    assert scored_trace(public, backend="dsh", content_id="input", private_grade=True) is None
    item.update(status="error", score_source="failure")
    assert scored_trace(item, backend="jiuwenswarm", content_id="input") is None


def test_public_comparison_and_control_share_the_frozen_dataset():
    root = PROJECT / "experiments/swebench"
    control = load_experiment(root / "jiuwenswarm-component.yaml")["config"]
    paired = load_experiment(root / "jiuwenswarm-trace-comparison.yaml")["config"]
    reference = child_config(paired)
    assert paired["benchmark"]["config"]["counts"] == {"train": 24, "val": 12, "test": 24}
    roles = paired["benchmark"]["config"]["instances"]
    assert reference["benchmark"]["config"]["instances"] == {
        "train": [],
        "val": [],
        "test": roles["train"],
    }
    for config in (control, paired):
        config.pop("name")
        config.pop("trace_reference", None)
        config["orchestrator"]["operators"].pop("diagnose")
    assert paired == control


def test_lite_selection_refuses_cross_role_leakage():
    selection = dict(train=["task"], val=["task"], test=["another"])
    with pytest.raises(ValueError, match="distinct tasks"):
        validate_selection(selection, dict(train=1, val=1, test=1))


def test_formal_trace_budget_keeps_action_names_offsets_and_edit_outcomes():
    events = [
        dict(
            trace_index=n,
            phase="call",
            tool="read_file",
            action="inspect",
            file_path="src/" + "long_module_name_" * 16 + ".py",
        )
        for n in range(70)
    ]
    events.extend(
        [
            dict(trace_index=80, phase="call", tool="write_file", action="edit", file_path="src/fix.py"),
            dict(trace_index=82, phase="result", tool="write_file", action="edit", ok=False),
            dict(trace_index=85, phase="result", tool="write_file", action="edit", ok=True),
        ]
    )
    budget = 60000 // (24 * 3)
    compact = trace_excerpt(events, budget)
    assert len(compact) <= budget
    excerpt = json.loads(compact)
    assert excerpt["calls"] == {"inspect": 70, "edit": 1}
    assert excerpt["omitted_events"] + len(excerpt["events"]) == len(events)
    assert {80, 82, 85} <= {event["trace_index"] for event in excerpt["events"]}
    assert {event["action"] for event in excerpt["events"]} == {"inspect", "edit"}
    original = {event["trace_index"]: event for event in events}
    for event in excerpt["events"]:
        assert event == {key: original[event["trace_index"]][key] for key in event}


def test_duplicate_historical_trace_fails_identity_validation_before_reading_content():
    dsh = dict(task_id="task", content_id="input", repetition=0, evidence=dict(snapshot_id="dsh-root"))
    jiuwen = dict(dsh, evidence=dict(snapshot_id="jiuwen-root"))
    reference = dict(
        run_id="dsh-run",
        evaluation_id="frozen-test",
        snapshot_id="dsh-root",
        items=[dsh],
        historical_parent=dict(
            run_id="jiuwen-run",
            evaluation_id="attempt-0:train",
            snapshot_id="jiuwen-root",
            items=[jiuwen, dict(task_id="task", repetition=0)],
        ),
    )
    with pytest.raises(ValueError, match="Historical JiuwenSwarm Train identity differs"):
        TraceComparisonDiagnose(
            policy=dict(strategy="component_rca", editable_components=["instruction"], readonly_components=[]),
            declarations=dict(instruction=["prompts/system.md"]),
            reference=reference,
        )


def test_source_requires_paired_ahe_and_retains_archive_mode():
    root = PROJECT / "experiments/swebench"
    legacy = load_experiment(root / "jiuwenswarm-trace-comparison.yaml")["config"]
    legacy["agent"]["backend"] = "jiuwenswarm-source"
    with pytest.raises(ValueError, match="SwebenchAHEDebugger"):
        validate(legacy)
    config = yaml.safe_load((root / "jiuwenswarm-dsh-ahe-formal.yaml").read_bytes())
    validate(config)
    assert (
        child_config(config)["benchmark"]["config"]["instances"]["test"]
        == (config["benchmark"]["config"]["instances"]["train"])
    )
    config["trace_reference"] = {"archive_env": "CORSI_SWEBENCH_PAIRED_ARCHIVE"}
    validate(config)
    config["agent"]["backend"] = "jiuwenswarm"
    with pytest.raises(ValueError, match="requires the JiuwenSwarm source Target"):
        validate(config)


def test_ahe_debugger_exposes_paired_traces_and_previous_attribution(monkeypatch):
    from types import SimpleNamespace

    from library.algorithms.ahe.operators.diagnose import ahe_debugger
    from library.domains.swebench.operators.diagnose.swebench_ahe import SwebenchAHEDebugger

    pair = dict(
        task_id="task",
        repetition=0,
        jiuwenswarm=dict(resolved=0, patch_empty=True, patch_sha256="a" * 64, events="[]"),
        dsh=dict(resolved=1, patch_empty=False, patch_sha256="b" * 64, events="[]"),
    )
    debugger = SwebenchAHEDebugger.__new__(SwebenchAHEDebugger)
    debugger.comparison = SimpleNamespace(paired_evidence=lambda *_: [pair])
    monkeypatch.setattr(ahe_debugger, "task_scores", lambda *_: {"task": 0})
    requests, stored = {}, {}
    monkeypatch.setattr(
        ahe_debugger,
        "invoke",
        lambda ctx, key, prompt, payload: requests.setdefault(key, (prompt, payload))[0],
    )
    ctx = SimpleNamespace(
        config=dict(
            primary_metric="resolved",
            ahe=json.dumps(
                dict(
                    max_evidence_chars=60000,
                    use_debugger=True,
                    debugger_max_tasks=1,
                )
            ),
        ),
        inputs=dict(
            train_inputs={},
            declined_edits=[],
            previous_attribution=dict(changes=["prior"]),
            previous_manifest=dict(edits=["source.py"]),
            rollback_sources={"source.py": "old"},
        ),
        record=stored.__setitem__,
    )
    report = debugger.diagnose(SimpleNamespace(snapshot_id="root"), {"items": []}, ctx)
    assert "agent.work.normal" in requests["ahe-task-0"][0]
    assert "git_patch" in requests["ahe-task-0"][0]
    assert "scored_answers" not in requests["ahe-task-0"][0]
    assert json.loads(requests["ahe-task-0"][1]["evidence"])["trace_pairs"] == [pair]
    assert stored["ahe-evidence"]["previous_change_evaluation"]["changes"] == ["prior"]
    assert "source.py" in report.summary and "prior" in report.summary


@pytest.mark.parametrize("paired", [False, True])
def test_formal_ahe_editor_keeps_direct_scores_patches_and_action_offsets(monkeypatch, paired):
    from types import SimpleNamespace

    from library.algorithms.ahe.operators.diagnose import ahe_debugger
    from library.algorithms.ahe.operators.optimize import ahe_liteagent_mutator as mutator
    from library.domains.swebench.operators.diagnose.swebench_ahe import (
        SwebenchAHEDebugger,
        SwebenchPatchDebugger,
    )

    def trace_side(index, score):
        events = [
            dict(
                trace_index=index + n,
                phase="call",
                tool="read_file",
                action="inspect",
                path="src/" + "long_module_name_" * 16 + ".py",
            )
            for n in range(1, 31)
        ]
        events.append(dict(trace_index=index, phase="result", tool="write_file", action="edit", ok=True))
        return dict(resolved=score, patch_empty=not score, patch_sha256="a" * 64, events=trace_excerpt(events, 800))

    ids = [f"repo__project-{index}" for index in range(24)]
    pairs = [
        dict(
            task_id=task,
            repetition=0,
            jiuwenswarm=trace_side(100 * index, index % 2),
            dsh=trace_side(100 * index + 50, 1),
            historical_jiuwenswarm=trace_side(100 * index + 90, 0),
        )
        for index, task in enumerate(ids)
    ]
    trace = [
        {"raw_event": "trace " * 15000},
        dict(
            type="upstream_record",
            record=dict(
                event_type="chat.tool_call",
                payload=dict(
                    tool_call=dict(tool_call_id="write", name="write_file", arguments='{"path":"src/fix.py"}'),
                ),
            ),
        ),
    ]
    model_patch = "+patch\n" * 1000
    items = [
        dict(
            task_id=task,
            repetition=0,
            status="graded",
            score_source="graded",
            scores={"resolved": index % 2},
            calls=[
                dict(
                    stage="execute",
                    result=dict(
                        output=dict(
                            model_patch=model_patch,
                            trace=trace,
                        )
                    ),
                )
            ],
        )
        for index, task in enumerate(ids)
    ]
    if paired:
        debugger = SwebenchAHEDebugger.__new__(SwebenchAHEDebugger)
        debugger.comparison = SimpleNamespace(paired_evidence=lambda *_: pairs)
    else:
        debugger = SwebenchPatchDebugger()
    stored, prompts = {}, []
    limit = 60000
    ctx = SimpleNamespace(
        config=dict(
            primary_metric="resolved",
            ahe=json.dumps(
                dict(
                    max_evidence_chars=limit,
                    use_debugger=True,
                    debugger_max_tasks=8,
                )
            ),
            scope=json.dumps(dict(editable_globs=["src/**"])),
        ),
        inputs=dict(
            train_inputs={},
            declined_edits=[],
            previous_attribution={"changes": "Prior " * 12000},
            previous_manifest={},
            rollback_sources={},
        ),
        record=stored.__setitem__,
        model=object(),
    )
    monkeypatch.setattr(ahe_debugger, "invoke", lambda *_: "Debugger report " * 500)
    report = debugger.diagnose(SimpleNamespace(snapshot_id="a" * 64), {"items": items}, ctx)

    def edit(candidate, context, prompt, rounds):
        prompts.append(prompt)
        return "", {}

    monkeypatch.setattr(mutator, "edit_workspace", edit)
    editor = mutator.AHELiteAgentMutator(
        objective="Improve repository repair",
        optimization_object={"kind": "harness"},
        workspace_rounds=14,
        workspace_diagnosis_chars=limit,
    )
    editor.optimize(None, report, ctx)
    delivered = prompts[0].split("DIAGNOSIS:\n", 1)[1].split("\n\n## Delivery", 1)[0]
    assert len(delivered) <= limit
    summary = json.loads(delivered)["summary"]
    assert set(summary["rollouts"]) == set(ids)
    assert summary["agent_debugger_overview"].startswith("Debugger report ")
    assert len(summary["agent_debugger_reports"]) == 8
    for index, task in enumerate(ids):
        row = summary["rollouts"][task]
        assert row["score"] == index % 2
        patch = row["scored_patches"][0]
        assert "patch_sha256" in patch and patch["patch_excerpt_incomplete"] is True
        assert patch["patch_excerpt"] and model_patch.startswith(patch["patch_excerpt"])
        archived = stored["ahe-evidence"]["rollouts"][task]
        assert archived["items"] == [items[index]]
        if paired:
            assert "scored_actions" not in row
            pair = row["trace_pairs"][0]
            for side, offset in (("jiuwenswarm", 0), ("dsh", 50), ("historical_jiuwenswarm", 90)):
                assert pair[side]["resolved"] == pairs[index][side]["resolved"]
                assert pair[side]["patch_empty"] == pairs[index][side]["patch_empty"]
                assert any(event["trace_index"] == index * 100 + offset for event in pair[side]["events"])
            assert archived["trace_pairs"] == [pairs[index]]
        else:
            events = row["scored_actions"][0]["events"]
            assert events[0]["trace_index"] == 1 and events[0]["action"] == "edit"


def test_swebench_ahe_control_uses_the_scored_checkout_patch(monkeypatch):
    from hashlib import sha256
    from types import SimpleNamespace

    from library.algorithms.ahe.operators.diagnose import ahe_debugger
    from library.domains.swebench.operators.diagnose.swebench_ahe import SwebenchPatchDebugger

    patch = "diff --git a/file.py b/file.py\n" + "+test\n" * 200
    calls = [
        dict(
            stage="execute",
            result=dict(
                status="completed",
                output=dict(
                    answer="Separate conversational reply",
                    model_patch=candidate,
                ),
            ),
        )
        for candidate in ("Prior execution", patch)
    ]
    items = [
        dict(task_id="task", repetition=0, status="graded", score_source="graded", scores=dict(resolved=1), calls=calls)
    ]
    requests = {}

    def invoke(ctx, key, prompt, payload):
        requests[key] = prompt, json.loads(payload["evidence"])
        return "Review repository edit"

    monkeypatch.setattr(ahe_debugger, "invoke", invoke)
    ctx = SimpleNamespace(
        config=dict(
            primary_metric="resolved",
            ahe=json.dumps(
                dict(
                    max_evidence_chars=60000,
                    use_debugger=True,
                    debugger_max_tasks=1,
                )
            ),
        ),
        inputs=dict(train_inputs={}, declined_edits=[]),
        record=lambda *_: None,
    )
    report = SwebenchPatchDebugger().diagnose(SimpleNamespace(snapshot_id="root"), {"items": items}, ctx)
    prompt, task_evidence = requests["ahe-task-0"]
    assert "as git_patch" in prompt and "scored_answers" not in prompt
    assert task_evidence["scored_patches"] == [
        dict(
            repetition=0,
            patch_empty=False,
            patch_sha256=sha256(patch.encode()).hexdigest(),
            patch_excerpt=patch[:1000],
            patch_excerpt_incomplete=True,
        )
    ]
    assert (
        json.loads(report.summary)["patch_path_examples"]["task"]["scored_patches"] == (task_evidence["scored_patches"])
    )


def test_ahe_debugger_prioritizes_reference_wins_and_keeps_a_success():
    from library.domains.swebench.operators.diagnose.swebench_ahe import SwebenchAHEDebugger

    def row(jiuwen, dsh):
        return dict(
            score=jiuwen,
            trace_pairs=[
                dict(jiuwenswarm=dict(resolved=jiuwen), dsh=dict(resolved=dsh)),
            ],
        )

    rows = {"both-lost": row(0, 0), "dsh-win": row(0, 1), "jiuwen-win": row(1, 0)}
    debugger = SwebenchAHEDebugger.__new__(SwebenchAHEDebugger)
    assert debugger.debugger_tasks(rows, 1) == ["dsh-win"]
    assert debugger.debugger_tasks(rows, 2) == ["dsh-win", "jiuwen-win"]


@pytest.mark.parametrize("scale", ["smoke", "formal"])
def test_ahe_control_and_paired_arms_use_the_same_conditions(scale):
    directory = PROJECT / "experiments/swebench"
    paired = yaml.safe_load((directory / f"jiuwenswarm-dsh-ahe-{scale}.yaml").read_bytes())
    control = yaml.safe_load((directory / f"jiuwenswarm-ahe-control-{scale}.yaml").read_bytes())
    validate(paired)
    validate(control)
    assert "trace_reference" not in control
    paired.pop("trace_reference")
    for config, name in ((paired, "SwebenchAHEDebugger"), (control, "SwebenchPatchDebugger")):
        config.pop("name")
        flow = config["orchestrator"]
        assert flow["operators"].pop("diagnose")["name"] == name
        assert flow["operators"]["rollout"]["config"]["num_epochs"] == flow["config"]["max_steps"]
    assert paired == control
