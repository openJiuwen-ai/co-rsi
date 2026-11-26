# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for cannbench product."""


def inputs(tmp_path):
    dataset = tmp_path / "dataset"
    task = dataset / "tasks/level1/exp"
    task.mkdir(parents=True)
    for name, body in {
        "proto.yaml": "operator:\n  name: Exp\n",
        "desc.md": "# Exp",
        "cases.yaml": "cases: []",
        "cases.csv": "case_id\n1",
        "golden.py": "private_reference = 42",
    }.items():
        (task / name).write_text(body, encoding="utf-8")
    source = tmp_path / "source"
    (source / "cann_bench").mkdir(parents=True)
    for name, body in {
        "build.sh": "#!/bin/sh\nexit 0\n",
        "setup.py": "# build package\n",
        "cann_bench/__init__.py": "VALUE = 1\n",
    }.items():
        (source / name).write_text(body, encoding="utf-8")
    rsi = tmp_path / "rsi"
    (rsi / "src").mkdir(parents=True)
    (rsi / "src/cannforge.ts").write_text("// fixture")
    return dataset, source, rsi
