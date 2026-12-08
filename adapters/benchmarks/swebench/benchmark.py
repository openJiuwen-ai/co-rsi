# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recipe Benchmark for a fixed private SWE-bench instance manifest."""

import re
from pathlib import Path

from corsi.adapters.benchmarks.pinned_data import digest, encode
from corsi.contracts.benchmark import (
    AdapterError,
    Task,
    metric,
    prepared_benchmark,
    validate_execution_input,
)
from corsi.substrate.configuration import fields, text
from corsi.substrate.json_io import load_json_strict
from corsi.substrate.storage._archive_storage import read_regular

from .official import EVALUATOR_VERSION, evaluate_patch
from .scoring import DependencySetupError, ScoringError

EXECUTION = {"workspace": {"kind": "git"}, "result": {"kind": "git_patch"}}
TASK_PROTOCOL = "git_workspace_v1"


class SWEBench:
    """Prepare named tasks and grade structured Target patch outputs."""

    metering = "none"
    no_model = True
    retry_safe = False
    grading_timeout = 1800
    grader_id = f"swebench:{EVALUATOR_VERSION}"
    metrics = {
        "resolved": dict(
            metric("Resolved", "Fraction of SWE-bench instances resolved under official grading", failure_score=0),
            zero_is_failure=True,
        ),
        "tokens": metric(
            "Tokens",
            "Complete Target input and output tokens",
            failure_score=0,
            unit="token",
            direction="minimize",
            format="integer",
        ),
    }

    @classmethod
    def resolve_config(cls, config, *, base_dir):
        options = fields(config, {"task_protocol": TASK_PROTOCOL}, required=("manifest",))
        if options["task_protocol"] != TASK_PROTOCOL:
            raise ValueError("Unsupported SWE-bench task protocol")
        path = Path(text(options["manifest"], "manifest"))
        return {"manifest": str((Path(base_dir) / path).resolve()), "task_protocol": TASK_PROTOCOL}

    @classmethod
    def input_resources(cls, config):
        return [dict(field="manifest", path=config["manifest"], kind="file")]

    @classmethod
    def prepare(cls, config, context):
        manifest = Path(config["manifest"])
        rows = load_json_strict(read_regular(manifest.parent, manifest.name))
        if not isinstance(rows, list) or not rows:
            raise ValueError("Expected a nonempty SWE-bench instance manifest")
        # Preparation on resume uses the archived binding, even when interrupted before its first call.
        explicit = "task_protocol" in config
        if explicit and config["task_protocol"] != TASK_PROTOCOL:
            raise ValueError("Unsupported SWE-bench task protocol")
        required = {"split", "instance"}
        allowed = required | {"workspace_artifact"}
        if explicit:
            required = allowed
        tasks, identities, private = [], [], {}
        for item in rows:
            if not isinstance(item, dict) or not required <= item.keys() <= allowed:
                entry_fields = "split, instance and workspace artifact" if explicit else "split and instance"
                raise ValueError(f"Expected {entry_fields} in every SWE-bench manifest entry")
            row, split = item["instance"], item["split"]
            if not isinstance(row, dict) or split not in ("train", "val", "test"):
                raise ValueError("Invalid SWE-bench instance or split")
            instance_id = text(row.get("instance_id"), "instance_id")
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", instance_id):
                raise ValueError("Invalid SWE-bench instance ID")
            if instance_id in private:
                raise ValueError("SWE-bench instances must be unique across splits")
            commit = text(row.get("base_commit"), "base_commit")
            if not re.fullmatch(r"[0-9a-f]{40}", commit):
                raise ValueError("SWE-bench base_commit must be a full Git commit ID")
            prompt = text(row.get("problem_statement"), "problem_statement")
            repository = text(row.get("repo"), "repo")
            # The previous identity includes the same repository and workspace binding.
            # Keeping it stable lets new runs pair results with frozen DSH references.
            identity = dict(prompt=prompt, repo=repository, base_commit=commit)
            binding = None
            if "workspace_artifact" in item:
                workspace = dict(base_commit=commit, artifact=item["workspace_artifact"])
                binding = {"workspace": workspace}
                validate_execution_input(EXECUTION, binding)
                identity["swebench_workspace"] = workspace
            task = Task(
                instance_id,
                digest(encode(identity)),
                split,
                {"prompt": prompt} if explicit else identity,
                execution_input=binding if explicit else None,
            )
            record = task.to_record()
            tasks.append(record)
            frozen = dict(record, public_input=identity)
            frozen.pop("execution_input", None)
            identities.append(frozen)
            private[instance_id] = dict(instance=row, content_id=task.content_id, split=split)
        reference = context.write_json("private/swebench-instances.json", private)
        return prepared_benchmark(
            tasks=tasks,
            private_artifacts=[reference],
            public_artifacts=[],
            grader_id=cls.grader_id,
            runtime_id=digest(encode([cls.grader_id, reference["sha256"], identities])),
            metrics=cls.metrics,
            primary_metric="resolved",
            execution=EXECUTION if explicit else {},
            grading=dict(instances=reference),
        )

    @classmethod
    def create(cls, prepared, context):
        conditions = prepared["conditions"]
        reference = conditions["grading"]["instances"]
        if (
            conditions["grader_id"] != cls.grader_id
            or conditions["metrics"] != cls.metrics
            or reference not in prepared["private_artifacts"]
        ):
            raise ValueError("SWE-bench grading conditions changed")
        return cls(context, reference)

    def __init__(self, context, reference):
        self.context = context
        self.reference = reference

    def grade(self, task, output, *, timeout):
        try:
            private = load_json_strict(self.context.read_artifact(self.reference))
        except (OSError, ValueError) as exc:
            raise AdapterError("Private SWE-bench grading artifact changed", fatal=True) from exc
        reference = private.get(task.task_id)
        if reference is None or reference["content_id"] != task.content_id or reference["split"] != task.split:
            raise AdapterError("SWE-bench grading task identity mismatch", fatal=True)
        evidence = output.get("payload")
        invalid_patch = "Missing or mismatched SWE-bench patch output"
        if output.get("status") != "completed" or not isinstance(evidence, dict):
            raise AdapterError(invalid_patch, fatal=True)
        identity = (evidence.get("task_id"), evidence.get("content_id"), evidence.get("repetition"))
        expected_identity = (task.task_id, task.content_id, task.repetition)
        if identity != expected_identity:
            raise AdapterError(invalid_patch, fatal=True)
        if task.execution_input is None:
            patch = evidence.get("model_patch")
            if not isinstance(patch, str):
                raise AdapterError(invalid_patch, fatal=True)
        else:
            if tuple(output.get(key) for key in ("task_id", "content_id", "repetition")) != expected_identity:
                raise AdapterError(invalid_patch, fatal=True)
            try:
                patch = self.context.read_execution_artifact(output, "git_patch").decode("utf-8")
            except (OSError, ValueError, KeyError) as exc:
                raise AdapterError(invalid_patch, fatal=True) from exc

        invalid_billing = "SWE-bench Target billing incomplete"
        usage = evidence.get("usage")
        if evidence.get("external_usage_complete") is not True or not isinstance(usage, dict):
            raise AdapterError(invalid_billing, fatal=True)
        total, prompt, completion = (usage.get(key) for key in ("total_tokens", "prompt_tokens", "completion_tokens"))
        if any(type(value) is not int or value < 0 for value in (total, prompt, completion)):
            raise AdapterError(invalid_billing, fatal=True)
        if total != prompt + completion:
            raise AdapterError(invalid_billing, fatal=True)
        try:
            result = evaluate_patch(reference["instance"], patch, timeout=timeout)
        except DependencySetupError as exc:
            # No test container ran. The evaluator can retry only grading using
            # the same completed Target output after the dependency network settles.
            raise AdapterError(str(exc), retryable=True, wait=30) from exc
        except ScoringError as exc:
            raise AdapterError(str(exc), fatal=True) from exc
        artifact = self.context.write_artifact(f"swebench-grades/{result['run_id']}.json", encode(result))
        return dict(
            scores={"resolved": result["resolved"], "tokens": usage["total_tokens"]},
            artifacts=[artifact],
        )
