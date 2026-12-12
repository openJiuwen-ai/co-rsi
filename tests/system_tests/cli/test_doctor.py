# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Active doctor process and component checks through the public CLI."""

import json

import pytest
import yaml

from corsi.cli import main
from tests.support.recipe import make_config

pytestmark = pytest.mark.replay_e2e


def configuration(tmp_path):
    config = make_config(tmp_path)
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(config))
    return path


def test_components_real_process_and_no_business_output(tmp_path, capsys):
    path = configuration(tmp_path)
    output = tmp_path / "run"
    assert (
        main(
            [
                "doctor",
                "--recipe",
                str(path),
                "--components",
                "--run-dir",
                str(output),
                "--format",
                "json",
            ]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert any(c["id"] == "process.scope" and c["mode"] == "active" and c["status"] == "pass" for c in result["checks"])
    assert any(c["id"] == "config.components" and c["status"] == "pass" for c in result["checks"])
    assert not output.exists()
