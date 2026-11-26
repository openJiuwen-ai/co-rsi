# coding: utf-8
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

import hashlib
import io
import json
import math
import os
import random
import re
import shlex
import time
import uuid
from dataclasses import asdict
from pathlib import Path

import yaml

from corsi.adapters.shared.project_bundle import digest, unpack
from corsi.compatibility import renamed_keywords
from corsi.substrate.configuration import ConfigurationError, fields, integer, number, text
from corsi.substrate.evaluation.evaluator import AdapterError, Task
from corsi.substrate.process.command import bash_command, run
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
        (
            path
            for path in tasks_root.iterdir()
            if path.is_dir() and LEVEL_PATTERN.fullmatch(path.name)
        ),
        key=lambda path: int(LEVEL_PATTERN.fullmatch(path.name).group(1)),
    ):
        number_ = int(LEVEL_PATTERN.fullmatch(level.name).group(1))
        if wanted is not None and number_ not in wanted:
            continue
        for operator in sorted(path for path in level.iterdir() if path.is_dir()):
            files = {
                name: (operator / name).read_bytes()
                for name in SPEC_FILES
                if (operator / name).is_file()
            }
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
        raise ConfigurationError(
            "counts", f"Requested {total} operators but only {len(pool)} are available"
        )
    random.Random(seed).shuffle(pool)
    picked = pool[:total]
    return picked[:train], picked[train : train + val], picked[train + val :]


class CannBenchOperators:
    metering = "none"
    grading_timeout = 1800
    retry_safe = False
    metrics = {
        "correct": dict(
            unit="fraction", direction="maximize", aggregation="mean", zero_is_failure=True
        ),
        "score": dict(
            unit="points", direction="maximize", aggregation="mean", zero_is_failure=True
        ),
    }
    failure_scores = {"correct": 0.0, "score": 0.0}

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.compatibility import SPLITS, aliases

        config = aliases(config, SPLITS)
        result = fields(
            config,
            dict(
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
        if not isinstance(result["operators"], list) or any(
            not isinstance(item, str) for item in result["operators"]
        ):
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
        if result["eval"] and result["eval"].get("device_selection") and max(result[k] for k in ("train","val","test")) > 1:
            raise ConfigurationError("counts","Dynamic batch dispatch requires one operator per evaluation")
        return result
    @classmethod
    def prepare(cls, config, context):
        records = _selected(config)
        revision = dataset_revision(records)
        splits = partition(
            records,
            train=config["train"],
            val=config["val"],
            test=config["test"],
            seed=config["seed"],
        )
        tasks = tuple(
            Task(
                task_id=record["task_id"],
                content_id=record["content_sha256"],
                split=split,
                public_input={
                    key: record[key]
                    for key in (
                        "task_id",
                        "official_name",
                        "category",
                        "difficulty",
                        "spec_dir",
                    )
                },
            )
            for split, members in zip(("train", "val", "test"), splits, strict=True)
            for record in members
        )
        grading = _grading_identity(config)
        execution = dict(
            adapter="cannforge-agent-v1",
            dataset_revision=revision,
            dataset_full_revision=dataset_revision(scan_operators(config["dataset_root"])),
        )
        runtime_id = hashlib.sha256(
            json.dumps(dict(execution=execution, grading=grading), sort_keys=True).encode("utf-8")
        ).hexdigest()
        return dict(
            schema_version=1,
            tasks=[asdict(task) for task in tasks],
            public_artifacts=[],
            private_artifacts=[],
            conditions=dict(
                grader_id=f"cannbench:{revision}:{config['mode']}:v1",
                runtime_id=runtime_id,
                metrics=cls.metrics,
                failure_scores=cls.failure_scores,
                execution=execution,
                grading=grading,
            ),
        )

    @classmethod
    def from_runtime(cls, config, runtime):
        config = cls.normalize_config(config, base_dir=None)
        revision = dataset_revision(_selected(config))
        conditions = runtime["conditions"]
        execution = conditions.get("execution") or {}
        if execution.get("dataset_revision") != revision:
            raise ValueError("CANNBench dataset revision changed since preparation")
        if conditions.get("grading", {}).get("mode") != config["mode"]:
            raise ValueError("CANNBench grading mode changed since preparation")
        if conditions.get("grading") != _grading_identity(config):
            raise ValueError("CANNBench grading configuration changed since preparation")
        instance = cls(
            runtime["directory"],
            runtime["run_id"],
            config,
            revision,
            conditions["grader_id"],
            conditions["runtime_id"],
        )
        instance.evaluation_dispatch = runtime.get("evaluation_dispatch")
        return instance

    @classmethod
    def batch_dispatch_enabled(cls, config):
        return bool(config.get("eval") and config["eval"].get("device_selection"))

    def plan_evaluations(self, requests):
        from corsi.adapters.benchmarks.cannbench.device_selection import dispatch_plan
        return dispatch_plan(self.config["eval"],requests,timeout=self.config["eval"]["device_selection"]["query_timeout"])

    def __init__(self, directory, run_id, config, revision, grader_id, runtime_id):
        self.directory, self.run_id = Path(directory), run_id
        self.config, self.revision = config, revision
        self.grader_id, self.runtime_id = grader_id, runtime_id
        self.metrics, self.failure_scores = type(self).metrics, type(self).failure_scores
        self.mode = config["mode"]
        self.grading_timeout = config["eval"]["timeout"] if config["eval"] else self.grading_timeout

    def grade(self, task, output, *, timeout):
        failed = dict(scores=dict(self.failure_scores), artifacts=[])
        if not isinstance(output, dict) or output.get("status") != "completed":
            return failed
        evidence = output.get("output")
        if not isinstance(evidence, dict):
            raise AdapterError("Candidate evidence is missing", fatal=True)
        if (
            evidence.get("task_id"),
            evidence.get("content_id"),
            evidence.get("repetition"),
        ) != (task.task_id, task.content_id, task.repetition):
            raise AdapterError("Candidate output belongs to a different task", fatal=True)
        project, data = self._project(evidence)
        if self.mode == "stub":
            return dict(scores=_stub_scores(data), artifacts=[project])
        return self._official(task, data, project, timeout=timeout)

    def _project(self, evidence):
        reference = evidence.get("project")
        if (
            not isinstance(reference, dict)
            or set(reference) != {"path", "sha256"}
            or not isinstance(reference["path"], str)
            or not isinstance(reference["sha256"], str)
        ):
            raise AdapterError("Candidate project reference is invalid", fatal=True)
        data = read_regular(self.directory, reference["path"])
        if digest(data) != reference["sha256"]:
            raise AdapterError("Candidate project bundle changed", fatal=True)
        return reference, data

    def _official(self, task, data, project, *, timeout, correctness_only=False):
        workspace = self.directory / "grading-workspaces" / uuid.uuid4().hex
        try:
            unpack(data, workspace / "project")
        except ValueError as exc:
            raise AdapterError(f"Candidate project bundle is invalid: {exc}", fatal=True) from exc
        reports = workspace / "reports"
        reports.mkdir(parents=True, exist_ok=True)
        from corsi.adapters.benchmarks.cannbench.device_selection import selected_config, isolated_command
        started = time.monotonic()
        config, assignment = selected_config(self,timeout=timeout)
        values = dict(
            cann_bench=config["cwd"] or "",
            project=str(workspace / "project"),
            task=task.task_id,
            task_dir=f"tasks/{task.public_input['spec_dir']}",
            operator=task.public_input["official_name"],
            reports=str(reports),
            device=config["device"] or "",
            run_id=self.run_id,
            nonce=uuid.uuid4().hex,
        )
        budget = min(timeout, config["timeout"]) - (time.monotonic()-started)
        if budget <= 0:
            raise AdapterError("NPU selection exhausted the evaluation timeout",retryable=True)
        if config["kind"] == "ssh":
            self._upload(config, workspace, values, budget)
        command = _format(config["command"], values)
        if config.get("device_selection"):
            command = isolated_command(command,values)
        if correctness_only:
            command += " --no-perf"
        if config["kind"] == "ssh":
            script = f"cd {shlex.quote(config['cwd'])} && {command}" if config["cwd"] else command
            result = _ssh(config, script, timeout=max(0.01, budget - (time.monotonic() - started)))
        else:
            result = run(
                bash_command(command),
                cwd=config["cwd"] or None,
                timeout=budget,
            )
        from corsi.adapters.benchmarks.cannbench.feedback import build_status, compile_log_tail

        result["device_assignment"] = assignment

        compilation_failed = build_status(result.get("stdout", "") + "\n" + result.get("stderr", "")) == "failed"
        if compilation_failed:
            result["compile_log"] = compile_log_tail(
                config, values["project"], timeout=budget - (time.monotonic() - started))
        log = json.dumps(result, ensure_ascii=False).encode("utf-8")
        log_path = workspace / "execution.json"
        log_path.write_bytes(log)
        log_ref = dict(path=log_path.relative_to(self.directory).as_posix(), sha256=digest(log))
        if compilation_failed:
            # Compilation has no final report to download. Preserve its public
            # diagnostics before the missing-report path can obscure the cause.
            raise AdapterError("Official evaluation compilation failed", retryable=True,
                               facts=self._feedback_facts(None, task, result))
        if result["timed_out"]:
            raise AdapterError("Official evaluation timed out", retryable=True,
                               facts=self._feedback_facts(None, task, result))
        if config["kind"] == "ssh":
            try:
                self._download(config, reports, values, max(0.01, budget - (time.monotonic() - started)))
            except AdapterError as exc:
                raise AdapterError("Official evaluation report download failed", retryable=True,
                                   facts=self._feedback_facts(None, task, result)) from exc
        report, artifact = self._report(reports)
        if report is None:
            raise AdapterError(
                f"Official evaluation produced no report (exit {result['code']})", retryable=True,
                facts=self._feedback_facts(None, task, result)
            )
        feedback = self._feedback_facts(report, task, result)
        if config.get("device_selection"):
            feedback.setdefault("public_feedback", {})["device_assignment"] = assignment
        elif "public_feedback" in feedback:
            feedback["public_feedback"]["device_assignment"] = assignment
        if correctness_only:
            from corsi.adapters.benchmarks.cannbench.public_validation import check_report
            from corsi.adapters.benchmarks.cannbench.profiling import public_case_ids
            validation = check_report(report, task, set(public_case_ids(self.config).values()), result)
            return dict(validation=validation, measurement_device=config["device"],artifacts=[project, artifact, log_ref], **feedback)
        if report.get("result_stage") != "final" or report.get("contains_performance") is not True:
            raise AdapterError("Official grading requires a final performance report", retryable=True, facts=feedback)
        scores = _scores(report)
        if scores is None:
            raise AdapterError("Official report has no usable score", retryable=True, facts=feedback)
        operators = report.get("operators")
        if (
            not isinstance(operators, list)
            or len(operators) != 1
            or not isinstance(operators[0], dict)
            or operators[0].get("rel_path") != task.public_input["spec_dir"]
            or operators[0].get("operator") != task.public_input["official_name"]
        ):
            raise AdapterError("Official report belongs to a different operator", fatal=True)
        return dict(scores=scores, artifacts=[project, artifact, log_ref], **feedback)

    def _feedback_facts(self, report, task, execution):
        """Opt-in public projection; raw grading artifacts stay private by default."""
        return {}

    def _upload(self, config, workspace, values, budget):
        """Stage the candidate project and an empty report directory on the host."""
        template = config["remote_workdir"] or "/tmp/corsi-grading/{run_id}/{nonce}"
        remote = _format(template, values)
        values["remote_project"] = f"{remote}/project"
        values["remote_reports"] = f"{remote}/reports"
        values["project"] = values["remote_project"]
        values["reports"] = values["remote_reports"]
        prepare = (
            f"mkdir -p {shlex.quote(values['remote_project'])}"
            f" {shlex.quote(values['remote_reports'])}"
            f" && tar -xzf - -C {shlex.quote(values['remote_project'])}"
        )
        from corsi.adapters.shared.project_bundle import pack

        result = _ssh_binary(
            config, prepare, timeout=min(budget, 300), data=pack(workspace / "project")
        )
        if result["timed_out"] or result["code"] != 0:
            raise AdapterError(
                f"Remote project staging failed (exit {result['code']}): "
                f"{result['stderr'].strip()[:300]}",
                retryable=True,
            )

    def _download(self, config, reports, values, budget):
        """Copy the host report directory back so ``_report`` can read it locally."""
        remote = shlex.quote(values["remote_reports"])
        # Raw profiler trees contain host-specific, deeply nested paths that exceed
        # Windows MAX_PATH. Keep them on the verifier; fetch reports and logs only.
        result = _ssh_binary(
            config, "tar --exclude=prof_data -czf - -C " + remote + " .", timeout=min(budget, 300)
        )
        if result["timed_out"] or result["code"] != 0:
            raise AdapterError(
                f"Remote report download failed (exit {result['code']})", retryable=True
            )
        try:
            unpack(result["stdout"], reports)
        except (ValueError, EOFError) as exc:
            raise AdapterError(f"Remote report bundle is invalid: {exc}", retryable=True) from exc

    def _report(self, reports):
        for pattern in (self.config["report_glob"], self.config["fallback_glob"]):
            found = [
                path for path in reports.glob(pattern) if path.is_file() and path.stat().st_size > 0
            ]
            if not found:
                continue
            newest = max(found, key=lambda path: path.stat().st_mtime_ns)
            try:
                parsed = json.loads(newest.read_bytes())
            except ValueError:
                continue
            if not isinstance(parsed, dict):
                continue
            relative = f"grading/{uuid.uuid4().hex}.json"
            target = self.directory / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            data = json.dumps(parsed, ensure_ascii=False, sort_keys=True, allow_nan=False).encode(
                "utf-8"
            )
            target.write_bytes(data)
            return parsed, dict(path=relative, sha256=digest(data))
        return None, None

    def aggregate(self, scores):
        if not scores:
            return dict(self.failure_scores)
        count = len(scores)
        return {name: sum(float(item[name]) for item in scores) / count for name in self.metrics}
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
    for key in ("command", "cwd", "ssh_host", "ssh_user", "remote_workdir", "askpass", "password_env", "device"):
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
    from corsi.adapters.benchmarks.cannbench.device_selection import normalize
    selection = normalize(result.pop("device_selection"))
    if selection is not None:
        if "{device}" not in result["command"] or "bash scripts/run_evaluation.sh" not in result["command"]:
            raise ConfigurationError("eval.command","Dynamic selection requires the official entry and {device}")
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
    if (
        report.get("result_stage", "final") != "final"
        or report.get("contains_performance", True) is not True
    ):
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


def _format(template, values):
    result = template
    for key, value in values.items():
        result = result.replace("{" + key + "}", value)
    return result


def _ssh_argv(config, script):
    target = (
        f"{config['ssh_user']}@{config['ssh_host']}" if config["ssh_user"] else config["ssh_host"]
    )
    return [
        "ssh",
        "-T",
        "-o",
        "StrictHostKeyChecking=accept-new",
        "-o",
        "ConnectTimeout=20",
        target,
        # ssh joins its arguments into one remote command line, so the remote
        # shell must receive the quoting we build here instead of bare argv.
        "bash -lc " + shlex.quote(script),
    ]


def _ssh_text(config, script):
    """Flatten a remote command so it can be piped to or from a local process."""
    return " ".join(shlex.quote(part) for part in _ssh_argv(config, script))


def _ssh(config, script, *, timeout):
    if config.get("password_env"):
        result = _ssh_binary(config, script, timeout=timeout)
        return dict(
            result,
            stdout=result["stdout"].decode("utf-8", "replace"),
            stderr=result["stderr"].decode("utf-8", "replace"),
        )
    return run(_ssh_argv(config, script), timeout=timeout, env=_ssh_env(config))


def _ssh_binary(config, script, *, timeout, data=None):
    """Transport tar bytes without passing them through a text shell pipeline."""
    if not config.get("password_env"):
        from corsi.substrate.process.command import run_binary

        return run_binary(
            _ssh_argv(config, script), timeout=timeout, env=_ssh_env(config), data=data
        )
    try:
        import paramiko
    except ImportError as exc:
        raise AdapterError("Password SSH requires the corsi[cannbench] extra", fatal=True) from exc
    password = os.environ.get(config["password_env"])
    if not password:
        raise AdapterError("SSH password environment variable is not set", fatal=True)
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    try:
        client.connect(
            config["ssh_host"],
            username=config["ssh_user"] or None,
            password=password,
            timeout=min(timeout, 20),
            auth_timeout=min(timeout, 20),
            banner_timeout=min(timeout, 20),
            allow_agent=False,
            look_for_keys=False,
        )
        channel = client.get_transport().open_session(timeout=timeout)
        channel.settimeout(timeout)
        channel.exec_command("bash -lc " + shlex.quote(script))
        if data:
            channel.sendall(data)
        channel.shutdown_write()
        out, err = io.BytesIO(), io.BytesIO()
        deadline = time.monotonic() + timeout
        while True:
            while channel.recv_ready():
                out.write(channel.recv(65536))
            while channel.recv_stderr_ready():
                err.write(channel.recv_stderr(65536))
            if (
                channel.eof_received
                and channel.exit_status_ready()
                and not channel.recv_ready()
                and not channel.recv_stderr_ready()
            ):
                break
            if time.monotonic() >= deadline:
                channel.close()
                return dict(code=-1, stdout=out.getvalue(), stderr=err.getvalue(), timed_out=True)
            time.sleep(0.01)
        return dict(
            code=channel.recv_exit_status(),
            stdout=out.getvalue(),
            stderr=err.getvalue(),
            timed_out=False,
        )
    except (OSError, paramiko.SSHException) as exc:
        raise AdapterError(f"SSH transport failed: {type(exc).__name__}", retryable=True) from exc
    finally:
        client.close()


def _ssh_env(config):
    """Password authentication without sshpass: OpenSSH asks this program."""
    askpass = config["askpass"]
    if not askpass:
        return None
    return dict(
        os.environ,
        SSH_ASKPASS=askpass,
        SSH_ASKPASS_REQUIRE="force",
        DISPLAY=os.environ.get("DISPLAY") or ":0",
    )


def _path(value, base_dir, path):
    text(value, path)
    candidate = Path(value)
    if not candidate.is_absolute():
        if base_dir is None:
            raise ConfigurationError(
                path, "Absolute path is required when the base directory is unknown"
            )
        candidate = Path(base_dir) / candidate
    return str(candidate.resolve())


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)

