# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prompt experiment recipe inputs shared by assembly and GEPA ST."""

from dataclasses import replace

import yaml

from corsi.agents.registry import HARNESSES
from tests.unit_tests.run.experiment_configurations import configuration, write_single_config


def write_prompt_method_config(tmp_path, monkeypatch, method, benchmark):
    monkeypatch.setitem(
        HARNESSES,
        "liteagent",
        replace(
            HARNESSES["liteagent"],
            instruction_file="prompts/alternate.md",
            resources="tests.support.liteagent_search:materialize_alternate",
        ),
    )
    search = (
        dict(num_epochs=1, reflection_minibatch_size=2)
        if method == "gepa"
        else (
            dict(num_epochs=1, batch_size=2, max_reflection_rounds=3, eval_steps=1)
            if method == "ace"
            else dict(candidate_count=2)
        )
    )
    config = tmp_path / "method.yaml"
    config.write_text(
        yaml.safe_dump(
            configuration(
                benchmark=benchmark,
                method=method,
                mode="evolution",
                harness="liteagent",
                dataset="sampled",
                overrides=dict(
                    benchmark=dict(config=dict(counts=dict(train=2, val=1, test=1))),
                    evolution=dict(modules=dict(instruction=["prompts/alternate.md"])),
                    orchestrator=dict(config=search),
                    **({"loop": {"max_attempts": 1}} if method == "opro" else {}),
                    agent=dict(
                        target=dict(max_turns=1, max_tokens=256),
                        worker=dict(execution="process", container_image=None,
                                    max_tokens=4096, upstream_stream=True),
                    ),
                ),
            )
        )
    )
    if method == "gepa":
        from importlib.resources import files

        template = yaml.safe_load(files("library").joinpath("algorithms/gepa/recipe.yaml").read_text())
        template["orchestrator"]["config"].update(max_metric_calls=7, reflection_minibatch_size=2)
        (tmp_path / "gepa.yaml").write_text(yaml.safe_dump(template))
        document = yaml.safe_load(config.read_text())
        document["orchestrator"].pop("config", None)
        document["recipe"] = "gepa.yaml"
        config.write_text(yaml.safe_dump(document))
    if method == "ace":
        # Use an explicit template while migrating, then remove it and move
        # the authored document to a directory containing just that YAML.
        from importlib.resources import files

        template_path = tmp_path / "ace-template.yaml"
        template_path.write_bytes(files("library").joinpath("algorithms/ace/recipe.yaml").read_bytes())
        document = yaml.safe_load(config.read_text())
        document["recipe"] = template_path.name
        write_single_config(config, document)
        template_path.unlink()
        standalone = tmp_path / "standalone"
        standalone.mkdir()
        config = config.rename(standalone / config.name)
        assert list(standalone.iterdir()) == [config]
    else:
        write_single_config(config, yaml.safe_load(config.read_text()))
    return config
