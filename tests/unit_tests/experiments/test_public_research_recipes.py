# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""All published research definitions round trip without external fragments."""

import json

import yaml

from corsi.agents.jiuwenswarm import source
from corsi.agents.jiuwenswarm.source import build
from corsi.run.experiment import load_experiment, plan_experiment
from tests.support.paths import PROJECT

ROOT = PROJECT / "experiments"


def test_public_research_recipes_load_and_freeze_without_references(tmp_path, monkeypatch):
    monkeypatch.setattr(source, "load_environment", lambda _: {"files_sha256": "fixture"})
    monkeypatch.setattr(build, "baseline_files", lambda *_: {path: {} for path in source.declared_behavior_sources()})
    assert not list(ROOT.glob("*/*/*.yaml"))
    frozen_path = tmp_path / "frozen.yaml"
    for path in sorted(ROOT.glob("*/*.yaml")):
        content = None
        if path.name == "jiuwenswarm-hotpotqa-subtrees-ahe.yaml":
            config = yaml.safe_load(path.read_text())
            benchmark = config["benchmark"]["config"]
            for split, count in benchmark["counts"].items():
                source_file = tmp_path / f"{split}.jsonl"
                records = [
                    dict(
                        id=f"{split}-{index}",
                        question=f"What is {split} {index}?",
                        answer="example",
                        context=[["Title", ["Example supporting text."]]],
                    )
                    for index in range(count)
                ]
                source_file.write_text("".join(json.dumps(row) + "\n" for row in records))
                benchmark["splits"][split] = str(source_file)
            content = yaml.safe_dump(config).encode()
        resolved = load_experiment(path, content=content)
        assert resolved["schema_version"] == 3
        assert [source["path"] for source in resolved["sources"]] == [str(path)], path
        frozen_path.write_text(yaml.safe_dump(resolved["config"]))
        assert load_experiment(frozen_path)["sha256"] == resolved["sha256"], path


def test_formal_swebench_recipes_share_test_conditions_and_source_seed():
    recipes = ROOT / "swebench"
    baseline, component, paired, source_baseline, control, source_paired = (
        yaml.safe_load((recipes / f"jiuwenswarm-{name}.yaml").read_text())
        for name in (
            "baseline",
            "component",
            "trace-comparison",
            "source-baseline",
            "ahe-control-formal",
            "dsh-ahe-formal",
        )
    )
    assert baseline["benchmark"]["config"]["counts"]["test"] == 24
    evaluation = baseline["evaluation"]
    assert evaluation["recovery"]["max_retries"] == 3
    assert evaluation["total_timeout"] > baseline["benchmark"]["config"]["counts"]["test"] * (
        evaluation["execution_timeout"] + evaluation["grading_timeout"]
    )
    for recipe in (component, paired, source_baseline, control, source_paired):
        assert recipe["benchmark"] == baseline["benchmark"]
        assert recipe["evaluation"] == baseline["evaluation"]
    for recipe in (control, source_paired):
        assert source_baseline["agent"] == {key: value for key, value in recipe["agent"].items() if key != "worker"}
        for key in ("system_prompt", "artifact_stores", "broker"):
            assert source_baseline[key] == recipe[key]
    assert source_baseline["mode"] == "baseline"
    assert source_baseline["loop"]["max_attempts"] == 0
    assert source_baseline["orchestrator"]["use"] == "evaluation"


def test_dsh_baseline_evaluates_the_formal_held_out_test(tmp_path):
    recipes = ROOT / "swebench"
    path = recipes / "dsh-baseline.yaml"
    baseline = yaml.safe_load(path.read_text())
    assert baseline["mode"] == "baseline"
    assert baseline["loop"]["max_attempts"] == 0
    assert baseline["orchestrator"]["use"] == "evaluation"
    assert baseline["benchmark"]["config"]["counts"] == {"train": 0, "val": 0, "test": 24}
    instances = baseline["benchmark"]["config"]["instances"]
    assert instances["train"] == instances["val"] == []
    for name in ("jiuwenswarm-trace-comparison.yaml", "jiuwenswarm-dsh-ahe-formal.yaml"):
        paired = yaml.safe_load((recipes / name).read_text())
        reference = paired["trace_reference"]
        assert baseline["agent"] == {"backend": "dsh", "target": reference["target"]}
        assert baseline["system_prompt"] == reference["system_prompt"]
        assert baseline["evaluation"] == paired["evaluation"]
        assert baseline["broker"] == paired["broker"]
        assert instances["test"] == paired["benchmark"]["config"]["instances"]["test"]
        assert baseline["benchmark"]["use"] == paired["benchmark"]["use"]
        for key in ("source", "seed"):
            assert baseline["benchmark"]["config"][key] == paired["benchmark"]["config"][key]

    dataset = plan_experiment(path, tmp_path / "input")["data_plan"]
    assert dataset["kind"] == "swebench_lite"
    assert dataset["cache_key"] == "b0dde1093fe417d83b7184254edf8199c1f0dff5"
    assert set(dataset["files"]) == {"test.parquet"}
    parquet = dataset["files"]["test.parquet"]
    assert parquet["sha256"] == "438e281d80587aa7be470896ce410557002fde02d2ceee3e099331d308f62dd3"


def test_formal_swebench_component_recipes_schedule_three_full_train_rounds():
    for name in ("jiuwenswarm-component.yaml", "jiuwenswarm-trace-comparison.yaml"):
        config = load_experiment(ROOT / "swebench" / name)["config"]
        assert config["loop"]["max_attempts"] == 3
        assert config["training"] == {"batch_size": 24, "num_epochs": 3}
        assert config["benchmark"]["config"]["counts"]["train"] == config["training"]["batch_size"]
        assert config["orchestrator"]["operators"]["rollout"]["config"] == dict(
            config["training"],
            seed=config["benchmark"]["config"]["seed"],
        )
