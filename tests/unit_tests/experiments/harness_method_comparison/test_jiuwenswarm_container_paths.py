# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Keep published Linux container paths absolute in authored study configurations."""

import yaml

from tests.support.paths import PROJECT

STUDY = PROJECT / "examples/searchqa_harness/variants/jiuwenswarm-sampled"


def test_published_linux_container_paths_remain_absolute_after_migration():
    paths = sorted(STUDY.glob("jiuwenswarm-*.yaml"))
    assert paths
    for path in paths:
        authored = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert authored["schema_version"] == 3
        agent = authored["agent"]
        if agent["backend"] == "jiuwenswarm-source":
            assert agent["target"]["source_environment"] == "/opt/corsi-backends/jiuwenswarm-source/source"
        else:
            assert agent["backend"] == "jiuwenswarm"
            assert agent["environment"] == "/opt/corsi-backends/jiuwenswarm"
