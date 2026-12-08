import json
from pathlib import Path
from types import SimpleNamespace

from corsi.contracts.benchmark import Task, metric, prepared_benchmark
from corsi.substrate.configuration import fields


class LatencyBenchmark:
    no_model = True
    retry_safe = True
    grading_timeout = 5

    @classmethod
    def resolve_config(cls, config, *, base_dir):
        return fields(config, dict(invalid=None))

    @classmethod
    def prepare(cls, config, context):
        task = Task("probe", "probe-v1", "val", {"operation": "measure"})
        secret = context.write_json("private/reference.json", {"offset": 1})
        return prepared_benchmark(
            tasks=[task, task] if config["invalid"] == "duplicate" else [task],
            public_artifacts=[],
            private_artifacts=[secret],
            grader_id="external-latency-v1",
            runtime_id="external-probe-v1",
            metrics={
                "latency": metric(
                    "Probe latency",
                    "Adjusted probe duration",
                    unit="s",
                    direction="minimize",
                    failure_score=60,
                    format="number",
                )
            },
            execution={},
            grading={"reference": secret},
        )

    @classmethod
    def create(cls, prepared, context):
        reference = context.read_artifact(prepared["conditions"]["grading"]["reference"])
        benchmark = cls(json.loads(reference)["offset"], context.config["invalid"], context.directory)
        if context.config["invalid"] == "another_class":
            return SimpleNamespace(grade=benchmark.grade)
        return benchmark

    def __init__(self, offset, invalid, directory):
        self.offset, self.invalid = offset, invalid
        self.directory = directory

    def grade(self, task, result, *, timeout):
        with (self.directory / "external-grade.log").open("a", encoding="utf-8") as log:
            print(task.task_id, file=log)
        if self.invalid == "missing":
            return dict(scores={}, artifacts=[])
        value = float("nan") if self.invalid == "nan" else result["payload"] - self.offset
        assert result["task_id"] == task.task_id and result["content_id"] == task.content_id
        assert result["snapshot_id"] and "token_usage" not in result
        return dict(scores={"latency": value}, artifacts=[])


class ProbeTarget:
    retry_safe = True
    execution_timeout = 5

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {"duration": 6})

    @classmethod
    def from_runtime(cls, config, runtime):
        assert "private_artifacts" not in runtime and "grading" not in runtime["conditions"]
        assert runtime["public_artifacts"] == []
        return cls(config["duration"], Path(runtime["directory"]))

    def __init__(self, duration, directory):
        self.duration = duration
        self.directory = directory

    def execute(self, snapshot_id, task, *, timeout):
        assert task.public_input == {"operation": "measure"}
        with (self.directory / "external-execute.log").open("a", encoding="utf-8") as log:
            print(task.task_id, file=log)
        return dict(status="completed", output=self.duration, elapsed=0.01)
