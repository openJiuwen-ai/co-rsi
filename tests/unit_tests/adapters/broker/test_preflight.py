# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Jiuwen transport capabilities and gateway receipts stay separate from native options."""


def test_jiuwen_broker_preflight_needs_model_reference_without_local_docker_or_provider_key(
    monkeypatch,
):
    from corsi.doctor import environment_checks

    monkeypatch.setenv("MODEL_NAME", "fixture-model")
    monkeypatch.delenv("JIUWEN_TEST_KEY_UNSET", raising=False)
    monkeypatch.delenv("JIUWEN_TEST_URL_UNSET", raising=False)
    monkeypatch.setattr("corsi.doctor.shutil.which", lambda name: None)
    config = dict(
        target=dict(
            adapter=dict(
                module="corsi.adapters.targets.harness.legacy",
                name="SnapshotHarness",
                config=dict(
                    backend="jiuwenswarm",
                    container_image="fixture:jiuwen",
                    model_env="MODEL_NAME",
                    api_key_env="JIUWEN_TEST_KEY_UNSET",
                    base_url_env="JIUWEN_TEST_URL_UNSET",
                ),
            )
        ),
        loop=dict(max_attempts=0),
    )
    checks = {item["id"]: item for item in environment_checks(config, include_host=False)}
    assert checks["model.credentials"]["status"] == "pass"
    assert checks["model.credentials"]["evidence"] == {"MODEL_NAME": True}
    assert checks["container.runtime"]["status"] == "warn"
    assert "Broker" in checks["container.runtime"]["reason"]
