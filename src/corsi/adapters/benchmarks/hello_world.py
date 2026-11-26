# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One embedded Test task for checking a fixed Harness installation."""

from dataclasses import asdict

from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark, _identity
from corsi.substrate.configuration import fields
from corsi.substrate.evaluation.evaluator import Task


class HelloWorld(ReferenceAnswerBenchmark):
    grader_id = "hello-world:exact-v1"

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def input_resources(cls, config):
        return []

    @classmethod
    def prepare(cls, config, context):
        public = {"prompt": "请仅输出 Hello World"}
        task = Task("hello-world", _identity(public), "test", public)
        tasks = [asdict(task)]
        answers = context.write_json(
            "private/hello-world-answer.json",
            {task.task_id: dict(
                content_id=task.content_id, split=task.split, expected="Hello World", grading="exact"
            )},
        )
        return dict(
            schema_version=1,
            tasks=tasks,
            public_artifacts=[],
            private_artifacts=[answers],
            conditions=dict(
                grader_id=cls.grader_id,
                runtime_id=_identity(dict(tasks=tasks, answers_sha256=answers["sha256"])),
                metrics=cls.metrics,
                failure_scores=cls.failure_scores,
                execution={},
                grading=dict(answers=answers),
            ),
        )
