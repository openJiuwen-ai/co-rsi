# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Single-task-per-split offline Benchmark with private expected output."""

from corsi.substrate.configuration import fields


class MinimalBenchmark:
    grading_timeout = 5
    retry_safe = True
    grader_id = "minimal-exact-v1"
    runtime_id = "minimal-text-v1"
    metrics = {
        "score": dict(
            unit="fraction", direction="maximize", aggregation="mean", zero_is_failure=True
        )
    }
    failure_scores = None

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def prepare(cls, config, context):
        answer = context.write_json("private/answer.json", {"expected": "42"})
        return dict(
            schema_version=1,
            tasks=[
                dict(
                    task_id=split,
                    content_id="minimal-" + split,
                    split=split,
                    public_input={"prompt": "Return the answer text."},
                )
                for split in ("train", "val", "test")
            ],
            public_artifacts=[],
            private_artifacts=[answer],
            conditions=dict(
                grader_id=cls.grader_id,
                runtime_id=cls.runtime_id,
                metrics=cls.metrics,
                failure_scores=None,
                execution={},
                grading={"answer": answer},
            ),
        )

    @classmethod
    def from_runtime(cls, config, runtime):
        import json
        from pathlib import Path

        value = cls()
        reference = runtime["conditions"]["grading"]["answer"]
        value.expected = json.loads((Path(runtime["directory"]) / reference["path"]).read_text())[
            "expected"
        ]
        return value

    def grade(self, task, output, *, timeout):
        return {"score": float(output["output"] == self.expected)}

    def aggregate(self, scores):
        if not scores:
            raise ValueError("Cannot aggregate an empty evaluation")
        return {"score": sum(row["score"] for row in scores) / len(scores)}
