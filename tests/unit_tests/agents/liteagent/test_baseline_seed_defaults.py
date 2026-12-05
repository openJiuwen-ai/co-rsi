# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Default LiteAgent seed resource selection."""

import yaml

from corsi.agents.liteagent import materialize_benchmark


def test_default_seed_does_not_enable_tools(tmp_path):
    source = materialize_benchmark(tmp_path / "default")
    assert not yaml.safe_load((source / "agent.yaml").read_text())["tools"]
