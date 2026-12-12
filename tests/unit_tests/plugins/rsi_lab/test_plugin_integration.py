# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Installation isolation and upgrade invariants at the Jiuwen plugin boundary."""

import importlib.util
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

from tests.support.paths import PROJECT


def test_api_and_chat_tools_share_only_their_own_installed_core(tmp_path, monkeypatch):
    monkeypatch.setitem(
        sys.modules,
        "openjiuwen.core.foundation.tool",
        SimpleNamespace(Tool=object, ToolCard=object),
    )
    tools = PROJECT / "apps/rsi_lab/tools"
    cores = []

    def load(stem, installation, directory):
        spec = importlib.util.spec_from_file_location(installation + stem, directory / f"{stem}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    for installation in ("first", "second"):
        directory = tmp_path / installation
        directory.mkdir()
        for name in (
            "rsi_lab_api",
            "rsi_lab_core",
            "rsi_lab_records",
            "rsi_lab_game",
            "rsi_lab_run_tool",
            "rsi_lab_monitor_tool",
            "rsi_lab_catalog_tool",
        ):
            shutil.copyfile(tools / f"{name}.py", directory / f"{name}.py")
        api = load("rsi_lab_api", installation, directory)
        core = api.load_core()
        assert Path(core.__file__).resolve().parent == directory.resolve()
        assert api.load_core() is core
        for stem in ("rsi_lab_run_tool", "rsi_lab_monitor_tool", "rsi_lab_catalog_tool"):
            assert load(stem, installation, directory)._core() is core
        cores.append(core)
    assert cores[0] is not cores[1]


def test_upgrade_preserves_instance_settings_and_is_repeatable(tmp_path):
    spec = importlib.util.spec_from_file_location("rsi_deploy_test", PROJECT / "plugins/rsi-lab/deploy.py")
    deploy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(deploy)
    source = tmp_path / "release"
    source.mkdir()
    for relative in deploy.REQUIRED_FILES:
        path = source / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("release", encoding="utf-8")
    (source / "manifest.json").write_text('{"id":"rsi-lab"}')
    (source / "extension.yaml").write_text("id: rsi-lab\n")
    (source / "config.yaml").write_text('platform_root: ""\n')
    destination = tmp_path / "application_plugins/rsi-lab"
    assert deploy.install(destination, source=source)["status"] == "installed"
    settings = "enabled: false\nplatform_root: /my/platform\n"
    (destination / "config.yaml").write_text(settings)
    (source / "extension.py").write_text("updated release")
    updated = deploy.install(destination, source=source, upgrade=True)
    assert updated["status"] == "updated" and updated["backup"]
    assert (destination / "config.yaml").read_text() == settings
    assert (destination / "extension.py").read_text() == "updated release"
    assert deploy.install(destination, source=source, upgrade=True)["status"] == "unchanged"
