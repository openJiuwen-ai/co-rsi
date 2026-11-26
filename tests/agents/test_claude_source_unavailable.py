# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source requests are rejected through public entry points before side effects."""

import socket
import subprocess
import urllib.request

import pytest
import yaml

from corsi.agents.claude import SOURCE_UNAVAILABLE
from corsi.cli import main
from corsi.run.experiment import load_experiment


@pytest.mark.parametrize("entry", ["setup", "prepare", "fixed-with-source"])
def test_claude_source_is_rejected_before_preparation(tmp_path, monkeypatch, capsys, entry):
    destination = tmp_path / "unreachable"

    def unexpected(*args, **kwargs):
        pytest.fail("An unavailable Claude source request attempted network or process execution")

    if entry != "setup":
        config = load_experiment("builtin:hello_world/claude.yaml")["config"]
        if entry == "prepare":
            config["agent"]["backend"] = "claude-source"
        else:
            config["agent"]["target"]["source_environment"] = str(tmp_path / "source")
        path = tmp_path / "experiment.yaml"
        path.write_text(yaml.safe_dump(config))
        args = ["prepare", "--config", str(path), "--output", str(destination)]
    else:
        args = ["agent", "setup", "--backend", "claude-source", "--directory", str(destination)]
    monkeypatch.setattr(subprocess, "Popen", unexpected)
    monkeypatch.setattr(socket, "create_connection", unexpected)
    monkeypatch.setattr(urllib.request, "urlopen", unexpected)
    assert main([*args, "--format", "json"]) == 2
    result = capsys.readouterr()
    assert SOURCE_UNAVAILABLE in result.out + result.err
    assert not destination.exists()
