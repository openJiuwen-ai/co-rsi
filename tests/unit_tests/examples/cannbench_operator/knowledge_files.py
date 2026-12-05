# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepared knowledge fixture for the CANNBench artifact task."""
import json


def resources(root):
    root.mkdir()
    (root / "skills/ascendc-perf-optimize").mkdir(parents=True)
    (root / "skills/ascendc-perf-optimize/SKILL.md").write_text("# Performance models")
    (root / "ROUTING.md").write_text("# Read performance skill, then relevant API cards")
    (root / "kb").mkdir()
    (root / "kb/arch-950.md").write_text("# Hardware reference")
    (root / "knowledge-catalog.json").write_text(
        json.dumps(
            [{"path": "skills/ascendc-perf-optimize/SKILL.md", "title": "Performance models"}]
        )
    )
    (root / "manifest.json").write_text(json.dumps(dict(target="Ascend950DT", backend="Ascend C")))
    return root



