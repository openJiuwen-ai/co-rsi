# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Evaluation scheduling, scoring and feedback boundaries."""

import pytest

from corsi.substrate.evaluation.evaluator import AdapterError, Recovery, operator_feedback
from tests.support.evaluation import run, setup

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("failure", [False, True])
def test_explicit_public_grading_projection_survives_feedback_without_private_calls(failure):
    evaluator, _, benchmark, _ = setup("val")
    public = {"cases": [{"case_id": "case-1", "elapsed_us": 2.5}]}

    def grade(*args, **kwargs):
        if failure:
            raise AdapterError(
                "private grading error", facts={"public_feedback": public, "answer": "hidden"}
            )
        return dict(
            scores={"score": 1},
            artifacts=[{"path": "private.json", "sha256": "private"}],
            public_feedback=public,
        )

    benchmark.grade = grade
    report = run(evaluator, split="val")
    visible = operator_feedback(report)
    assert visible["public_feedback"][0]["public_feedback"] == public
    assert "hidden" not in str(visible) and "private" not in str(visible)
    assert operator_feedback(dict(report, split="test")) is None
    train = operator_feedback(dict(report, split="train"))
    assert train["items"][0]["public_feedback"] == public
    assert all(c["stage"] == "execute" for i in train["items"] for c in i["calls"])


def test_grade_retry_keeps_output_and_zero_stops():
    evaluator, target, benchmark, facts = setup(failures=2)
    report = run(evaluator)
    assert report["complete"] and report["valid"] == 10
    assert len(target.calls) == 10 and benchmark.calls == 12
    assert report["items"][0]["retries"] == 2
    assert [f["kind"] for f in facts[:6]] == [
        "plan",
        "call_started",
        "call",
        "call_started",
        "call",
        "recovery",
    ]
    assert report["denominator"] == 10


def test_exhaustion_continues_and_preserves_failure_scoring():
    evaluator, target, _, _ = setup(failures=3)
    report = run(evaluator)
    assert len(target.calls) == 10
    assert report["errors"] == 1 and report["valid"] == 9
    assert report["coverage"] == 0.9 and report["denominator"] == 10
    assert report["complete"] and report["failure_scored"] == 1


def test_failure_score_completes_gate_without_changing_coverage():
    evaluator, _, benchmark, _ = setup("val", failures=3)
    benchmark.failure_scores = {"score": -1}
    report = run(evaluator, split="val")
    assert report["complete"] and report["denominator"] == 10
    assert report["coverage"] == 0.9 and report["failure_scored"] == 1
    assert report["metrics"]["score"] == -0.1
    assert "items" not in operator_feedback(report)
    assert operator_feedback(dict(report, split="test")) is None


def test_subset_and_repetitions():
    evaluator, target, _, _ = setup()
    report = run(evaluator, task_ids=("2", "1"), repetitions=3)
    assert report["planned"] == 6 and report["complete"]
    assert set(target.calls) == {"1", "2"}
    assert len({(i["task_id"], i["repetition"]) for i in report["items"]}) == 6


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(task_ids=("bad",)),
        dict(repetitions=0),
        dict(execution_timeout=float("inf")),
        dict(recovery=Recovery(max_retries=-1)),
    ],
)
def test_invalid_plan_has_no_side_effects(kwargs):
    evaluator, target, _, facts = setup()
    with pytest.raises(ValueError):
        run(evaluator, **kwargs)
    assert not facts and not target.calls


def test_empty_and_cancelled():
    evaluator, _, _, _ = setup()
    assert not run(evaluator, task_ids=())["complete"]
    report = run(evaluator, cancelled=lambda: True)
    assert report["not_started"] == 10 and report["complete"]
    assert report["failure_scored"] == 10 and report["coverage"] == 0


def test_storage_error_stops_without_reexecuting():
    facts = []

    def save(fact):
        facts.append(fact)
        if fact["kind"] == "call":
            raise OSError("disk full")

    evaluator, target, benchmark, _ = setup(save=save)
    with pytest.raises(OSError):
        run(evaluator)
    assert len(target.calls) == 1 and benchmark.calls == 0
    assert facts[-1]["call"]["result"]["output"] == {"n": 0}


def test_conditions_exclude_snapshot_and_include_grader():
    evaluator, _, benchmark, _ = setup()
    first = run(evaluator)
    second = evaluator.evaluate(run_id="r", evaluation_id="e2", snapshot_id="other", split="train")
    assert first["conditions_id"] == second["conditions_id"]
    benchmark.grader_id = "changed"
    assert run(evaluator)["conditions_id"] != first["conditions_id"]


def test_validation_accepts_reordering_rejects_identity_errors():
    import copy

    from corsi.substrate.evaluation.evaluator import validate_comparable, validate_report

    evaluator, _, _, _ = setup("val")
    report = run(evaluator, split="val")
    other = copy.deepcopy(report)
    other["items"].reverse()
    validate_comparable(report, other)
    for mutation in ("duplicate", "snapshot", "missing"):
        broken = copy.deepcopy(report)
        if mutation == "duplicate":
            broken["items"].append(broken["items"][0])
        elif mutation == "snapshot":
            broken["items"][0]["snapshot_id"] = "wrong"
        else:
            broken["items"].pop()
        with pytest.raises(ValueError):
            validate_report(broken)


def test_target_recovery_and_fatal_stop():
    evaluator, target, _, _ = setup()
    execute = target.execute
    calls = []

    def unstable(snapshot_id, task, *, timeout):
        calls.append(task.task_id)
        if len(calls) == 1:
            raise AdapterError("temporary", retryable=True)
        return execute(snapshot_id, task, timeout=timeout)

    target.execute = unstable
    report = run(evaluator)
    assert report["complete"] and calls[:2] == ["0", "0"]

    def fatal(*args, **kwargs):
        raise AdapterError("shared facility down", fatal=True)

    target.execute = fatal
    report = run(evaluator)
    assert report["errors"] == 1 and report["not_started"] == 9


def test_total_deadline_includes_backoff():
    evaluator, target, _, _ = setup(failures=20)
    now = [0.0]
    evaluator.clock = lambda: now[0]
    evaluator.wall_clock = lambda: now[0]

    def sleep(delay):
        now[0] += delay

    evaluator.sleep = sleep
    evaluator.jitter = lambda low, high: high
    report = run(evaluator, total_timeout=0.5)
    assert now[0] == 0.5 and len(target.calls) == 1
    assert report["cancelled"] == 1 and report["not_started"] == 9


@pytest.mark.parametrize("missing", [None, {}, 0])
def test_gate_rejects_missing_parent(missing):
    from corsi.contracts.validation import InvalidEvaluationResult, validate_gate_inputs

    evaluator, _, _, _ = setup("val")
    report = run(evaluator, split="val")
    with pytest.raises(InvalidEvaluationResult):
        validate_gate_inputs(
            report,
            missing,
            candidate_id="snapshot",
            parent_id="snapshot",
            conditions=report["conditions"],
        )


@pytest.mark.parametrize(
    "key,value",
    [
        ("grader", "different"),
        ("runtime", "different"),
        ("repetitions", 2),
        ("seed", 12),
        ("execution_timeout", 30),
        ("tasks", [["other", "content"]]),
    ],
)
def test_gate_rejects_changed_conditions(key, value):
    import copy

    from corsi.contracts.validation import InvalidEvaluationResult, validate_gate_inputs

    evaluator, _, _, _ = setup("val")
    report = run(evaluator, split="val")
    parent = copy.deepcopy(report)
    parent["conditions"][key] = value
    with pytest.raises(InvalidEvaluationResult):
        validate_gate_inputs(
            report,
            parent,
            candidate_id="snapshot",
            parent_id="snapshot",
            conditions=report["conditions"],
        )


@pytest.mark.parametrize("score", [float("nan"), float("inf"), True, "0.5"])
def test_nonfinite_or_malformed_metrics(score):
    from corsi.contracts.evaluation import validate_report

    evaluator, _, _, _ = setup()
    report = run(evaluator)
    report["items"][0]["scores"]["score"] = score
    with pytest.raises(ValueError):
        validate_report(report)


@pytest.mark.parametrize("split", ["train", "test"])
def test_gate_rejects_other_splits(split):
    from corsi.contracts.validation import InvalidEvaluationResult, validate_gate_inputs

    evaluator, _, _, _ = setup(split)
    report = run(evaluator, split=split)
    with pytest.raises(InvalidEvaluationResult):
        validate_gate_inputs(
            report,
            report,
            candidate_id="snapshot",
            parent_id="snapshot",
            conditions=report["conditions"],
        )


@pytest.mark.parametrize("split", ["val", "test"])
def test_rollout_rejects_non_train_feedback(split):
    from corsi.contracts.validation import InvalidEvaluationResult, validate_train_feedback

    evaluator, _, _, _ = setup(split)
    report = run(evaluator, split=split)
    with pytest.raises(InvalidEvaluationResult):
        validate_train_feedback(report, parent_id="snapshot", conditions=report["conditions"])


def test_multiple_metrics_are_not_normalized():
    evaluator, _, benchmark, _ = setup()
    benchmark.metrics = {
        "latency": {"unit": "ms", "direction": "minimize", "aggregation": "mean"},
        "accuracy": {
            "unit": "fraction",
            "direction": "maximize",
            "aggregation": "mean",
            "zero_is_failure": True,
        },
    }
    benchmark.failure_scores = {"latency": 1000, "accuracy": 0}
    benchmark.grade = lambda *args, **kwargs: {"latency": 120, "accuracy": 0}
    benchmark.aggregate = lambda scores: scores[0]
    report = run(evaluator, repetitions=3)
    assert report["complete"] and report["metrics"] == {"latency": 120, "accuracy": 0}
    assert report["denominator"] == 30


def test_archive_persists_each_fact_before_grading(tmp_path):
    import json

    from corsi.contracts.models import FileState
    from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
    from corsi.substrate.storage.archive import Archive
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot

    snapshots = SnapshotStore(tmp_path, FileRules(lambda _: True, "all"))
    snapshot = snapshots.save(build_snapshot({"target.py": FileState(b"print(1)")}))
    archive = Archive(tmp_path, "run", snapshots={"run": snapshots})
    recorder = EvaluationRecorder(archive)
    evaluator, _, benchmark, _ = setup("val", save=recorder)
    grade = benchmark.grade

    def checked_grade(*args, **kwargs):
        paths = list(tmp_path.glob("evaluations/*/*.json"))
        assert any(json.loads(p.read_text()).get("kind") == "call" for p in paths)
        return grade(*args, **kwargs)

    benchmark.grade = checked_grade
    report = evaluator.evaluate(
        run_id="run", evaluation_id="eval", snapshot_id=snapshot.snapshot_id, split="val"
    )
    reopened = Archive(tmp_path, "run", snapshots={"run": snapshots})
    record = reopened.evaluation("eval")["event"]
    final = json.loads((tmp_path / record["artifacts"][-1]["path"]).read_text())
    assert final["report"] == report
    feedback = reopened.operator_history()[0]["event"]
    assert "artifacts" not in feedback and "metadata" not in feedback


def test_gate_settings_are_fixed_per_run():
    evaluator, _, benchmark, _ = setup("val")
    run(evaluator, split="val")
    benchmark.runtime_id = "different-machine"
    with pytest.raises(ValueError, match="fixed"):
        run(evaluator, split="val")


@pytest.mark.parametrize(
    "field,value",
    [
        ("valid", 11),
        ("coverage", 1.5),
        ("denominator", 100),
        ("complete", 1),
        ("metrics", {"score": float("nan")}),
    ],
)
def test_report_summary_cannot_claim_more_than_results(field, value):
    from corsi.contracts.evaluation import validate_report

    evaluator, _, _, _ = setup()
    report = run(evaluator)
    report[field] = value
    with pytest.raises(ValueError):
        validate_report(report)


@pytest.mark.parametrize(
    "output", [42, {"document": "artifact:sha256"}, {"answer": "yes", "trajectory": ["tool call"]}]
)
def test_output_forms_without_mandatory_trajectory(output):
    evaluator, target, _, _ = setup()
    target.execute = lambda *args, **kwargs: dict(output=output, elapsed=0.1, status="completed")
    assert run(evaluator)["complete"]


def test_no_output_candidate_failure_is_graded_without_retry():
    evaluator, target, benchmark, _ = setup()
    target.execute = lambda *args, **kwargs: dict(output=None, elapsed=0.1, status="failed")
    report = run(evaluator)
    assert report["complete"] and benchmark.calls == 10
    assert report["metrics"]["score"] == 0


def test_shared_retry_budget_between_execution_and_grading():
    evaluator, target, benchmark, _ = setup(failures=2)
    execute = target.execute
    attempts = [0]

    def transient(*args, **kwargs):
        attempts[0] += 1
        if attempts[0] == 1:
            raise AdapterError("temporary infrastructure", retryable=True)
        return execute(*args, **kwargs)

    target.execute = transient
    report = run(evaluator)
    assert report["errors"] == 1
    assert report["items"][0]["retries"] == 2
    assert report["items"][0]["failed_stage"] == "grade"


def test_no_retry_and_private_diagnostics():
    evaluator, _, _, _ = setup(failures=1)
    report = run(evaluator, recovery=Recovery(max_retries=0))
    assert report["errors"] == 1 and report["items"][0]["retries"] == 0
    feedback = operator_feedback(report)
    assert feedback["items"][0]["reason"] == "Grading failed; private grading diagnostics withheld"
    assert "service unavailable" not in str(feedback)
    assert all(c["stage"] == "execute" for c in feedback["items"][0]["calls"])


def test_repetition_and_seed_reach_target():
    evaluator, target, _, _ = setup()
    seen = []
    execute = target.execute

    def capture(snapshot_id, task, **kwargs):
        seen.append((task.repetition, task.seed))
        return execute(snapshot_id, task, **kwargs)

    target.execute = capture
    run(evaluator, task_ids=("0",), repetitions=3, seed=13)
    assert seen == [(0, 13), (1, 13), (2, 13)]


def test_recorder_retry_never_reexecutes_completed_work(tmp_path, monkeypatch):
    from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
    from corsi.substrate.storage.archive import Archive

    archive = Archive(tmp_path, "run", snapshots={})
    recorder = EvaluationRecorder(archive)
    write = archive.write_json_artifact
    calls = [0]

    def fail_once(path, fact):
        calls[0] += 1
        if calls[0] == 3:
            raise OSError("disk temporarily unavailable")
        return write(path, fact)

    monkeypatch.setattr(archive, "write_json_artifact", fail_once)
    evaluator, target, benchmark, _ = setup(save=recorder)
    with pytest.raises(OSError):
        run(evaluator)
    assert recorder.pending is not None
    recorder.retry_pending()
    assert recorder.pending is None
    assert target.calls == ["0"] and benchmark.calls == 0


def test_failure_usage_and_evidence_survive_recovery():
    evaluator, target, _, facts = setup()
    execute = target.execute
    first = [True]

    def failure_with_usage(*args, **kwargs):
        if first[0]:
            first[0] = False
            raise AdapterError(
                "connection lost",
                retryable=True,
                facts={"usage": {"tokens": 20}, "evidence": "durable-log"},
            )
        return execute(*args, **kwargs)

    target.execute = failure_with_usage
    report = run(evaluator)
    failure = report["items"][0]["calls"][0]
    assert failure["failure_facts"]["usage"]["tokens"] == 20
    assert any(f.get("call") == failure for f in facts)
    assert report["denominator"] == 10


def test_failure_scoring_mean_and_comparability():
    from corsi.contracts.evaluation import validate_comparable

    evaluator, _, benchmark, _ = setup("val", failures=3)
    original = benchmark.grade

    def grade(*args, **kwargs):
        original(*args, **kwargs)
        return {"score": 1}

    benchmark.grade = grade
    report = run(evaluator, split="val")
    assert report["metrics"] == {"score": 0.9}
    assert report["denominator"] == 10 and report["failure_scored"] == 1
    assert report["items"][0]["score_source"] == "failure"
    assert report["items"][0]["status"] == "error" and report["warning"]
    validate_comparable(report, report)
    other, _, other_benchmark, _ = setup("val")
    other_benchmark.failure_scores = {"score": -1}
    with pytest.raises(ValueError, match="Incomparable"):
        validate_comparable(report, run(other, split="val"))


def test_time_metric_requires_explicit_failure_rule():
    evaluator, _, benchmark, facts = setup()
    benchmark.metrics = {"latency": dict(unit="ms", direction="minimize", aggregation="mean")}
    with pytest.raises(ValueError, match="failure_scores"):
        run(evaluator)
    assert facts == []


def test_failure_rule_change_conflicts_with_saved_evaluation(tmp_path):
    from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
    from tests.support.operator_pipeline import make_kernel

    kernel, root = make_kernel(tmp_path)
    evaluator, _, benchmark, _ = setup(save=EvaluationRecorder(kernel.archive))
    evaluator.evaluate(
        run_id="run", evaluation_id="eval", snapshot_id=root.snapshot_id, split="train"
    )
    benchmark.failure_scores = {"score": -1}
    with pytest.raises(ValueError, match="identity conflicts"):
        evaluator.evaluate(
            run_id="run", evaluation_id="eval", snapshot_id=root.snapshot_id, split="train"
        )
