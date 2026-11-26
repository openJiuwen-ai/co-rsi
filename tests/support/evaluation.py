# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""In-memory target, benchmark and evaluation factories shared by tests."""

from corsi.substrate.evaluation.evaluator import AdapterError, Evaluator, Task


class Target:
    metering = "external"
    execution_timeout = 2

    def __init__(self):
        self.calls = []

    def execute(self, snapshot_id, task, *, timeout):
        self.calls.append(task.task_id)
        return {"output": task.public_input, "elapsed": 0.1, "status": "completed"}


class FailingTarget(Target):
    """Importable error source for the real managed-call transport contract."""

    def __init__(self, *, retryable=False, fatal=False):
        self.retryable, self.fatal = retryable, fatal

    def execute(self, snapshot_id, task, *, timeout):
        raise AdapterError(
            "controlled failure",
            retryable=self.retryable,
            fatal=self.fatal,
            facts={"cause": "test", "attempted": True},
        )


class Benchmark:
    grading_timeout = 2
    grader_id = "grader-v1"
    runtime_id = "runtime-v1"
    metrics = {
        "score": {
            "unit": "fraction",
            "direction": "maximize",
            "aggregation": "mean",
            "zero_is_failure": True,
        }
    }
    failure_scores = None

    def __init__(self, failures=0):
        self.failures = failures
        self.calls = 0

    def grade(self, task, output, *, timeout):
        self.calls += 1
        if self.calls <= self.failures:
            raise AdapterError("service unavailable", retryable=True)
        return {"score": 0}

    def aggregate(self, scores):
        return {"score": sum(s["score"] for s in scores) / len(scores)}


class SlowBenchmark(Benchmark):
    def grade(self, task, output, *, timeout):
        import time

        time.sleep(60)
        return super().grade(task, output, timeout=timeout)


def setup(split="train", failures=0, save=None):
    facts = []
    target, benchmark = Target(), Benchmark(failures)
    evaluator = Evaluator(
        tuple(Task(str(i), str(i), split, {"n": i}) for i in range(10)),
        target,
        benchmark,
        save or facts.append,
        sleep=lambda _: None,
    )
    return evaluator, target, benchmark, facts


def run(evaluator, **kwargs):
    return evaluator.evaluate(
        run_id="run",
        evaluation_id="eval",
        snapshot_id="snapshot",
        split=kwargs.pop("split", "train"),
        **kwargs,
    )
