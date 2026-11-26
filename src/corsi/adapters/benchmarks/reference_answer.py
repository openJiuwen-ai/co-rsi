# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare tasks and grade outputs against private, integrity-checked answers.

This is a preparation/grading component, not an alternative evolution loop.
"""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from corsi.substrate.configuration import fields, text
from corsi.substrate.evaluation.evaluator import AdapterError, Task
from corsi.substrate.json_io import load_json_strict
from corsi.substrate.storage._archive_storage import artifact_digest, read_regular


def _identity(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    ).hexdigest()


class ReferenceAnswerBenchmark:
    metering = "none"
    grading_timeout = 10
    retry_safe = True
    grader_id = "harness-synthetic:exact-json-v1"
    grading_modes = ("exact", "json")
    metrics = {
        "correct": dict(
            unit="fraction", direction="maximize", aggregation="mean", zero_is_failure=True
        ),
        "tokens": dict(unit="token", direction="minimize", aggregation="mean"),
    }
    failure_scores = {"correct": 0, "tokens": 0}

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.compatibility import SPLITS, aliases

        config = aliases(config, SPLITS)
        result = fields(config, {"test": None}, required=("train", "val"))
        for split in ("train", "val", "test"):
            value = result[split]
            if value is None and split == "test":
                continue
            text(value, split)
            path = Path(value)
            if not path.is_absolute():
                path = Path(base_dir) / path
            result[split] = str(path.resolve())
        return result

    @classmethod
    def input_resources(cls, config):
        return [
            dict(field=split, path=config[split], kind="file")
            for split in ("train", "val", "test")
            if config[split] is not None
        ]

    @classmethod
    def prepare(cls, config, context):
        tasks, references, ids, groups, contents = [], {}, set(), set(), set()
        for split in ("train", "val", "test"):
            if config[split] is None:
                continue
            rows = [
                load_json_strict(line)
                for line in Path(config[split]).read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            if not rows:
                raise ValueError("Benchmark splits must not be empty")
            for row in rows:
                if not isinstance(row, dict) or set(row) - {
                    "task_id",
                    "group",
                    "prompt",
                    "expected",
                    "grading",
                }:
                    raise ValueError("Invalid Harness task fields")
                for key in ("task_id", "group", "prompt"):
                    text(row.get(key), key)
                if (
                    not isinstance(row.get("expected"), str)
                    or row.get("grading", "exact") not in cls.grading_modes
                ):
                    raise ValueError("Invalid expected answer or grading mode")
                if row.get("grading") == "json":
                    load_json_strict(row["expected"])
                public = dict(prompt=row["prompt"])
                content_id = _identity(public)
                if row["task_id"] in ids or row["group"] in groups or content_id in contents:
                    raise ValueError("Duplicate task ID, family or content across benchmark splits")
                ids.add(row["task_id"])
                groups.add(row["group"])
                contents.add(content_id)
                task = Task(row["task_id"], content_id, split, public)
                tasks.append(asdict(task))
                references[task.task_id] = dict(
                    content_id=content_id,
                    split=split,
                    expected=row["expected"],
                    grading=row.get("grading", "exact"),
                )
        private = context.write_json("private/harness-answers.json", references)
        runtime_id = _identity(dict(tasks=tasks, answers_sha256=private["sha256"]))
        return dict(
            schema_version=1,
            tasks=tasks,
            public_artifacts=[],
            private_artifacts=[private],
            conditions=dict(
                grader_id=cls.grader_id,
                runtime_id=runtime_id,
                metrics=cls.metrics,
                failure_scores=cls.failure_scores,
                execution={},
                grading=dict(answers=private),
            ),
        )

    @classmethod
    def from_runtime(cls, config, runtime):
        conditions = runtime["conditions"]
        if conditions["grader_id"] != cls.grader_id or conditions["metrics"] != cls.metrics:
            raise ValueError("Harness grading conditions changed")
        reference = conditions["grading"]["answers"]
        if reference not in runtime["private_artifacts"]:
            raise ValueError("Answers must be a declared private artifact")
        return cls(runtime["directory"], conditions["runtime_id"], reference)

    def __init__(self, directory, runtime_id, answers):
        self.directory, self.runtime_id, self.answers = Path(directory), runtime_id, dict(answers)

    def grade(self, task, output, *, timeout):
        if artifact_digest(self.directory, self.answers["path"]) != self.answers["sha256"]:
            raise AdapterError("Private grading artifact changed", fatal=True)
        references = load_json_strict(read_regular(self.directory, self.answers["path"]))
        reference = references[task.task_id]
        from corsi.compatibility import SPLITS

        reference_split = SPLITS.get(reference["split"], reference["split"])
        if reference["content_id"] != task.content_id or reference_split != task.split:
            raise AdapterError("Grading task identity mismatch", fatal=True)
        evidence = output.get("output")
        if not isinstance(evidence, dict) or any(
            evidence.get(key) != value
            for key, value in (
                ("task_id", task.task_id),
                ("content_id", task.content_id),
                ("repetition", task.repetition),
            )
        ):
            raise AdapterError("Agent output task identity mismatch", fatal=True)
        if (
            output.get("status") != "completed"
            or (
                evidence.get("external_usage_complete") is not True
                and evidence.get("recovered_gateway_timeout") is not True
            )
        ):
            raise AdapterError("Agent execution or external billing incomplete", fatal=True)
        answer = evidence.get("answer")
        if not isinstance(answer, str):
            raise AdapterError("Agent answer must be text", fatal=True)
        scores = self.score_answer(answer, reference["expected"], reference["grading"])
        usage = evidence.get("usage", {})
        tokens = usage.get("total_tokens")
        if (
            type(tokens) is not int
            or tokens < 0
            or tokens != usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)
        ):
            raise AdapterError("Agent output lacks valid token counts", fatal=True)
        return dict(scores=dict(scores, tokens=tokens), artifacts=[])

    @classmethod
    def score_answer(cls, answer, expected, grading):
        return dict(correct=int(cls.matches(answer, expected, grading)))

    @staticmethod
    def matches(answer, expected, grading):
        if grading == "json":
            try:
                return json.dumps(load_json_strict(answer), sort_keys=True) == json.dumps(
                    load_json_strict(expected), sort_keys=True
                )
            except (ValueError, TypeError):
                return False
        return answer.strip() == expected

    def aggregate(self, scores):
        return {
            key: sum(item[key] for item in scores) / len(scores) if scores else 0
            for key in self.metrics
        }
