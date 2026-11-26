# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Rebuild a metered model capability and durable artifacts inside one execution."""

import hashlib
from pathlib import Path

from corsi.kernel.evaluation.managed import construct
from corsi.kernel.execution.supervisor import publish, read
from corsi.substrate.metering.llm_meter import CallContext, UsageMeter, UsageRecorder
from corsi.substrate.storage._archive_storage import ensure_directory


class ArtifactFailure(RuntimeError):
    fatal = True


class WorkerArtifacts:
    def __init__(self, directory):
        self.directory = Path(directory)
        ensure_directory(self.directory / "artifacts")

    def __call__(self, name, value):
        if not name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):
            raise ValueError("Invalid stage artifact name")
        try:
            publish(self.directory / "artifacts" / f"{name}.json", value)
        except OSError as exc:
            raise ArtifactFailure("Stage artifact persistence failed") from exc

    def allow_crash_retry(self):
        """Allow a retry-safe operator to recover an abrupt exit without a result."""
        publish(self.directory / "crash-retry.json", {})

    def previous_execution_result(self, execution_id):
        """Read an owned sibling execution through normal result admission."""
        from corsi.kernel.execution.supervisor import ProcessExecutor

        return ProcessExecutor(self.directory.parent).recover(execution_id)


def build_model(directory, configuration):
    model = construct(configuration["model"]["client"])
    if getattr(model, "usage_protocol", None) == "corsi.external-agent.v1":
        from corsi.substrate.metering.external_agent_meter import BoundExternalAgent

        return BoundExternalAgent(directory, configuration, model)
    from corsi.substrate.metering.agent_core_meter import BoundModel, MeteredModel

    directory = Path(directory)
    ensure_directory(directory / "usage")

    def save(fact):
        token = hashlib.sha256(fact["call_id"].encode()).hexdigest()
        publish(directory / "usage" / f"{token}.json", fact)

    meter = UsageMeter(configuration["context"]["run_id"], save, **configuration["meter"])
    meter.restore(configuration["facts"])

    def trace(call_id, name, value):
        import dataclasses
        import json

        from corsi.substrate.storage._archive_storage import artifact_digest, encode_json, redact
        from corsi.substrate.telemetry.log_redaction import redact_text, secrets_from
        from corsi.substrate.telemetry.runtime_logging import _emergency, emit

        def serialize(item):
            if hasattr(item, "model_dump"):
                return item.model_dump(mode="json")
            if dataclasses.is_dataclass(item):
                return dataclasses.asdict(item)
            if hasattr(item, "__dict__"):
                return vars(item)
            return str(item)

        try:
            secrets = secrets_from(configuration)
            data = json.loads(json.dumps(value, default=serialize, ensure_ascii=False))
            data = json.loads(redact_text(encode_json(redact(data, secrets)).decode(), secrets))
            path = directory / "artifacts" / f"model-{call_id}-{name}.json"
            ensure_directory(path.parent)
            publish(path, data)
            relative = path.relative_to(directory.parent.parent).as_posix()
            emit(
                "model_trace_recorded",
                model_call_id=call_id,
                part=name,
                artifacts=[
                    dict(path=relative, sha256=artifact_digest(directory.parent.parent, relative))
                ],
            )
        except Exception:
            _emergency()

    wrapped = MeteredModel(
        model,
        meter,
        provider=configuration["model"]["provider"],
        model_name=configuration["model"]["model_name"],
        normalization=configuration["model"].get("normalization"),
        metering=model.metering,
        trace=trace,
    )
    return BoundModel(wrapped, CallContext(**configuration["context"]))


def collect_usage(executor, archive, meter):
    if meter is None:
        return
    recorder = UsageRecorder(archive)
    coordinator = getattr(executor, "coordinator", None)
    active_tokens = {
        hashlib.sha256(work.request.args[0].encode()).hexdigest()
        for work in (coordinator.executions if coordinator is not None else ())
        if not work.done
    }

    from corsi.substrate.sandbox.audit import audit_records, saved_audits

    for path in sorted(executor.directory.glob("*/artifacts/agentic-usage.json")):
        if path.parent.parent.name in active_tokens:
            continue
        receipt = read(path)
        directory = path.parent.parent
        request = read(directory / "request.json")
        execution_id = request["execution_id"]
        stage = "diagnose" if request.get("method") == "diagnose" else "optimize"
        gateway = path.parent / "agentic-gateway-usage.json"
        native = path.parent / "miniagent-usage.json"
        if receipt["backend"] == "miniagent" and native.exists():
            from corsi.substrate.metering.external_usage import collect_usage as validate_counters

            audit = read(native)
            calls = audit["model_calls"]
            for index, call in enumerate(calls):
                counters = validate_counters([call])
                raw = call.get("usage", {})
                detail = raw.get("prompt_tokens_details") or {}
                usage = dict(
                    input_tokens=raw.get("prompt_tokens"),
                    output_tokens=raw.get("completion_tokens"),
                    cache_read_tokens=detail.get("cached_tokens"),
                )
                meter.record(
                    execution_id + f":miniagent:{index}",
                    CallContext(
                        run_id=archive.run_id,
                        purpose="worker_usage",
                        stage=stage,
                        attempt_id=receipt["attempt_id"],
                        snapshot_id=receipt["parent_snapshot"],
                        scope_id=execution_id,
                    ),
                    usage,
                    provider=receipt["backend"],
                    model=call.get("model", receipt["model"]),
                    elapsed=call.get("latency_seconds"),
                    complete=not counters.usage_unknown and call.get("terminal_usage") is True,
                    scope_id=execution_id,
                )
            if calls and audit.get("trace_complete") is True:
                continue
            # Retain observed calls and an unknown receipt for an incomplete native trace.
        audits = saved_audits(directory / "sandbox-scopes")
        if audits:
            rows = list(audit_records(audits))
        elif gateway.exists():
            rows = read(gateway)["records"]
        else:
            meter.record(
                execution_id + ":external-agent",
                CallContext(
                    run_id=archive.run_id,
                    purpose="worker_usage",
                    stage=stage,
                    attempt_id=receipt["attempt_id"],
                    snapshot_id=receipt["parent_snapshot"],
                    scope_id=execution_id,
                ),
                None,
                provider=receipt["backend"],
                model=receipt["model"],
                complete=False,
                automatic=True,
                granularity="aggregate",
                call_count=None,
                scope_id=execution_id,
                metering="none",
            )
            continue
        for index, row in enumerate(rows):
            raw = row.get("usage") or {}
            meter.record(
                execution_id + f":gateway:{index}",
                CallContext(
                    run_id=archive.run_id,
                    purpose="worker_usage",
                    stage=stage,
                    attempt_id=receipt["attempt_id"],
                    snapshot_id=receipt["parent_snapshot"],
                    scope_id=execution_id,
                ),
                dict(
                    input_tokens=raw.get("prompt_tokens"),
                    output_tokens=raw.get("completion_tokens"),
                ),
                provider=receipt["backend"],
                model=row.get("model", receipt["model"]),
                metering="gateway",
                complete=row.get("usage") is not None,
                call_count=None if row.get("audit_missing") else 1,
                scope_id=execution_id,
            )
    for path in sorted(executor.directory.glob("*/usage-starts/*.json")):
        if path.parent.parent.name in active_tokens:
            continue
        if (path.parent.parent / "usage" / path.name).exists():
            continue
        receipt = read(path)
        meter.record(
            receipt["call_id"],
            CallContext(**receipt["context"]),
            None,
            provider=receipt["provider"],
            model=receipt["model"],
            complete=False,
            automatic=True,
            granularity="aggregate",
            call_count=None,
            scope_id=receipt["context"].get("scope_id"),
            metering=receipt.get("metering", "external"),
        )
    for path in sorted(executor.directory.glob("*/usage/*.json")):
        if path.parent.parent.name in active_tokens:
            continue
        fact = read(path)
        recorder(fact)
        meter.restore([fact])
