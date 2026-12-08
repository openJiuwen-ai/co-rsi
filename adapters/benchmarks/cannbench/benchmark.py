# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""CANNBench Ascend operator tasks: deterministic splits and official-report grading.

The dataset lives in the ``cann-bench`` repository (``tasks/levelN/<operator>``).
One Task is one operator: the agent under test writes a complete Ascend C
project for it and the frozen grader replays the official evaluation script.

Two grading modes exist:

``official``
    Run the configured ``run_evaluation.sh`` command against the submitted
    project and score the resulting ``cann_final_eval_*.json`` report. The
    official ``overall_score`` (0-100, HAP-based) is the primary metric.

``stub``
    Deterministic local scoring without NPU or CANN. It exists only to check
    the wiring (prepare/init/run/report); it is never evidence about kernels.
    The mode is part of ``grader_id`` and ``runtime_id``.
"""

import copy
import hashlib
import json
import math
import random
import re
import time
import uuid
from pathlib import Path

import yaml

from adapters.benchmarks.cannbench import client
from corsi.adapters.shared.project_bundle import digest
from corsi.compatibility import renamed_keywords
from corsi.contracts.benchmark import AdapterError, Task, metric, prepared_benchmark
from corsi.substrate.configuration import ConfigurationError, fields, integer, number, text
from corsi.substrate.storage._archive_storage import read_regular

SPEC_FILES = ("desc.md", "proto.yaml", "cases.yaml", "cases.csv", "golden.py")
LEVEL_PATTERN = re.compile(r"level(\d+)")


def locate_tasks(dataset_root):
    """Accept the repository root, the ``cann-bench`` directory, or ``tasks``."""
    root = Path(dataset_root)
    for candidate in (root / "cann-bench" / "tasks", root / "tasks", root):
        if candidate.is_dir() and any(
            path.is_dir() and LEVEL_PATTERN.fullmatch(path.name) for path in candidate.iterdir()
        ):
            return candidate
    raise ConfigurationError("dataset_root", f"No CANNBench level directories under {root}")


def scan_operators(dataset_root, levels=None):
    """Read every operator specification without copying dataset bytes."""
    tasks_root = locate_tasks(dataset_root)
    wanted = None if not levels else {int(level) for level in levels}
    records = []
    for level in sorted(
        (path for path in tasks_root.iterdir() if path.is_dir() and LEVEL_PATTERN.fullmatch(path.name)),
        key=lambda path: int(LEVEL_PATTERN.fullmatch(path.name).group(1)),
    ):
        number_ = int(LEVEL_PATTERN.fullmatch(level.name).group(1))
        if wanted is not None and number_ not in wanted:
            continue
        for operator in sorted(path for path in level.iterdir() if path.is_dir()):
            files = {name: (operator / name).read_bytes() for name in SPEC_FILES if (operator / name).is_file()}
            if not files:
                continue
            content_sha256 = hashlib.sha256()
            for name in sorted(files):
                content_sha256.update(name.encode("utf-8"))
                content_sha256.update(b"\0")
                content_sha256.update(files[name])
                content_sha256.update(b"\0")
            proto = _proto(files.get("proto.yaml"))
            records.append(
                dict(
                    task_id=f"{level.name}/{operator.name}",
                    official_name=proto.get("name") or operator.name,
                    category=proto.get("category") or "",
                    difficulty=proto.get("difficulty") or f"L{number_}",
                    level=number_,
                    spec_dir=f"{level.name}/{operator.name}",
                    content_sha256=content_sha256.hexdigest(),
                )
            )
    if not records:
        raise ConfigurationError("dataset_root", "CANNBench dataset contains no usable operator")
    return tuple(records)


def dataset_revision(records):
    """Stable identity of the selected operator specifications."""
    payload = [[record["task_id"], record["content_sha256"]] for record in records]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


@renamed_keywords(gate="val", sealed="test")
def partition(records, *, train, val, test, seed):
    """Seeded, disjoint split; the Validation set stays fixed for the whole run."""
    total = train + val + test
    if val < 1:
        raise ConfigurationError("val", "At least one Validation operator is required")
    pool = sorted(records, key=lambda record: record["task_id"])
    if total > len(pool):
        raise ConfigurationError("counts", f"Requested {total} operators but only {len(pool)} are available")
    random.Random(seed).shuffle(pool)
    picked = pool[:total]
    return picked[:train], picked[train:train + val], picked[train + val:]


class CannBench:
    metering = "none"
    no_model = True
    grading_timeout = 1800
    retry_safe = False
    metrics = {
        "correct": dict(
            metric(
                "Correctness",
                "Whether the candidate passes official correctness checks.",
                failure_score=0,
            ),
            zero_is_failure=True,
        ),
        "score": dict(
            metric(
                "CANNBench score",
                "Official candidate performance score.",
                failure_score=0,
                unit="points",
                format="number",
            ),
            zero_is_failure=True,
        ),
    }
    failure_scores = {"correct": 0.0, "score": 0.0}

    @classmethod
    def resolve_config(cls, config, *, base_dir):
        from corsi.compatibility import SPLITS, aliases

        config = aliases(config, SPLITS)
        if not isinstance(config, dict):
            raise ConfigurationError("config", "Expected a mapping")
        variant = config.get("variant")
        if variant not in ("operator-split", "fixed-operator"):
            raise ConfigurationError("variant", "Expected operator-split or fixed-operator")
        if variant == "fixed-operator":
            from adapters.benchmarks.cannbench.measurements.profiling import normalize

            operator = config.pop("operator", None)
            if operator is not None:
                if "operators" in config:
                    raise ConfigurationError("operator", "Specify only one operator")
                config["operators"] = [operator]
            config.setdefault("train", 1)
            config.setdefault("val", 1)
            config.setdefault("test", 0)
            profiling = normalize(config.pop("profiling", None))
            from adapters.benchmarks.cannbench.measurements import measurement_sources

            tool_digest = hashlib.sha256()
            for path in measurement_sources():
                tool_digest.update(hashlib.sha256(path.read_bytes()).digest())
            identity = tool_digest.hexdigest()
            if config.pop("tool_implementation", identity) != identity:
                raise ConfigurationError("tool_implementation", "CANNBench tool implementation changed")
        result = fields(
            config,
            dict(
                variant=variant,
                levels=[],
                operators=[],
                train=0,
                val=0,
                test=0,
                seed=0,
                mode="official",
                report_glob="**/cann_final_eval_*.json",
                fallback_glob="**/*_eval_*.json",
                eval=None,
            ),
            ("dataset_root",),
        )
        result["dataset_root"] = _path(result["dataset_root"], base_dir, "dataset_root")
        if not isinstance(result["levels"], list):
            raise ConfigurationError("levels", "Expected a list of level numbers")
        for level in result["levels"]:
            integer(level, "levels", 1)
        if not isinstance(result["operators"], list) or any(not isinstance(item, str) for item in result["operators"]):
            raise ConfigurationError("operators", "Expected a list of levelN/operator strings")
        for key in ("train", "val", "test", "seed"):
            integer(result[key], key, 0)
        if result["val"] < 1:
            raise ConfigurationError("val", "At least one Validation operator is required")
        if result["mode"] not in ("official", "stub"):
            raise ConfigurationError("mode", "Expected one of: official, stub")
        text(result["report_glob"], "report_glob")
        text(result["fallback_glob"], "fallback_glob")
        result["eval"] = _eval_config(result["eval"], result["mode"])
        evaluation = result["eval"]
        if evaluation and evaluation.get("device_selection"):
            if max(result[key] for key in ("train", "val", "test")) > 1:
                raise ConfigurationError("counts", "Dynamic batch dispatch requires one operator per evaluation")
        if variant == "fixed-operator":
            if len(result["operators"]) != 1:
                raise ConfigurationError("operators", "Fixed mode requires exactly one operator")
            if (result["train"], result["val"], result["test"]) != (1, 1, 0):
                raise ConfigurationError("counts", "Fixed operator requires train=1, val=1, test=0")
            if result["mode"] != "official":
                raise ConfigurationError("mode", "Fixed mode requires official verification")
            result["profiling"] = profiling
            result["tool_implementation"] = identity
        return result

    @classmethod
    def prepare(cls, config, context):
        records = _selected(config)
        revision = dataset_revision(records)
        fixed = config["variant"] == "fixed-operator"
        splits = (
            (records, records, ())
            if fixed
            else partition(
                records,
                train=config["train"],
                val=config["val"],
                test=config["test"],
                seed=config["seed"],
            )
        )
        public_fields = ("task_id", "official_name", "category", "difficulty", "spec_dir")
        tasks = tuple(
            Task(
                task_id=f"{record['task_id']}::{split}" if fixed else record["task_id"],
                content_id=record["content_sha256"],
                split=split,
                public_input={key: record[key] for key in public_fields},
            )
            for split, members in zip(("train", "val", "test"), splits, strict=True)
            for record in members
        )
        grading = cls.grading_identity(config)
        execution = dict(
            adapter="cannbench-source-product-v1" if fixed else "cannforge-agent-v1",
            variant=config["variant"],
            dataset_revision=revision,
            dataset_full_revision=dataset_revision(scan_operators(config["dataset_root"])),
        )
        if fixed:
            execution["fixed_operator"] = config["operators"][0]
        runtime_id = hashlib.sha256(
            json.dumps(
                dict(
                    execution=execution,
                    grading=grading,
                    metrics=cls.metrics,
                    tasks=[(task.split, task.task_id, task.content_id) for task in tasks],
                ),
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()
        return prepared_benchmark(
            tasks=tasks,
            public_artifacts=[],
            private_artifacts=[],
            grader_id=f"cannbench:{config['variant']}:{revision}:{config['mode']}:v1",
            runtime_id=runtime_id,
            metrics=cls.metrics,
            failure_scores=cls.failure_scores,
            primary_metric="score",
            execution=execution,
            grading=grading,
        )

    @classmethod
    def grading_identity(cls, config):
        identity = dict(
            _grading_identity(config),
            variant=config["variant"],
            report_glob=config["report_glob"],
            fallback_glob=config["fallback_glob"],
        )
        if config["variant"] == "fixed-operator":
            identity.update(
                suite_policy="shared-public-suite", feedback_policy="cannbench-public-v1", profiling=config["profiling"]
            )
        else:
            identity["suite_policy"] = "disjoint-operators"
        return identity

    @classmethod
    def create(cls, prepared, context):
        config = cls.resolve_config(context.config, base_dir=None)
        current = cls.prepare(config, None)
        expected = current["conditions"]
        revision = expected["execution"]["dataset_revision"]
        conditions = prepared["conditions"]
        execution = conditions.get("execution") or {}
        if execution.get("dataset_revision") != revision:
            raise ValueError("CANNBench dataset revision changed since preparation")
        if execution.get("variant") != config["variant"]:
            raise ValueError("CANNBench variant changed since preparation")
        if conditions.get("grading", {}).get("mode") != config["mode"]:
            raise ValueError("CANNBench grading mode changed since preparation")
        if conditions.get("grading") != cls.grading_identity(config):
            raise ValueError("CANNBench grading configuration changed since preparation")
        if execution != expected["execution"] or prepared["tasks"] != current["tasks"]:
            raise ValueError("CANNBench execution conditions or task splits changed since preparation")
        for key in ("grader_id", "runtime_id", "metrics", "primary_metric"):
            if conditions.get(key) != expected[key]:
                raise ValueError(f"CANNBench {key} changed since preparation")
        instance = cls(
            context.directory,
            context.run_id,
            config,
            revision,
            conditions["grader_id"],
            conditions["runtime_id"],
        )
        instance.evaluation_dispatch = context.dispatch
        instance.write_evidence = context.write_artifact
        return instance

    @classmethod
    def batch_dispatch_enabled(cls, config):
        return bool(config.get("eval") and config["eval"].get("device_selection"))

    def plan_evaluations(self, requests):
        from adapters.benchmarks.cannbench.device_selection import dispatch_plan

        evaluation = self.config["eval"]
        return dispatch_plan(evaluation, requests, timeout=evaluation["device_selection"]["query_timeout"])

    def __init__(self, directory, run_id, config, revision, grader_id, runtime_id):
        self.directory, self.run_id = Path(directory), run_id
        self.config, self.revision = config, revision
        self.grader_id, self.runtime_id = grader_id, runtime_id
        self.metrics, self.failure_scores = type(self).metrics, type(self).failure_scores
        self.mode = config["mode"]
        self.evaluation_dispatch = None
        self.write_evidence = self._write_standalone_evidence
        self.grading_timeout = config["eval"]["timeout"] if config["eval"] else self.grading_timeout

    @staticmethod
    def stage_tools(config):
        if config["variant"] != "fixed-operator":
            raise ValueError("CANNBench stage tools require fixed-operator")
        from adapters.benchmarks.cannbench.tools import stage_tools

        return stage_tools()

    def grade(self, task, result, *, timeout):
        if result["status"] == "failed":
            return dict(scores=dict(self.failure_scores), artifacts=result["artifacts"])
        evidence = result["payload"]
        if not isinstance(evidence, dict):
            raise AdapterError("Candidate evidence is missing", fatal=True)
        project, data = self._project(evidence, result["artifacts"])
        if self.mode == "stub":
            return dict(scores=_stub_scores(data), artifacts=[project])
        return self.grade_official_project(task, data, project, timeout=timeout)

    def _project(self, evidence, artifacts):
        reference = evidence.get("project")
        invalid = "Candidate project reference is invalid"
        if not isinstance(reference, dict) or set(reference) != {"path", "sha256"}:
            raise AdapterError(invalid, fatal=True)
        if not all(isinstance(reference[key], str) for key in ("path", "sha256")):
            raise AdapterError(invalid, fatal=True)
        if reference not in artifacts:
            raise AdapterError("Candidate project is not a declared execution artifact", fatal=True)
        data = read_regular(self.directory, reference["path"])
        if digest(data) != reference["sha256"]:
            raise AdapterError("Candidate project bundle changed", fatal=True)
        return reference, data

    def grade_official_project(self, task, data, project, *, timeout):
        """Grade a frozen project with the official suite and this Benchmark's policy."""
        if self.config["variant"] == "fixed-operator":
            return self._with_training_profile(task, data, project, timeout=timeout)
        return self._official(task, data, project, timeout=timeout)

    def validate_official_project(self, task, data, project, *, timeout):
        """Run public correctness only, skipping product performance and profiling."""
        return self._official(task, data, project, timeout=timeout, correctness_only=True)

    def _official(self, task, data, project, *, timeout, correctness_only=False):
        report, artifact, log_ref, result, config = client.measure(
            self,
            task,
            data,
            timeout=timeout,
            correctness_only=correctness_only,
            read_report=self._report,
            failure_facts=self._feedback_facts,
        )
        assignment = result["device_assignment"]
        feedback = self._feedback_facts(report, task, result)
        if config.get("device_selection"):
            feedback.setdefault("public_feedback", {})["device_assignment"] = assignment
        elif "public_feedback" in feedback:
            feedback["public_feedback"]["device_assignment"] = assignment
        if correctness_only:
            from adapters.benchmarks.cannbench.measurements.profiling import public_case_ids
            from adapters.benchmarks.cannbench.measurements.public_validation import check_report

            validation = check_report(report, task, set(public_case_ids(self.config).values()), result)
            return dict(
                validation=validation,
                measurement_device=config["device"],
                artifacts=[project, artifact, log_ref],
                **feedback,
            )
        if report.get("result_stage") != "final" or report.get("contains_performance") is not True:
            raise AdapterError(
                "Official grading requires a final performance report",
                retryable=True,
                facts=feedback,
            )
        scores = _scores(report)
        if scores is None:
            raise AdapterError("Official report has no usable score", retryable=True, facts=feedback)
        operators = report.get("operators")
        wrong_operator = "Official report belongs to a different operator"
        if not isinstance(operators, list) or len(operators) != 1 or not isinstance(operators[0], dict):
            raise AdapterError(wrong_operator, fatal=True)
        operator = operators[0]
        if (
            operator.get("rel_path") != task.public_input["spec_dir"]
            or operator.get("operator") != task.public_input["official_name"]
        ):
            raise AdapterError(wrong_operator, fatal=True)
        return dict(scores=scores, artifacts=[project, artifact, log_ref], **feedback)

    def measure_experiment(self, project_bundle, manifest, *, timeout):
        """Run a source-only microprobe in the platform-selected verifier sandbox."""
        from adapters.benchmarks.cannbench.measurements.kernel_experiment import measure_experiment

        return measure_experiment(self, project_bundle, manifest, timeout=timeout)

    def measure_probe(self, project_bundle, request, *, timeout):
        """Diagnostic subset measurements; never produces a formal score."""
        from adapters.benchmarks.cannbench.measurements.profiling import measure

        return measure(self, project_bundle, request, timeout=timeout)

    def _with_training_profile(self, task, data, project, *, timeout):
        from adapters.benchmarks.cannbench.measurements.profile_summary import (
            select_representatives,
        )

        started = time.monotonic()
        result = self._official(task, data, project, timeout=timeout)
        limits = self.config["profiling"]
        feedback = result.get("public_feedback", {})
        profiling = self
        auto_profile = limits["enabled"] and limits["automatic"] and task.split == "train"
        if auto_profile and self.config["eval"].get("device_selection"):
            profiling = copy.copy(self)
            profiling.evaluation_dispatch = dict(
                device=feedback["device_assignment"]["device"],
                policy="paired-profiler",
            )
        if auto_profile:
            measurements = []
            probe_started = time.monotonic()
            selected = select_representatives(feedback.get("cases", []), limits["representative_cases"])
            for case_id in selected:
                remaining = min(
                    limits["timeout"],
                    limits["total_timeout"] - (time.monotonic() - probe_started),
                    timeout - (time.monotonic() - started),
                )
                if remaining <= 0:
                    measurements.append(dict(available=False, case_id=case_id, reason="probe_time_budget_exhausted"))
                    break
                try:
                    value = profiling.measure_probe(
                        data,
                        dict(case_id=case_id.rsplit("_", 1)[-1], metric_group="PipeUtilization"),
                        timeout=remaining,
                    )
                except AdapterError as exc:
                    if (exc.facts or {}).get("remote_execution"):
                        measurements.append(
                            dict(
                                available=False,
                                case_id=case_id,
                                reason="remote_execution_uncertain",
                            )
                        )
                        break
                    value = dict(
                        available=False,
                        case_id=case_id,
                        reason="representative_profile_unavailable",
                    )
                except Exception:
                    value = dict(
                        available=False,
                        case_id=case_id,
                        reason="representative_profile_unavailable",
                    )
                measurements.append(value)
            feedback["profiler"] = dict(
                available=any(v.get("available") for v in measurements),
                selection="slowest successful public case, then distinct shape/dtype/attrs",
                diagnostic_only=True,
                representative_cases=selected,
                measurements=measurements,
            )
        return result

    def _feedback_facts(self, report, task, execution):
        if self.config["variant"] != "fixed-operator":
            return {}
        from adapters.benchmarks.cannbench.feedback import public_feedback

        # Specs, not report payloads, are the source of shape/dtype/attribute data.
        path = locate_tasks(self.config["dataset_root"]) / task.public_input["spec_dir"] / "cases.yaml"
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
        if report and not any(
            isinstance(op, dict)
            and op.get("rel_path") == task.public_input["spec_dir"]
            and op.get("operator") == task.public_input["official_name"]
            for op in report.get("operators", [])
        ):
            return {}
        public_cases = {}
        for case in raw.get("cases", []) if isinstance(raw, dict) else []:
            if isinstance(case, dict) and type(case.get("case_id")) in (str, int):
                key = f"{task.public_input['spec_dir']}_{case['case_id']}"
                public_cases[key] = {k: case[k] for k in ("input_shape", "dtype", "attrs") if k in case}
        feedback = public_feedback(report, task, execution, public_cases)
        if execution.get("device_assignment"):
            feedback["device_assignment"] = execution["device_assignment"]
        return dict(public_feedback=feedback)

    @staticmethod
    def upload_grading_workspace(config, workspace, values, budget):
        """Stage the workspace for the configured remote grading job."""
        return client.upload(config, workspace, values, budget)

    def _report(self, reports):
        for pattern in (self.config["report_glob"], self.config["fallback_glob"]):
            found = [path for path in reports.glob(pattern) if path.is_file() and path.stat().st_size > 0]
            if not found:
                continue
            newest = max(found, key=lambda path: path.stat().st_mtime_ns)
            try:
                parsed = json.loads(newest.read_bytes())
            except ValueError:
                continue
            if not isinstance(parsed, dict):
                continue
            data = json.dumps(parsed, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")
            return parsed, self.write_evidence(f"cannbench/{uuid.uuid4().hex}.json", data)
        return None, None

    def _write_standalone_evidence(self, path, data):
        relative = f"grading/{path}"
        target = self.directory / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return dict(path=relative, sha256=digest(data))


def _proto(raw):
    if not raw:
        return {}
    try:
        parsed = yaml.safe_load(raw.decode("utf-8", "replace"))
    except yaml.YAMLError:
        return {}
    if not isinstance(parsed, dict) or not isinstance(parsed.get("operator"), dict):
        return {}
    return parsed["operator"]


def _selected(config):
    records = scan_operators(config["dataset_root"], config["levels"])
    if config["operators"]:
        wanted = set(config["operators"])
        records = tuple(record for record in records if record["task_id"] in wanted)
        missing = wanted - {record["task_id"] for record in records}
        if missing:
            raise ConfigurationError("operators", "Unknown operator: " + ", ".join(sorted(missing)))
    return records


def _eval_config(value, mode):
    if value is None:
        if mode == "official":
            raise ConfigurationError("eval", "Official grading requires an eval mapping")
        return None
    result = fields(
        value,
        dict(
            kind="local",
            command="",
            cwd="",
            ssh_host="",
            ssh_user="",
            remote_workdir="",
            askpass="",
            password_env="",
            device="",
            device_selection=None,
            timeout=1800,
        ),
    )
    if result["kind"] not in ("local", "ssh"):
        raise ConfigurationError("eval.kind", "Expected one of: local, ssh")
    for key in (
        "command",
        "cwd",
        "ssh_host",
        "ssh_user",
        "remote_workdir",
        "askpass",
        "password_env",
        "device",
    ):
        if not isinstance(result[key], str):
            raise ConfigurationError(f"eval.{key}", "Expected text")
    if not result["command"].strip():
        raise ConfigurationError("eval.command", "Expected a nonempty command template")
    if result["kind"] == "ssh":
        if not result["ssh_host"].strip():
            raise ConfigurationError("eval.ssh_host", "SSH evaluation requires a host")
        if not result["remote_workdir"].strip():
            result["remote_workdir"] = "/tmp/corsi-grading/{run_id}/{nonce}"
    number(result["timeout"], "eval.timeout")
    from adapters.benchmarks.cannbench.device_selection import normalize

    selection = normalize(result.pop("device_selection"))
    if selection is not None:
        if "{device}" not in result["command"] or "bash scripts/run_evaluation.sh" not in result["command"]:
            raise ConfigurationError("eval.command", "Dynamic selection requires the official entry and {device}")
        result["device_selection"] = selection
    return result


def _grading_identity(config):
    if config["mode"] == "stub":
        return dict(mode="stub", command="stub")
    evaluation = config["eval"]
    identity = dict(
        mode="official",
        kind=evaluation["kind"],
        command=evaluation["command"],
        cwd=evaluation["cwd"],
        device=evaluation["device"],
        ssh_host=evaluation["ssh_host"],
        ssh_user=evaluation["ssh_user"],
        remote_workdir=evaluation["remote_workdir"],
        timeout=evaluation["timeout"],
    )
    if evaluation.get("device_selection"):
        identity["device_selection"] = evaluation["device_selection"]
    return identity


def _scores(report):
    if not isinstance(report, dict):
        return None
    if report.get("result_stage", "final") != "final" or report.get("contains_performance", True) is not True:
        return None
    total, passed, failed = (
        report.get("total_cases"),
        report.get("passed_cases"),
        report.get("failed_cases"),
    )
    if not all(isinstance(value, int) for value in (total, passed, failed)):
        operators = report.get("operators")
        if isinstance(operators, list) and len(operators) == 1 and isinstance(operators[0], dict):
            single = operators[0]
            total = single.get("total_cases")
            passed = single.get("passed_cases")
            failed = single.get("failed_cases")
    if not all(type(value) is int for value in (total, passed, failed)) or total <= 0:
        return None
    elif passed < 0 or failed < 0 or passed + failed != total:
        return None
    elif failed == 0 and passed == total:
        correct = 1.0
    else:
        correct = round(max(0, min(passed, total)) / total, 6)
    score = report.get("overall_score")
    if not _finite(score) or score < 0:
        return None
    return dict(correct=float(correct), score=float(score))


def _stub_scores(data):
    """Deterministic plumbing-only score; never evidence about a real kernel."""
    value = int(digest(data)[:8], 16)
    return dict(correct=1.0, score=round(40 + (value % 4000) / 100, 2))


def _path(value, base_dir, path):
    text(value, path)
    candidate = Path(value)
    if not candidate.is_absolute():
        if base_dir is None:
            raise ConfigurationError(path, "Absolute path is required when the base directory is unknown")
        candidate = Path(base_dir) / candidate
    return str(candidate.resolve())


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)
