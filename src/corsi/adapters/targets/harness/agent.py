# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Formal snapshot/usage bridge shared by registered harness task adapters."""

import asyncio
import os
import time
import uuid
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.shared.backends import create_target
from corsi.adapters.shared.native_options import native_llm, native_options, normalize_native
from corsi.contracts.benchmark import AdapterError
from corsi.substrate.configuration import number, text
from corsi.substrate.metering.external_usage import collect_usage, usage_is_complete
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from corsi.substrate.telemetry.log_redaction import redact


class _TaskArtifacts:
    """Publish outputs without replaying the execution journal.

    The Runner validates references against the main run when recording results.
    """

    def __init__(self, directory, run_id):
        self.archive = Archive(Path(directory) / "agent-outputs", run_id)

    def write_json_artifact(self, relative, content):
        prefix = "agent-outputs/"
        if not relative.startswith(prefix):
            raise ValueError("Task artifacts must stay in agent-outputs")
        reference = self.archive.write_json_artifact(relative[len(prefix):], content)
        return dict(reference, path=prefix + reference["path"])


class AgentTarget:
    metering = "external"
    execution_timeout = 120
    retry_safe = False
    requires_usage = True

    @property
    def allow_failure_scores(self):
        return self.config["failure_policy"] == "score"

    @property
    def usage_metric(self):
        return "tokens" if self.allow_failure_scores else None

    @property
    def usage_provider(self):
        return self.config["provider"]

    @property
    def usage_model(self):
        return os.environ.get(self.config["model_env"], "")

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = normalize_native(config, base_dir)
        if value.get("upstream_stream") and not value.get("trusted_model_gateway"):
            raise ValueError("Target upstream streaming requires the trusted gateway")
        return value

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls(
            runtime["directory"], runtime["run_id"], cls.normalize_config(config, base_dir=None)
        )

    def __init__(self, directory, run_id, config):
        self.directory, self.run_id = Path(directory), run_id
        self.config = self.normalize_config(config, base_dir=None)
        self.execution_timeout = self.config["timeout"]

    def execute(self, snapshot_id, task, *, timeout):
        return self.execute_with_recovery(snapshot_id, task, timeout=timeout, previous_failures=[])

    def execute_with_recovery(self, snapshot_id, task, *, timeout, previous_failures):
        number(timeout, "timeout")
        prompt = text(task.public_input.get("prompt"), "prompt")
        # Credentials are read only in the execution process, never serialized.
        llm = self._model_config()
        cap = self.config["max_retry_tokens"] or self.config["max_tokens"]
        for failure in previous_failures:
            prior = failure.get("output", {})
            requested = prior.get("request_max_tokens", llm["max_tokens"])
            if type(requested) is int and requested > 0:
                llm["max_tokens"] = min(
                    cap,
                    max(
                        llm["max_tokens"],
                        requested * (2 if prior.get("failure_kind") == "output_limit" else 1),
                    ),
                )
        store = SnapshotStore(
            self.directory, FileRules(lambda _: True, "agent-snapshot"), create=False
        )
        snapshot = store.load(snapshot_id)
        archive = _TaskArtifacts(self.directory, self.run_id)
        adapter = self._adapter(llm, timeout)
        return self._execute(adapter, store, snapshot, archive, task, prompt, llm)

    def _model_config(self):
        return native_llm(self.config)

    def _adapter(self, llm, timeout):
        options = native_options(self.config)
        from corsi.agents.registry import harness

        options.update(
            {
                key: self.config[key]
                for key in harness(self.config["backend"]).task_options
                if key in self.config
            }
        )
        if self.config["backend"] == "liteagent" and not self.config.get("container_image"):
            from corsi.adapters.shared.native_options import liteagent_web

            options["web"] = liteagent_web(self.config)
        options["timeout"] = min(timeout, self.execution_timeout)
        return create_target(llm, self.config["backend"], **options)

    def validate_candidate(self, files):
        from corsi.agents.registry import harness, resolve

        check = harness(self.config["backend"]).candidate_check
        if check:
            resolve(check)(files, self.config)

    @staticmethod
    def allows_incomplete_usage(evidence):
        return evidence.get("recovered_gateway_timeout") is True

    def _recovered_gateway_timeout(self, answer, trace, usage):
        if self.config["backend"] != "liteagent" or not answer.strip():
            return False
        audit = next(
            (row for row in trace if row.get("type") == "trusted_model_gateway"), None
        )
        if audit is None or audit["violations"]:
            return False
        records = audit["records"]
        if not records or records[-1].get("error"):
            return False
        successful = [row for row in records if not row.get("error")]
        timeouts = len(records) - len(successful)
        return (
            0 < len(successful) <= self.config["max_turns"]
            and 0 < usage.missing_usage_calls <= timeouts
            and all(
                row.get("retryable_timeout") is True and row.get("error_kind") == "timeout"
                for row in records
                if row.get("error")
            )
            and usage_is_complete(collect_usage(successful))
        )

    def _task_context(self, task, snapshot_id):
        return dict(
            run_id=self.run_id, task_id=task.task_id,
            execution_id=os.environ.get("CORSI_EXECUTION_ID"),
            deadline=float(os.environ.get("CORSI_EXECUTION_DEADLINE", "inf")),
        )

    def _execute(self, adapter, store, snapshot, archive, task, prompt, llm):
        snapshot_id = snapshot.snapshot_id
        started = time.monotonic()
        cancelled = None
        with (
            store.materialize(snapshot) as resources,
            TemporaryDirectory(prefix="corsi-agent-task-") as working,
        ):
            try:
                result = adapter.run_task(
                    resources,
                    prompt,
                    working,
                    ctx=self._task_context(task, snapshot_id),
                )
            except asyncio.CancelledError as exc:
                cancelled = exc
                result = getattr(exc, "target_result", None)
                if result is None:
                    raise
            answer, trace, usage, error = result
            complete = cancelled is None and usage_is_complete(usage)
            kind = classify_failure(error, trace)
            evidence = redact(
                dict(
                    snapshot_id=snapshot_id,
                    task_id=task.task_id,
                    content_id=task.content_id,
                    repetition=task.repetition,
                    task_prompt=prompt,
                    answer=answer,
                    trace=trace,
                    usage=asdict(usage),
                    external_usage_complete=complete,
                    error=error,
                    failure_kind=kind,
                    request_max_tokens=llm["max_tokens"],
                ),
                [llm["api_key"], llm["base_url"]],
            )
            if cancelled is None and not error and not complete:
                if self._recovered_gateway_timeout(answer, trace, usage):
                    evidence["recovered_gateway_timeout"] = True
            artifact = archive.write_json_artifact(
                f"agent-outputs/{uuid.uuid4().hex}.json", evidence
            )
        missing_required_usage = (
            self.requires_usage and not complete and not self.allows_incomplete_usage(evidence)
        )
        facts = dict(
            status="completed" if not error and not missing_required_usage else "failed",
            output=evidence,
            artifacts=[artifact],
            elapsed=time.monotonic() - started,
            token_usage=dict(
                provider=self.config["provider"],
                model=llm["model_name"],
                complete=complete,
                usage=dict(input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens),
                granularity="aggregate",
                call_count=usage.llm_calls,
            ),
        )
        if cancelled is not None:
            raise AdapterError(
                "Agent cancelled; external usage incomplete",
                fatal=True,
                cancelled=True,
                facts=facts,
            ) from cancelled
        if error or missing_required_usage:
            # Target completeness is independent of the metering source.
            ordinary = self.allow_failure_scores and kind != "configuration"
            retryable = ordinary and (
                kind == "transient"
                or (
                    kind == "output_limit"
                    and llm["max_tokens"]
                    < (self.config["max_retry_tokens"] or self.config["max_tokens"])
                )
            )
            raise AdapterError(
                error or "Agent external usage incomplete",
                fatal=not ordinary,
                retryable=retryable,
                facts=facts,
            )
        invalid_answer = "Agent answer or token counters are invalid"
        if not isinstance(answer, str):
            raise AdapterError(invalid_answer, fatal=True, facts=facts)
        token_counts = (usage.prompt_tokens, usage.completion_tokens, usage.total_tokens)
        if (
            any(type(value) is not int or value < 0 for value in token_counts)
            or usage.total_tokens != usage.prompt_tokens + usage.completion_tokens
        ):
            raise AdapterError(invalid_answer, fatal=True, facts=facts)
        facts["answer"] = evidence["answer"]
        return facts


def classify_failure(error, trace):
    if not error:
        return None
    if error.startswith("TaskContainerTimeout:"):
        return "execution"
    calls = [row for row in trace if row.get("type") == "model_usage"]
    last = calls[-1] if calls else {}
    reason = last.get("finish_reason")
    if reason in ("length", "max_output_tokens"):
        return "output_limit"
    if reason == "content_filter" or last.get("error_code") in (
        "content_filter",
        "content_policy_violation",
    ):
        return "filtered"
    status = last.get("status_code")
    if status in (400, 401, 402, 403, 404, 422):
        return "configuration"
    if status == 429 or (type(status) is int and status >= 500):
        return "transient"
    if last.get("error_type") in (
        "APITimeoutError",
        "APIConnectionError",
        "RateLimitError",
        "InternalServerError",
        "TimeoutError",
        "CancelledError",
    ):
        return "transient"
    return "execution" if calls else "configuration"
