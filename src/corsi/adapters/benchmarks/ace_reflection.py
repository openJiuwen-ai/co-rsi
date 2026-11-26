# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate ACE Train input derivation before delegating to the unchanged grader."""

import hashlib
import json
from copy import deepcopy
from dataclasses import replace
from importlib import import_module
from pathlib import Path

from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark, _identity
from corsi.compatibility import SPLITS, reference
from corsi.substrate.configuration import fields
from corsi.substrate.evaluation.evaluator import AdapterError
from corsi.substrate.json_io import load_json_strict
from corsi.substrate.storage._archive_storage import artifact_digest, read_regular

PREFIX = "REFLECTION FROM THE PREVIOUS ATTEMPT:\n"


def implementation(binding):
    value = fields(reference(binding), {}, ("module", "name", "config"))
    cls = getattr(import_module(value["module"]), value["name"])
    if not isinstance(cls, type) or not issubclass(cls, ReferenceAnswerBenchmark):
        raise ValueError("ACE reflection grading requires a supported answer benchmark")
    return cls


class ACEReflectionBenchmark:
    retry_safe = True
    grading_timeout = 10

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = fields(config, {}, ("benchmark",))
        binding = reference(value["benchmark"])
        inner = implementation(binding)
        binding["config"] = inner.normalize_config(binding["config"], base_dir=base_dir)
        return dict(benchmark=binding)

    @classmethod
    def prepare(cls, config, context):
        binding = config["benchmark"]
        prepared = implementation(binding).prepare(binding["config"], context)
        origins = context.write_json(
            "private/ace-original-tasks.json", {t["task_id"]: t for t in prepared["tasks"]}
        )
        prepared["private_artifacts"].append(origins)
        prepared["conditions"]["grading"]["ace_original_tasks"] = origins
        prepared["conditions"]["runtime_id"] = _identity(
            dict(
                original=prepared["conditions"]["runtime_id"], ace_origins_sha256=origins["sha256"]
            )
        )
        return prepared

    @classmethod
    def from_runtime(cls, config, runtime):
        origins = runtime["conditions"]["grading"]["ace_original_tasks"]
        if origins not in runtime["private_artifacts"]:
            raise ValueError("ACE original tasks must be a private grading artifact")
        binding = config["benchmark"]
        inner = implementation(binding).from_runtime(binding["config"], runtime)
        return cls(inner, runtime["directory"], origins)

    def __init__(self, inner, directory, origins):
        self.inner, self.directory, self.origins = inner, Path(directory), dict(origins)
        self.runtime_id, self.metrics = inner.runtime_id, inner.metrics
        self.grader_id, self.failure_scores = inner.grader_id, inner.failure_scores

    def grade(self, task, output, *, timeout):
        if artifact_digest(self.directory, self.origins["path"]) != self.origins["sha256"]:
            raise AdapterError("ACE original task artifact changed", fatal=True)
        origins = load_json_strict(read_regular(self.directory, self.origins["path"]))
        original = origins.get(task.task_id)
        if original is None or SPLITS.get(original["split"], original["split"]) != task.split:
            raise AdapterError("ACE original task identity mismatch", fatal=True)
        public = original["public_input"]
        if task.public_input == public:
            if task.content_id != original["content_id"]:
                raise AdapterError("ACE original task identity changed", fatal=True)
            return self.inner.grade(task, output, timeout=timeout)
        key = "prompt" if isinstance(public.get("prompt"), str) else "question"
        text = task.public_input.get(key)
        suffix = "\n" + public.get(key, "")
        other = {k: v for k, v in task.public_input.items() if k != key}
        expected_other = {k: v for k, v in public.items() if k != key}
        if (
            task.split != "train"
            or not isinstance(text, str)
            or not isinstance(public.get(key), str)
            or not text.startswith(PREFIX)
            or not text.endswith(suffix)
            or other != expected_other
            or len(text) < len(PREFIX) + len(suffix)
        ):
            raise AdapterError("Invalid ACE Train reflection derivation", fatal=True)
        # Current ACE retains the frozen dataset content identity for its Train
        # override. Also recognize the pinned predecessor's derived-input hash.
        identity = hashlib.sha256(
            json.dumps(task.public_input, sort_keys=True).encode()
        ).hexdigest()
        if task.content_id not in (original["content_id"], identity):
            raise AdapterError("ACE reflected task hash mismatch", fatal=True)
        evidence = output.get("output")
        if not isinstance(evidence, dict) or any(
            evidence.get(k) != v
            for k, v in (
                ("task_id", task.task_id),
                ("content_id", task.content_id),
                ("repetition", task.repetition),
            )
        ):
            raise AdapterError("ACE reflected output identity mismatch", fatal=True)
        # Only the local grading view is canonicalized. Archive/execution retain
        # the actual derived input and identity; private answers are unchanged.
        canonical = replace(task, content_id=original["content_id"], public_input=deepcopy(public))
        result = deepcopy(output)
        result["output"]["content_id"] = canonical.content_id
        return self.inner.grade(canonical, result, timeout=timeout)

    def aggregate(self, scores):
        return self.inner.aggregate(scores)
