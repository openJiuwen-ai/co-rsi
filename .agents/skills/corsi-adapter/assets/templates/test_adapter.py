# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise these template assets through public preparation/evaluation."""

import socket
from pathlib import Path

import pytest
import yaml


def test_offline_public_contract(tmp_path, monkeypatch):
    def deny_network(*args, **kwargs):
        raise AssertionError("Template attempted a network request")

    monkeypatch.setattr(socket, "create_connection", deny_network)
    guard = tmp_path / "network-guard"
    guard.mkdir()
    marker = guard / "attempted"
    (guard / "sitecustomize.py").write_text(
        "import socket\nfrom pathlib import Path\n"
        "def deny(*args, **kwargs):\n"
        f"    Path({str(marker)!r}).write_text('network attempted')\n"
        "    raise RuntimeError('Offline template forbids network')\n"
        "socket.socket.connect = deny\nsocket.create_connection = deny\n"
    )
    monkeypatch.syspath_prepend(str(guard))
    from corsi.kernel.assembly import create_run
    from corsi.kernel.recipe import normalize_recipe

    template = Path(__file__).parent
    monkeypatch.syspath_prepend(str(template))
    seed = tmp_path / "seed"
    seed.mkdir()
    (seed / "answer.txt").write_text("42")
    config = yaml.safe_load((template / "recipe_min.yaml").read_text())
    recipe = normalize_recipe(config, base_dir=tmp_path)
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        result = run.run()
        assert result["reason"] == "attempt_limit"
        report = run.evaluate(run.root_id, "train", evaluation_id="template-train")
        assert report["complete"]
    assert not marker.exists()


def test_invalid_config_and_permissions(tmp_path):
    from target_min import MinimalTarget

    from corsi.contracts.models import ScopeSpec
    from corsi.substrate.configuration import ConfigurationError
    from corsi.substrate.storage.scope_guard import ScopeGuard

    with pytest.raises(ConfigurationError):
        MinimalTarget.normalize_config({"unexpected": True}, base_dir=tmp_path)
    from corsi.kernel.recipe import RecipeError, normalize_recipe

    config = yaml.safe_load((Path(__file__).parent / "recipe_min.yaml").read_text())
    config["orchestrator"]["operators"].pop("gate")
    with pytest.raises(RecipeError):
        normalize_recipe(config, base_dir=tmp_path)
    with pytest.raises(TimeoutError):
        MinimalTarget(tmp_path).execute("unused", None, timeout=0)

    guard = ScopeGuard(ScopeSpec(("answer.txt",), no_access_globs=("private/**",)))
    assert guard.resolve("private/answer.json").value == "no_access"
    assert guard.resolve("outside.txt").value == "hidden"
    config = yaml.safe_load((Path(__file__).parent / "recipe_min.yaml").read_text())
    config["worker"] = None
    config["loop"]["max_attempts"] = 1
    with pytest.raises(RecipeError, match="capabilities"):
        normalize_recipe(config, base_dir=tmp_path)
