# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""S_05 persisted plans, item continuation and recovery ordinals."""

import pytest

from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from corsi.substrate.evaluation.evaluator import (
    AdapterError,
    Evaluator,
    Recovery,
    Task,
    operator_feedback,
)
from corsi.substrate.storage.archive import EventValidationError
from tests.support.evaluation import Benchmark, Target
from tests.support.kernel_runtime import make_kernel


class Crash(BaseException):
    pass


class InterruptRecorder(EvaluationRecorder):
    def __init__(self, archive, interrupt):
        super().__init__(archive)
        self.interrupt = interrupt

    def __call__(self, fact):
        super().__call__(fact)
        if self.interrupt(fact):
            raise Crash()


def make_evaluator(archive, target, benchmark, recorder=None, **kwargs):
    return Evaluator(
        (Task("a", "v1", "train", {}), Task("b", "v1", "train", {})),
        target,
        benchmark,
        recorder or EvaluationRecorder(archive),
        **kwargs,
    )


def evaluate(evaluator, root, **kwargs):
    return evaluator.evaluate(
        run_id="run", evaluation_id="eval", snapshot_id=root.snapshot_id, split="train", **kwargs
    )


@pytest.mark.parametrize("boundary", ["call", "item", "report"])
def test_resume_uses_saved_output_and_completed_items(tmp_path, boundary):
    kernel, root = make_kernel(tmp_path)
    target, benchmark = Target(), Benchmark()
    recorder = InterruptRecorder(kernel.archive, lambda f: f["kind"] == boundary)
    with pytest.raises(Crash):
        evaluate(make_evaluator(kernel.archive, target, benchmark, recorder), root)
    kernel.archive.reload()
    report = evaluate(make_evaluator(kernel.archive, target, benchmark), root)
    assert report["complete"] and report["valid"] == 2
    assert target.calls == ["a", "b"] and benchmark.calls == 2
    before = kernel.archive.history()
    assert evaluate(make_evaluator(kernel.archive, target, benchmark), root) == report
    assert kernel.archive.history() == before
    with pytest.raises(ValueError, match="identity conflicts"):
        evaluate(make_evaluator(kernel.archive, target, benchmark), root, repetitions=2)


class NoLaunch:
    def __init__(self):
        self.calls = []

    def recover(self, execution_id):
        raise AdapterError("Not launched", retryable=True)

    def run(self, stage, task, output, snapshot_id, timeout, execution_id, *, deadline=None):
        self.calls.append(execution_id)
        raise AssertionError("All recovery slots should have been consumed before restart")


def test_repeated_interruptions_consume_persisted_retry_allowance(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runner, target, benchmark = NoLaunch(), Target(), Benchmark()
    options = dict(recovery=Recovery(max_retries=2, initial_delay=0, max_delay=0))
    for _ in range(3):
        recorder = InterruptRecorder(kernel.archive, lambda f: f["kind"] == "call_started")
        with pytest.raises(Crash):
            evaluate(
                make_evaluator(kernel.archive, target, benchmark, recorder, call_runner=runner),
                root,
                **options,
            )
        kernel.archive.reload()
    recorder = InterruptRecorder(kernel.archive, lambda f: f["kind"] == "item")
    with pytest.raises(Crash):
        evaluate(
            make_evaluator(kernel.archive, target, benchmark, recorder, call_runner=runner),
            root,
            **options,
        )
    facts = EvaluationRecorder(kernel.archive).load("eval")
    item = facts[-1]["item"]
    assert item["status"] == "error" and item["retries"] == 2
    assert [f["ordinal"] for f in facts if f["kind"] == "call_started"] == [0, 1, 2]
    assert runner.calls == [] and target.calls == []


def test_fixed_evaluation_deadline_counts_downtime(tmp_path):
    kernel, root = make_kernel(tmp_path)
    target, benchmark, now = Target(), Benchmark(), [100.0]
    recorder = InterruptRecorder(kernel.archive, lambda f: f["kind"] == "call")
    with pytest.raises(Crash):
        evaluate(
            make_evaluator(kernel.archive, target, benchmark, recorder, wall_clock=lambda: now[0]),
            root,
            total_timeout=5,
        )
    now[0] = 106
    report = evaluate(
        make_evaluator(kernel.archive, target, benchmark, wall_clock=lambda: now[0]),
        root,
        total_timeout=5,
    )
    assert report["deadline_epoch"] == 105 and report["elapsed"] == 6
    assert target.calls == ["a"] and benchmark.calls == 0
    assert report["complete"] and report["not_started"] == 1
    assert report["failure_scored"] == 2 and report["coverage"] == 0


def test_terminal_evaluation_remains_failed_after_restart(tmp_path):
    kernel, root = make_kernel(tmp_path)
    target, benchmark = Target(), Benchmark(failures=100)
    options = dict(recovery=Recovery(max_retries=0))
    failed = evaluate(make_evaluator(kernel.archive, target, benchmark), root, **options)
    benchmark.failures = 0
    assert evaluate(make_evaluator(kernel.archive, target, benchmark), root, **options) == failed
    assert benchmark.calls == 2 and target.calls == ["a", "b"]


class EvidenceBenchmark(Benchmark):
    def __init__(self, artifact):
        super().__init__()
        self.artifact = artifact

    def grade(self, task, output, *, timeout):
        return dict(scores=super().grade(task, output, timeout=timeout), artifacts=[self.artifact])


@pytest.mark.parametrize("boundary", ["grade", "report"])
def test_grading_evidence_survives_resume_and_stays_out_of_feedback(tmp_path, boundary):
    kernel, root = make_kernel(tmp_path)
    artifact = kernel.archive.write_json_artifact("reference.json", dict(answer="private"))
    target, benchmark = Target(), EvidenceBenchmark(artifact)
    recorder = InterruptRecorder(
        kernel.archive,
        lambda f: (
            f["kind"] == "report"
            if boundary == "report"
            else (f["kind"] == "call" and f["call"]["stage"] == "grade")
        ),
    )
    with pytest.raises(Crash):
        evaluate(make_evaluator(kernel.archive, target, benchmark, recorder), root)
    kernel.archive.reload()
    report = evaluate(make_evaluator(kernel.archive, target, benchmark), root)
    assert benchmark.calls == 2 and target.calls == ["a", "b"]
    assert report["complete"] and report["metrics"] == {"score": 0}
    refs = kernel.archive.evaluation("eval")["event"]["artifacts"]
    assert refs.count(artifact) == 1
    for item in report["items"]:
        assert item["calls"][-1]["result"]["artifacts"] == [artifact]
    for split in ("train", "val", "test"):
        assert "reference.json" not in str(operator_feedback(dict(report, split=split)))
    before = kernel.archive.history()
    assert evaluate(make_evaluator(kernel.archive, target, benchmark), root) == report
    assert kernel.archive.history() == before


@pytest.mark.parametrize("damage", ["changed", "missing", "bad_ref"])
def test_grading_artifact_integrity_blocks_formal_report(tmp_path, damage):
    kernel, root = make_kernel(tmp_path)
    artifact = kernel.archive.write_json_artifact("reference.json", dict(answer="private"))
    path = kernel.archive.directory / artifact["path"]
    original = path.read_bytes()
    target, benchmark = Target(), EvidenceBenchmark(artifact)
    if damage == "changed":
        path.write_bytes(b"changed")
    elif damage == "missing":
        path.unlink()
    else:
        artifact["sha256"] = "invalid"
    recorder = EvaluationRecorder(kernel.archive)
    with pytest.raises(EventValidationError, match="Artifact|artifact"):
        evaluate(make_evaluator(kernel.archive, target, benchmark, recorder), root)
    assert kernel.archive.evaluation("eval") is None
    assert target.calls == ["a", "b"] and benchmark.calls == 2
    if damage != "bad_ref":
        path.write_bytes(original)
        recorder.retry_pending()
        assert kernel.archive.evaluation("eval") is not None
        assert target.calls == ["a", "b"] and benchmark.calls == 2
