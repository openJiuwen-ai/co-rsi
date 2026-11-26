# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run-scoped observed usage, idempotent persistence and soft budgets."""

import copy
import hashlib
import json
import logging
import math
import threading
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal

from corsi.substrate.metering.pricing import PriceCatalog


@dataclass(frozen=True)
class CallContext:
    run_id: str
    purpose: str
    stage: str
    attempt_id: str | None = None
    evaluation_id: str | None = None
    snapshot_id: str | None = None
    task_id: str | None = None
    scope_id: str | None = None

    def __post_init__(self):
        if not self.run_id or self.purpose not in (
            "worker_usage",
            "target_usage",
            "grading_usage",
            "experience",
        ):
            raise ValueError("Invalid usage context")


class BudgetExhausted(RuntimeError):
    """A scheduling stop, not a retryable infrastructure failure."""


class MeterPersistenceError(RuntimeError):
    """The original fact remains pending; model results belong to the caller."""


def normalize_usage(
    raw: dict | None,
    *,
    input_includes_cache=True,
    output_includes_reasoning=True,
    absent_cache_is_zero=False,
) -> dict:
    raw = copy.deepcopy(raw or {})
    if not isinstance(raw, dict):
        raw = {"invalid_usage_type": type(raw).__name__}
    from corsi.substrate.storage._archive_storage import redact

    raw = redact(raw, ())
    raw = {
        key: str(value) if isinstance(value, float) and not math.isfinite(value) else value
        for key, value in raw.items()
    }
    diagnostics = []

    def count(key, default=None):
        value = raw.get(key, default)
        if value is None:
            return None
        if type(value) is not int or value < 0:
            diagnostics.append(f"Invalid {key}")
            return None
        return value

    cache_default = 0 if absent_cache_is_zero else None
    read = count("cache_read_tokens", cache_default)
    write = count("cache_write_tokens", cache_default)
    incoming, outgoing = count("input_tokens"), count("output_tokens")
    reasoning = count("reasoning_tokens")
    ordinary = incoming
    if input_includes_cache:
        ordinary = incoming - read - write if None not in (incoming, read, write) else None
        if ordinary is not None and ordinary < 0:
            diagnostics.append("Cache categories exceed input")
            ordinary = None
    else:
        incoming = sum(v for v in (ordinary, read, write) if v is not None)
        if None in (ordinary, read, write):
            diagnostics.append("Incomplete input categories")
    if not output_includes_reasoning:
        outgoing = sum(v for v in (outgoing, reasoning) if v is not None)
        if None in (count("output_tokens"), reasoning):
            diagnostics.append("Incomplete output categories")
    return dict(
        input_tokens=incoming,
        output_tokens=outgoing,
        ordinary_input=ordinary,
        cache_read=read,
        cache_write=write,
        reasoning_tokens=reasoning,
        known_tokens=sum(v for v in (incoming, outgoing) if v is not None),
        complete=incoming is not None and outgoing is not None and not diagnostics,
        diagnostics=diagnostics,
        raw=raw,
    )


def estimate_cost(usage: dict, provider: str, model: str, prices: PriceCatalog) -> dict:
    price = prices.get((provider, model))
    if price is None:
        return dict(amount=None, complete=False, provider=provider, model=model)
    if "tiers" in price:
        incoming = usage["input_tokens"]
        selected = next(
            (
                tier
                for tier in price["tiers"]
                if incoming is not None
                and (tier["up_to_input_tokens"] is None or incoming <= tier["up_to_input_tokens"])
            ),
            None,
        )
        if selected is None:
            return dict(
                amount=None,
                complete=False,
                provider=provider,
                model=model,
                reason="Input length outside verified pricing range",
                basis=copy.deepcopy(price),
            )
        price = dict(price, **selected)
    fields = ("ordinary_input", "cache_read", "cache_write", "output_tokens")
    known = sum(
        (
            Decimal(usage[k]) * Decimal(price[k])
            for k in fields
            if usage[k] is not None and price[k] is not None
        ),
        Decimal(0),
    ) / Decimal(1_000_000)
    return dict(
        amount=str(known),
        complete=usage["complete"]
        and all(usage[k] == 0 or (usage[k] is not None and price[k] is not None) for k in fields),
        provider=provider,
        model=model,
        basis=copy.deepcopy(price),
        categories={k: usage[k] for k in fields},
        currency=price["currency"],
    )


class UsageMeter:
    def __init__(
        self,
        run_id,
        save,
        *,
        price_file=None,
        token_limit=None,
        cost_limit=None,
        currency="USD",
        cost_basis="estimate",
        cost_limit_ignored_reason=None,
    ):
        if token_limit is not None and (type(token_limit) is not int or token_limit < 0):
            raise ValueError("Invalid token limit")
        if cost_basis not in ("estimate", "provider"):
            raise ValueError("Invalid cost basis")
        self.cost_limit = Decimal(str(cost_limit)) if cost_limit is not None else None
        if self.cost_limit is not None and (not self.cost_limit.is_finite() or self.cost_limit < 0):
            raise ValueError("Invalid cost limit")
        self.cost_limit_ignored_reason = cost_limit_ignored_reason
        if cost_limit is not None and cost_limit_ignored_reason:
            logging.getLogger(__name__).warning("cost_limit_ignored: %s", cost_limit_ignored_reason)
        self.run_id, self.save = run_id, save
        self.prices = PriceCatalog(price_file)
        self.token_limit, self.currency, self.cost_basis = token_limit, currency, cost_basis
        self._facts, self._pending = {}, {}
        self._lock = threading.RLock()

    def check_budget(self):
        with self._lock:
            if self._pending:
                raise MeterPersistenceError("Pending usage must be persisted before new work")
            summary = self.summary()
            if (self.token_limit is not None and summary["known_tokens"] >= self.token_limit) or (
                self.cost_limit is not None
                and not self.cost_limit_ignored_reason
                and Decimal(summary["complete_cost"]) >= self.cost_limit
                and (summary["complete_cost_records"] > 0 or not self._facts)
            ):
                raise BudgetExhausted("Observed run budget exhausted")

    def record(
        self,
        call_id: str,
        context: CallContext,
        token_usage: dict | None,
        *,
        provider: str,
        model: str,
        elapsed=None,
        complete=True,
        scope_id=None,
        granularity="detail",
        call_count=1,
        provider_cost=None,
        normalization=None,
        automatic=False,
        metering="external",
    ):
        if context.run_id != self.run_id or not call_id:
            raise ValueError("Usage identity does not belong to this run")
        if granularity not in ("detail", "aggregate"):
            raise ValueError("Invalid usage granularity")
        if call_count is not None and (type(call_count) is not int or call_count < 0):
            raise ValueError("Invalid call count")
        if metering not in ("gateway", "external", "none"):
            raise ValueError("Invalid metering declaration")
        if metering == "none":
            token_usage, provider_cost, call_count = None, None, None
            normalization = {}
        usage = normalize_usage(token_usage, **(normalization or {}))
        usage["complete"] = usage["complete"] and complete
        if provider_cost is not None:
            try:
                amount = Decimal(str(provider_cost["amount"]))
                if not amount.is_finite() or amount < 0 or not provider_cost.get("currency"):
                    raise ValueError("Invalid provider cost")
                provider_cost = dict(provider_cost, amount=str(amount))
            except (KeyError, ValueError, TypeError, ArithmeticError):
                usage["diagnostics"].append("Invalid provider cost")
                provider_cost = None
        fact = dict(
            call_id=call_id,
            metering=metering,
            context=asdict(context),
            usage=usage,
            provider=provider,
            model=model,
            elapsed=elapsed,
            granularity=granularity,
            scope_id=scope_id,
            call_count=call_count,
            estimate=estimate_cost(usage, provider, model, self.prices),
            provider_cost=copy.deepcopy(provider_cost),
            visibility="Model request; SDK internal retries may be unobservable",
        )
        with self._lock:
            old = self._facts.get(call_id) or self._pending.get(call_id)
            if old is not None:
                if old != fact:
                    raise ValueError("Conflicting usage for the same call id")
                return copy.deepcopy(old)
            if metering == "none":
                logging.getLogger(__name__).warning(
                    "unmetered: call %s has no metering source", call_id
                )
            elif not usage["complete"]:
                logging.getLogger(__name__).warning(
                    "usage_unknown: call %s has incomplete usage", call_id
                )
            self._pending[call_id] = fact
            self.retry_pending()
        return copy.deepcopy(fact)

    def retry_pending(self):
        with self._lock:
            for call_id, fact in list(self._pending.items()):
                try:
                    self.save(copy.deepcopy(fact))
                except Exception as exc:
                    raise MeterPersistenceError(
                        "Usage save failed; retry the original fact"
                    ) from exc
                self._facts[call_id] = fact
                del self._pending[call_id]

    def restore(self, facts):
        """Rebuild budget state without repricing or emitting new facts."""
        from corsi.compatibility import record as canonical

        facts = [canonical(fact) for fact in facts]
        with self._lock:
            for fact in facts:
                if fact["context"]["run_id"] != self.run_id:
                    raise ValueError("Cross-run usage")
                old = self._facts.get(fact["call_id"])
                if old is not None and old != fact:
                    raise ValueError("Conflicting restored usage")
                self._facts[fact["call_id"]] = copy.deepcopy(fact)

    def summary(self, *, purpose=None, snapshot_id=None):
        with self._lock:
            facts = list(self._facts.values())

            def scope(fact):
                return (
                    fact["scope_id"],
                    fact["context"]["purpose"],
                    fact["context"]["evaluation_id"],
                    fact["context"]["snapshot_id"],
                    fact["context"]["task_id"],
                )

            detailed = {
                scope(f)
                for f in facts
                if f["granularity"] == "detail" and f["scope_id"] is not None
            }
            facts = [
                f for f in facts if not (f["granularity"] == "aggregate" and scope(f) in detailed)
            ]
            facts = [
                f
                for f in facts
                if (purpose is None or f["context"]["purpose"] == purpose)
                and (snapshot_id is None or f["context"]["snapshot_id"] == snapshot_id)
            ]
            cost, complete_cost, missing_cost, complete_cost_records = Decimal(0), Decimal(0), 0, 0
            for fact in facts:
                value = fact[self.cost_basis if self.cost_basis == "estimate" else "provider_cost"]
                if (
                    value is None
                    or value.get("currency") != self.currency
                    or value.get("amount") is None
                ):
                    missing_cost += 1
                else:
                    cost += Decimal(value["amount"])
                    missing_cost += not value.get("complete", True)
                    if value.get("complete", True):
                        complete_cost += Decimal(value["amount"])
                        complete_cost_records += 1
            return dict(
                known_tokens=sum(f["usage"]["known_tokens"] for f in facts),
                incomplete_usage=sum(not f["usage"]["complete"] for f in facts),
                unmetered=sum(f.get("metering") == "none" for f in facts),
                known_calls=sum(f["call_count"] or 0 for f in facts),
                unknown_call_counts=sum(f["call_count"] is None for f in facts),
                known_cost=str(cost),
                complete_cost=str(complete_cost),
                complete_cost_records=complete_cost_records,
                incomplete_cost=missing_cost,
                currency=self.currency,
                cost_basis=self.cost_basis,
                configured_cost_limit=str(self.cost_limit) if self.cost_limit is not None else None,
                effective_cost_limit=str(self.cost_limit)
                if self.cost_limit is not None and not self.cost_limit_ignored_reason
                else None,
                cost_limit_ignored=self.cost_limit is not None
                and bool(self.cost_limit_ignored_reason),
                cost_unavailable=bool(self.cost_limit_ignored_reason) or missing_cost > 0,
                cost_limit_ignored_reason=self.cost_limit_ignored_reason,
            )


class UsageRecorder:
    """S_04 durable immutable artifacts; replay does not reprice or recount."""

    def __init__(self, archive):
        self.archive = archive
        self._events = {}

    def __call__(self, fact):
        identity = (fact["context"]["run_id"], fact["call_id"])
        digest = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        artifact = self.archive.write_json_artifact(f"usage/{digest}.json", fact)
        event = self._events.setdefault(
            digest,
            dict(
                record_id=f"usage:{digest}",
                run_id=fact["context"]["run_id"],
                occurred_at=datetime.now(UTC).isoformat(),
                kind="usage_recorded",
                artifacts=[artifact],
            ),
        )
        existing = self.archive.get(event["record_id"])
        if existing is not None:
            if existing["event"]["artifacts"] != [artifact]:
                raise ValueError("Conflicting recorded usage artifact")
            return
        scope = fact.get("scope_id") or fact["context"].get("scope_id")
        if scope:
            from corsi.substrate.storage._archive_storage import read_regular

            request_path = (
                "executions/" + hashlib.sha256(scope.encode()).hexdigest() + "/request.json"
            )
            if (self.archive.directory / request_path).exists():
                request = json.loads(read_regular(self.archive.directory, request_path))
                if request.get("execution_id") != scope:
                    raise ValueError("Usage scope differs from execution request")
                for field in ("call_id", "execution_id", "trace_id", "span_id", "parent_span_id"):
                    if request.get("event_context", {}).get(field):
                        event[field] = request["event_context"][field]
            event["metadata"] = dict(model_call_id=fact["call_id"])
        from corsi.substrate.storage.run_events import for_archive

        for_archive(self.archive).append_fact(event)

    def facts(self):
        from corsi.compatibility import record as canonical
        from corsi.substrate.storage._archive_storage import read_regular

        return [
            canonical(json.loads(read_regular(self.archive.directory, artifact["path"])))
            for record in self.archive.query(kind="usage_recorded")
            for artifact in record["event"]["artifacts"]
        ]
