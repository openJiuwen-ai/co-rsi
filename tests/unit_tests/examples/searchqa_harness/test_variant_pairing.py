# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Official SearchQA variants share their baseline conditions after relocation."""

import pytest

from corsi.run.experiment import load_experiment
from tests.support.paths import PROJECT


@pytest.mark.parametrize(
    ("group", "baseline", "prefix", "suffix", "methods"),
    [
        ("liteagent-full", "variants/liteagent-full/liteagent-searchqa-baseline-full.yaml",
         "liteagent", "-full", ("baseline", "ace", "ahe", "gepa", "opro")),
        ("liteagent-sampled", "searchqa.yaml", "liteagent", "", ("ace", "ahe", "gepa", "opro")),
        ("jiuwenswarm-sampled", "variants/jiuwenswarm-sampled/jiuwenswarm-searchqa-baseline.yaml",
         "jiuwenswarm", "", ("baseline", "component", "component-prompt", "ace", "ahe", "gepa", "opro")),
    ],
)
def test_official_variants_preserve_baseline_and_config_identity(
    group, baseline, prefix, suffix, methods, tmp_path,
):
    control = load_experiment(f"builtin:searchqa/{baseline}")["config"]
    for method in methods:
        name = f"{prefix}-searchqa-{method}{suffix}.yaml"
        relative = f"variants/{group}/{name}"
        path = PROJECT / "examples/searchqa_harness" / relative
        resolved = load_experiment(f"builtin:searchqa/{relative}")
        assert resolved == load_experiment(path)
        before = tmp_path / name
        before.write_bytes(path.read_bytes())
        copied = load_experiment(before)
        assert resolved["sha256"] == copied["sha256"]
        assert resolved["sources"][0]["sha256"] == copied["sources"][0]["sha256"]
        config = resolved["config"]
        for field in ("benchmark", "evaluation", "system_prompt"):
            assert config[field] == control[field]
        for field in ("backend", "target", "resources", "environment"):
            assert config["agent"].get(field) == control["agent"].get(field)
        if group == "liteagent-full":
            assert config["agent"]["components"] == control["agent"]["components"]
