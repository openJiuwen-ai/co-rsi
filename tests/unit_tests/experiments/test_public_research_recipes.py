# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""All published research definitions round trip without external fragments."""

import yaml
from corsi.run.experiment import load_experiment
from tests.support.paths import PROJECT


ROOT = PROJECT / "experiments"


def test_public_research_recipes_load_and_freeze_without_references(tmp_path):
    assert not list(ROOT.glob("*/*/*.yaml"))
    frozen_path = tmp_path / "frozen.yaml"
    for path in sorted(ROOT.glob("*/*.yaml")):
        resolved = load_experiment(path)
        assert resolved["schema_version"] == 3
        assert [source["path"] for source in resolved["sources"]] == [str(path)], path
        frozen_path.write_text(yaml.safe_dump(resolved["config"]))
        assert load_experiment(frozen_path)["sha256"] == resolved["sha256"], path
