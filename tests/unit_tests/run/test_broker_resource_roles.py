# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resource limits and role admission through the configured Broker entry."""

import pytest

from corsi.run.broker_environment import gateway_policy
from corsi.substrate.evaluation.evaluator import _billing_receipt
from corsi.substrate.metering.llm_meter import CallContext, UsageMeter
from corsi.substrate.sandbox.audit import role_totals, role_usage
from corsi.substrate.sandbox.options import deployment_resources, docker_resources, effective_resources
from corsi.views.usage import explain


def environment(monkeypatch):
    for key, value in (("MODEL_NAME", "same"), ("OPENAI_API_KEY", "test"), ("OPENAI_BASE_URL", "http://fixture.invalid/v1")):
        monkeypatch.setenv(key, value)


def test_deployment_limits_reject_before_docker_and_omit_legacy_cpu(monkeypatch):
    for name in ("MAX_MEMORY_MIB", "MAX_PIDS", "MAX_CPUS"):
        monkeypatch.delenv(f"CORSI_BROKER_{name}", raising=False)
    assert docker_resources(effective_resources({}, deployment_resources())) == {
        "Memory": 2048 * 1024**2,
        "PidsLimit": 512,
    }
    for key, value in (("MAX_MEMORY_MIB", "100"), ("MAX_PIDS", "20"), ("MAX_CPUS", "0.75")):
        monkeypatch.setenv(f"CORSI_BROKER_{key}", value)
    limits = deployment_resources()
    assert docker_resources(effective_resources({}, limits)) == {
        "Memory": 100 * 1024**2,
        "PidsLimit": 20,
        "NanoCpus": 750_000_000,
    }
    with pytest.raises(ValueError, match="memory_mib=101 exceeds Broker limit 100"):
        effective_resources({"memory_mib": 101}, limits)
    with pytest.raises(ValueError, match="cpus=1 exceeds Broker limit 0.75"):
        effective_resources({"cpus": 1}, limits)


def test_named_binding_separates_same_model_and_merges_role_declarations(monkeypatch):
    environment(monkeypatch)
    default = dict(backend="liteagent", max_turns=2)
    named = dict(default, model_roles={"reviewer": dict(reasoning_effort="high")})
    assert gateway_policy([(named, None), (default, None)]) == gateway_policy([(default, None), (named, None)])
    bindings = gateway_policy(
        [
            (dict(default, gateway_binding="proposer", reasoning_effort="low"), None),
            (dict(default, gateway_binding="researcher", reasoning_effort="high"), None),
        ]
    )["gateways"]
    assert [value["llm"]["model_name"] for value in bindings.values()] == ["same", "same"]
    assert [value["llm"]["reasoning_effort"] for value in bindings.values()] == ["low", "high"]
    with pytest.raises(ValueError, match="Conflicting model policy"):
        gateway_policy([(named, None), (dict(default, model_roles={"reviewer": dict(reasoning_effort="low")}), None)])


def test_unknown_role_usage_is_persisted_without_double_counting_or_displaying_zero():
    roles = role_usage(
        [
            dict(model_role="reviewer", usage=None),
            dict(model_role="writer", usage=dict(prompt_tokens=4, completion_tokens=2)),
        ]
    )
    assert roles["reviewer"]["input_tokens"] is None
    assert not _billing_receipt({"role_usage": {"reviewer": {}}})[1]
    facts = []
    meter = UsageMeter("run", facts.append)
    meter.record(
        "call",
        CallContext("run", "worker_usage", "optimize"),
        role_totals(roles),
        provider="test",
        model="same",
        complete=False,
        role_usage=roles,
        granularity="aggregate",
        call_count=2,
    )
    usage = meter.summary()
    assert usage["known_tokens"] == 6 and usage["incomplete_usage"] == 1
    rows = explain(usage, facts, None)["model_roles"]
    assert rows[0]["role"] == "reviewer" and rows[0]["input_tokens"] is None
    assert rows[1]["role"] == "writer" and rows[1]["output_tokens"] == 2


def test_local_named_role_resolves_only_host_admitted_upstream(monkeypatch):
    import json

    environment(monkeypatch)
    options = dict(
        backend="liteagent",
        max_turns=2,
        model_roles={"reviewer": {"upstream": "review", "temperature": 0.35}},
    )
    monkeypatch.setenv(
        "CORSI_BROKER_ROLE_UPSTREAMS",
        json.dumps(
            {
                "review": dict(
                    model_env="REVIEW_MODEL",
                    base_url_env="REVIEW_URL",
                    api_key_env="REVIEW_KEY",
                )
            }
        ),
    )
    for key, value in (
        ("REVIEW_MODEL", "alternate-model"),
        ("REVIEW_URL", "http://review.invalid/v1"),
        ("REVIEW_KEY", "test"),
    ):
        monkeypatch.setenv(key, value)
    gateway = gateway_policy([(options, None)])["gateways"]["same"]
    assert gateway["llm"]["model_name"] == "same"
    assert gateway["role_upstreams"]["review"]["model_name"] == "alternate-model"
    assert gateway["model_roles"]["reviewer"] == {"upstream": "review", "temperature": 0.35}
    monkeypatch.setenv("CORSI_BROKER_ROLE_UPSTREAMS", "{}")
    with pytest.raises(ValueError, match="does not admit.*review"):
        gateway_policy([(options, None)])


def test_artifact_limits_accept_integer_products(monkeypatch):
    from corsi.substrate.sandbox.options import broker_options, deployment_artifact_limit
    from corsi.substrate.yaml_config import load_configuration

    monkeypatch.setenv("CORSI_BROKER_MAX_ARTIFACT_BYTES", "256 * 1024 * 1024")
    assert deployment_artifact_limit() == 256 * 1024**2
    config = load_configuration("execution_artifacts: {}\nmax_artifact_bytes: 128 * 1024 * 1024\n")
    options = broker_options(config)
    assert options["max_artifact_bytes"] == 128 * 1024**2
    with pytest.raises(ValueError):
        broker_options({"execution_artifacts": {}, "max_artifact_bytes": "2 ** 20"})
