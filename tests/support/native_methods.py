# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Local transport substitute; production method assembly and Runner stay real."""

from corsi.adapters.shared.native_options import native_options
from corsi.agents.registry import harness, resolve
from tests.support.resource_evolution import LocalTarget, SyntheticBenchmark


class LocalMethodBenchmark(SyntheticBenchmark):
    """Tiny generated protocol fixtures, independent of production fixed pools."""

    def validate(self, config):
        if any(type(n) is not int or n < 1 for n in config["counts"].values()):
            raise ValueError("Synthetic method fixtures require positive splits")

    def data_plan(self, config, *, cancelled=lambda: False):
        # SyntheticBenchmark.prepare generates members from counts, not the local files.
        return dict(benchmark="synthetic", cache_key="synthetic", files={})


def materialize_alternate(destination, **options):
    import yaml

    from corsi.agents.miniagent import materialize_benchmark

    root = materialize_benchmark(destination, **options)
    (root / "prompts/system.md").rename(root / "prompts/alternate.md")
    config = yaml.safe_load((root / "agent.yaml").read_text())
    config["prompts"]["system"] = "prompts/alternate.md"
    (root / "agent.yaml").write_text(yaml.safe_dump(config))
    return root


class LocalMethodTarget(LocalTarget):
    def _adapter(self, llm, timeout):
        options = native_options(self.config)
        for key in (
            "container_image",
            "model_only_network",
            "trusted_model_gateway",
            "upstream_stream",
            "max_calls",
        ):
            options.pop(key, None)
        return resolve(harness("miniagent").task)(llm, **options)
