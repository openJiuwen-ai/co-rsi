# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""A revised optimizer gets a gateway without changing the Target's process env."""

import os
from types import SimpleNamespace

import pytest

from corsi.run.broker_environment import connection, hotfix_environment


def test_revised_worker_gateway_is_component_local(tmp_path, monkeypatch):
    from corsi.run.experiment import plan_experiment
    from corsi.substrate.sandbox import local_broker

    config = plan_experiment("builtin:searchqa/searchqa.yaml", tmp_path / "input")["recipe"]
    worker = config["worker"]
    worker["client"]["config"]["api_key_env"] = "NEW_OPTIMIZER_API_KEY"
    monkeypatch.setenv("NEW_OPTIMIZER_API_KEY", "replacement-secret")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://host.docker.internal:8080/v1")
    monkeypatch.setenv("WORKER_MODEL_NAME", "optimizer-model")
    monkeypatch.delenv("CORSI_BROKER_URL", raising=False)
    monkeypatch.delenv("CORSI_BROKER_SECRET_FILE", raising=False)
    monkeypatch.setenv("MODEL_NAME", "target-model")
    monkeypatch.setenv("OPENAI_API_KEY", "target-secret")
    calls = []

    def prepare(images, capabilities, policy, **kwargs):
        calls.append(policy)
        assert policy["gateways"]["optimizer-model"]["llm"]["api_key"] == "replacement-secret"
        assert kwargs["offline"] is True
        url = "http://original-target-broker" if len(calls) == 1 else "http://optimizer-broker"
        return url, tmp_path / "auth", {"identity": "new", "url": url}

    monkeypatch.setattr(local_broker, "prepare", prepare)
    kernel = SimpleNamespace(
        archive=SimpleNamespace(directory=tmp_path),
        cancelled=lambda: False,
        operators=config["orchestrator"]["operators"],
        round_configuration=SimpleNamespace(components={"optimize": 2}, worker=lambda role: worker),
    )
    with connection(config, tmp_path, offline=True, cancelled=lambda: False):
        environment = hotfix_environment(kernel, "optimize")
        assert environment["CORSI_BROKER_URL"] == "http://optimizer-broker"
        assert os.environ["CORSI_BROKER_URL"] == "http://original-target-broker"
        assert hotfix_environment(kernel, "diagnose") is None
        assert hotfix_environment(kernel, "optimize") == environment
        assert len(calls) == 2
    assert "CORSI_BROKER_URL" not in os.environ
    assert "replacement-secret" not in (tmp_path / "hotfix/brokers/optimize-2.json").read_text()


@pytest.mark.parametrize("invalid_health", [False, True])
def test_revised_worker_uses_external_broker_and_checks_budget(tmp_path, monkeypatch, invalid_health):
    from corsi.run import broker_environment as brokers
    from corsi.run.experiment import plan_experiment
    from corsi.substrate.sandbox import local_broker

    config = plan_experiment("builtin:searchqa/searchqa.yaml", tmp_path / "input")["recipe"]
    worker = config["worker"]
    monkeypatch.setenv("WORKER_MODEL_NAME", "optimizer-model")
    monkeypatch.setenv("CORSI_BROKER_URL", "http://external-broker")
    monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(tmp_path / "external-auth"))
    selected = list(
        brokers.requirements(
            dict(
                orchestrator=dict(operators={"optimize": config["orchestrator"]["operators"]["optimize"]}),
                worker=worker,
                loop=dict(max_attempts=1),
            )
        )
    )
    health = (
        {}
        if invalid_health
        else dict(
            gateway_max_calls={"optimizer-model": 10000},
            transport=brokers.TRANSPORT,
            capabilities=sorted(brokers.required_capabilities(selected)),
        )
    )
    monkeypatch.setattr(brokers, "external_client", lambda: SimpleNamespace(health=lambda: health))

    def forbidden(*args, **kwargs):
        pytest.fail("External Broker must not start a local Broker")

    monkeypatch.setattr(local_broker, "prepare", forbidden)
    kernel = SimpleNamespace(
        archive=SimpleNamespace(directory=tmp_path),
        cancelled=lambda: False,
        operators=config["orchestrator"]["operators"],
        round_configuration=SimpleNamespace(components={"optimize": 2}, worker=lambda role: worker),
    )
    if invalid_health:
        with pytest.raises(ValueError, match="call budgets"):
            hotfix_environment(kernel, "optimize")
    else:
        assert hotfix_environment(kernel, "optimize") is None
    assert os.environ["CORSI_BROKER_URL"] == "http://external-broker"
    assert not (tmp_path / "hotfix/brokers/optimize-2.json").exists()


def test_revised_worker_rejects_pinned_local_broker_with_external_environment(tmp_path, monkeypatch):
    from corsi.run.experiment import plan_experiment
    from corsi.substrate.storage._archive_storage import durable_publish, encode_json

    config = plan_experiment("builtin:searchqa/searchqa.yaml", tmp_path / "input")["recipe"]
    root = tmp_path / "hotfix/brokers"
    root.mkdir(parents=True)
    durable_publish(root / "optimize-2.json", encode_json(dict(identity="pinned-local")))
    monkeypatch.setenv("CORSI_BROKER_URL", "http://external-broker")
    monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(tmp_path / "external-auth"))
    kernel = SimpleNamespace(
        archive=SimpleNamespace(directory=tmp_path),
        cancelled=lambda: False,
        operators=config["orchestrator"]["operators"],
        round_configuration=SimpleNamespace(components={"optimize": 2}, worker=lambda role: config["worker"]),
        hotfix_environments={("optimize", 2): {"CORSI_BROKER_URL": "cached-local"}},
    )
    with pytest.raises(ValueError, match="recorded local Broker"):
        hotfix_environment(kernel, "optimize")
