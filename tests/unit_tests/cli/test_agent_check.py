# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Model-free agent check through the public CLI."""

import json

from corsi.agents.assets import asset
from corsi.cli import main


def test_model_free_check_reports_packaged_framework_version(monkeypatch, capsys):
    from corsi.agents import environment

    expected = environment.tomllib.loads(asset("framework-project").read_text())["project"][
        "dependencies"
    ][0].split("==")[1]
    monkeypatch.setattr(environment.importlib.metadata, "version", lambda _: expected)

    code = main(["agent", "check", "--format", "json"])

    result = json.loads(capsys.readouterr().out)
    assert result["model_calls"] == 0
    assert result["framework_openjiuwen"]["expected"] == expected
    assert code == (0 if result["ready"] else 1)
