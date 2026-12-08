# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Preflight for the live DSH reference used by paired SWE-bench runs."""

import yaml

from corsi.run.swebench_reference import broker_readiness, child_config
from corsi.substrate.sandbox.client import BrokerClient
from corsi.substrate.sandbox.payload import TRANSPORT
from tests.support.paths import PROJECT


def test_reference_preflight_checks_the_dsh_broker(monkeypatch, tmp_path):
    config = yaml.safe_load((PROJECT / "experiments/swebench/jiuwenswarm-trace-comparison-smoke.yaml").read_text())
    config["trace_reference"].update(
        broker_url_env="CORSI_DSH_BROKER_URL",
        broker_secret_file_env="CORSI_DSH_BROKER_SECRET_FILE",
    )
    monkeypatch.delenv("CORSI_DSH_BROKER_URL", raising=False)
    monkeypatch.delenv("CORSI_DSH_BROKER_SECRET_FILE", raising=False)
    monkeypatch.setenv("CORSI_BROKER_URL", "http://jiuwen.invalid")

    (missing,) = broker_readiness(config)
    assert missing["id"] == "broker.dsh_reference"
    assert missing["status"] == "fail"
    assert "CORSI_DSH_BROKER_URL" in missing["remediation"]

    secret = tmp_path / "auth"
    secret.write_text("a" * 32, encoding="utf-8")
    monkeypatch.setenv("CORSI_DSH_BROKER_URL", "http://dsh.invalid")
    monkeypatch.setenv("CORSI_DSH_BROKER_SECRET_FILE", str(secret))
    monkeypatch.setenv("MODEL_NAME", "model")
    capabilities = ["physical_max_calls"]

    def health(client):
        assert client.url.hostname == "dsh.invalid"
        return dict(transport=TRANSPORT, capabilities=capabilities, gateway_max_calls={"model": 24})

    monkeypatch.setattr(BrokerClient, "health", health)
    (unavailable,) = broker_readiness(config)
    assert unavailable["status"] == "fail"
    assert "transport capabilities" in unavailable["remediation"]
    capabilities.append("messages_sse")
    (ready,) = broker_readiness(config)
    assert ready["status"] == "pass"

    config["trace_reference"] = {"archive_env": "CORSI_SWEBENCH_PAIRED_ARCHIVE"}
    assert broker_readiness(config) == []


def test_reference_uses_its_own_gateway_and_inherits_workspace_cache(monkeypatch):
    config = yaml.safe_load((PROJECT / "experiments/swebench/jiuwenswarm-dsh-ahe-smoke.yaml").read_text())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fixture")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://host.docker.internal:8080/anthropic")
    monkeypatch.setenv("MODEL_NAME", "fixture")
    monkeypatch.setenv("CORSI_BROKER_URL", "http://primary.invalid")
    assert broker_readiness(config)[0]["status"] == "pass"
    child = child_config(config)
    assert child["broker"] == {"max_calls": 24}
    assert child["artifact_stores"] == {
        "CORSI_SWEBENCH_WORKSPACE_ARTIFACTS": {"dataset_cache": "workspaces"},
    }
    assert child["agent"]["target"]["api_key_env"] == "ANTHROPIC_API_KEY"
