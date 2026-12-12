# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""User-owned QA inputs and isolated model credentials for test experiments."""

import json

import yaml

from tests.unit_tests.run.experiment_profiles import write_experiment_profile


def make_config(tmp_path, name, scoring, splits, *, ensure_ascii=True):
    path = write_experiment_profile(tmp_path / "experiment.yaml", "searchqa")
    config = yaml.safe_load(path.read_text())
    config.update(
        orchestrator=dict(use="evaluation", config={}, operators={}),
        training=None,
    )
    config["loop"]["max_attempts"] = 0
    config["loop"]["scheduling"] = dict(quotas=dict(search=dict(frontier=1), compute=dict(slots=1)))
    config["benchmark"] = dict(
        use=name,
        config=dict(source="local", splits={split: f"{split}.jsonl" for split in splits}),
    )
    if name == "searchqa":
        config["benchmark"]["variant"] = scoring.replace("_", "-")
    for split, rows in splits.items():
        (tmp_path / f"{split}.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=ensure_ascii) + "\n" for row in rows),
            encoding="utf-8",
        )
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def configure_provider(monkeypatch, model, tmp_path):
    env = tmp_path / "model.env"
    env.touch()
    monkeypatch.setenv("CORSI_MODEL_ENV_FILE", str(env))
    for key, value in (
        ("OPENAI_API_KEY", model["api_key"]),
        ("OPENAI_BASE_URL", model["base_url"]),
        ("MODEL_NAME", model["model_name"]),
        ("WORKER_MODEL_NAME", model["model_name"]),
    ):
        monkeypatch.setenv(key, value)
