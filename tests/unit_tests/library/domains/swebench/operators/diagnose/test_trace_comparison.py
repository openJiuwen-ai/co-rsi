# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest
import yaml

from adapters.benchmarks.swebench.lite import validate_selection
from corsi.run.experiment import load_experiment
from corsi.run.swebench_reference import child_config, validate
from corsi.substrate.evaluation.evaluator import operator_feedback
from corsi.views.swebench_trace import scored_trace
from library.domains.swebench.operators.diagnose.trace_comparison import (
    TraceComparisonDiagnose,
    trace_excerpt,
)
from tests.support.paths import PROJECT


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
