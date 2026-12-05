# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Installation behavior at the Jiuwen application-plugin boundary."""

import asyncio
import importlib.util
import shutil
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

from tests.support.paths import PROJECT


def test_catalog_and_docker_batches_read_in_parallel(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "rsi_parallel_test", PROJECT / "plugins/rsi-lab/tools/rsi_lab_api.py"
    )
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    core = api.load_core()
    barrier = threading.Barrier(3)

    def read(value):
        def reader(root):
            barrier.wait(timeout=5)
            return value

        return reader

    monkeypatch.setattr(core, "list_experiments", read([{"path": "example.yaml"}]))
    monkeypatch.setattr(core, "list_artifact_templates", read(([], [])))
    monkeypatch.setattr(core, "platform_health", read({"ok": True}))
    for name in (
        "list_scenarios",
        "list_operators",
        "list_recipes",
        "list_method_templates",
        "list_recent_templates",
    ):
        monkeypatch.setattr(core, name, lambda root: [])
    catalog = core.build_catalog(tmp_path)
    assert catalog["experiments"] == [{"path": "example.yaml"}]
    assert catalog["health"] == {"ok": True}
    barrier = threading.Barrier(2)
    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")

    def inspect(batch):
        barrier.wait(timeout=5)
        return [dict(Name="/" + batch[0], Id=batch[0], State=dict(Running=True))]

    monkeypatch.setattr(core, "_inspect_controlled", inspect)
    states, errors = core._inspect_listing([str(index) for index in range(65)])
    assert states == {"0": {"Running": True}, "64": {"Running": True}} and not errors


def test_light_bootstrap_does_not_wait_for_catalog_or_docker(tmp_path, monkeypatch):
    for part in ("examples", "src/corsi", "library"):
        (tmp_path / part).mkdir(parents=True)
    spec = importlib.util.spec_from_file_location(
        "rsi_bootstrap_test", PROJECT / "plugins/rsi-lab/tools/rsi_lab_api.py"
    )
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    core = api.load_core()

    def expensive(*args):
        raise AssertionError("Initial connection must not scan templates or Docker")

    monkeypatch.setattr(core, "build_catalog", expensive)
    monkeypatch.setattr(core, "platform_health", expensive)
    result = api.dispatch("GET", "/api/bootstrap", query=dict(root=str(tmp_path), light="1"))
    assert result["success"] and result["catalog_pending"]
    assert result["platform_root"] == str(tmp_path.resolve())
    assert "settings" in result and "agent_backends" in result


def test_api_and_chat_tools_share_only_their_own_installed_core(tmp_path, monkeypatch):
    monkeypatch.setitem(
        sys.modules,
        "openjiuwen.core.foundation.tool",
        SimpleNamespace(Tool=object, ToolCard=object),
    )
    tools = PROJECT / "plugins/rsi-lab/tools"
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
    spec = importlib.util.spec_from_file_location(
        "rsi_deploy_test", PROJECT / "plugins/rsi-lab/deploy.py"
    )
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


def test_host_dispatch_binds_native_services_only_for_native_post(monkeypatch):
    monkeypatch.setenv("CO_RSI_ROOT", str(PROJECT))
    sdk = SimpleNamespace(ApplicationPluginExtension=object, FrontendContribution=object)
    monkeypatch.setitem(sys.modules, "jiuwenswarm.extensions.sdk", sdk)
    plugin_dir = PROJECT / "plugins/rsi-lab"
    spec = importlib.util.spec_from_file_location("rsi_host_test", plugin_dir / "extension.py")
    extension = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(extension)
    monkeypatch.setattr(
        extension.RsiLabApplicationPlugin,
        "_get_extension_dir",
        lambda self: plugin_dir,
        raising=False,
    )
    handlers, replies, requested_clients, identified_sockets = {}, {}, [], []
    socket = SimpleNamespace(scope={"server": ("127.0.0.1", 19041)})
    client = object()

    class Channel:
        @staticmethod
        def register_method(name, handler, *, local_only):
            assert local_only
            handlers[name] = handler

        @staticmethod
        def connection_user_id(ws):
            assert ws is socket
            identified_sockets.append(ws)
            return "alice"

        async def send_response(self, ws, req_id, *, ok, payload):
            assert ws is socket and ok
            replies[req_id] = payload

    def require_client():
        requested_clients.append(client)
        return client

    async def run():
        plugin = (
            await extension.register_extensions(
                SimpleNamespace(register_application_plugin=lambda _: None)
            )
        )[0]
        plugin.bind_web_channel(Channel(), SimpleNamespace(require_agent_client=require_client))
        http = handlers["plugin.rsi_lab.http"]
        api = plugin._load_api()
        assistant = api._plugin_module("rsi_lab_experiment_assistant")
        received = []

        def plan(core, launcher, root, prompt, port, job, revision):
            received.append((launcher, root, prompt, port))
            return {"success": True}

        monkeypatch.setattr(assistant, "plan_experiment", plan)
        request = {
            "method": "POST",
            "path": "/api/experiment-assistant",
            "body": {"action": "plan", "prompt": "prepare this experiment"},
        }
        await http(socket, "ordinary", {"method": "GET", "path": "/api/meta"}, None)
        assert replies["ordinary"]["success"] and not requested_clients
        await http(socket, "plan", request, None)
        assert replies["plan"] == {"success": True}
        assert len(received) == 1
        launcher, root, prompt, port = received[0]
        assert callable(launcher)
        assert (root, prompt, port) == (PROJECT, "prepare this experiment", 19041)
        assert requested_clients == [client]

        plugin.bind_web_channel(Channel(), None)
        await http(socket, "unbound", request, None)
        assert replies["unbound"]["code"] == "RSI_LAB_UNAVAILABLE"
        assert "服务尚未绑定" in replies["unbound"]["error"]
        assert len(received) == 1 and requested_clients == [client]
        assert identified_sockets == [socket]

    asyncio.run(run())
