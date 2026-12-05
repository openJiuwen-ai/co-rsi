# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Load the RSI Lab plugin under a test-specific module name."""

import hashlib
import importlib.util
import json
import os
import shutil
import sys

import pytest

from tests.support.paths import PROJECT

PLUGIN = PROJECT / "plugins/rsi-lab"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def lab(tmp_path, monkeypatch):
    api = load("lab_api_test", PLUGIN / "tools/rsi_lab_api.py")
    module_name = f"{api.CORE_MODULE_NAME}_{hashlib.sha256(os.fsencode(tmp_path)).hexdigest()}"
    monkeypatch.setattr(api, "CORE_MODULE_NAME", module_name)
    core = api.load_core()
    for part in ("src/corsi", "examples", "library"):
        (tmp_path / part).mkdir(parents=True)
    monkeypatch.setattr(core, "_container_index", lambda root: {})
    monkeypatch.setattr(core, "_docker_bin", lambda: None)
    try:
        yield api, core, tmp_path
    finally:
        sys.modules.pop(module_name, None)


def write_json_fixture(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def external(tmp_path, monkeypatch):
    tools = PROJECT / "plugins/rsi-lab/tools"
    spec = importlib.util.spec_from_file_location("external_run_api", tools / "rsi_lab_api.py")
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    core = api.load_core()
    core._PROCESSES.clear()
    core._PIPELINES.clear()
    core._STOPPING.clear()
    core._CONTAINER_CACHE.clear()
    core._OVERVIEW_CACHE.clear()
    root = tmp_path / "platform"
    for part in ("src/corsi", "examples", "library"):
        (root / part).mkdir(parents=True)
    source = tmp_path / "archive"
    (source / "runtime").mkdir(parents=True)
    identity = dict(run_id="external-run", config=dict(loop=dict(max_attempts=7)))
    data = json.dumps(identity).encode()
    relative = "runtime/" + hashlib.sha256(b"recipe:identity").hexdigest() + ".json"
    (source / relative).write_bytes(data)
    event = dict(
        run_id="external-run",
        record_id="identity",
        kind="runtime_recorded",
        occurred_at="2026-11-23T08:00:00+00:00",
        metadata=dict(key="recipe:identity"),
        artifacts=[dict(path=relative, sha256=hashlib.sha256(data).hexdigest())],
    )
    (source / "archive.jsonl").write_text(json.dumps(dict(sequence=1, event=event)) + "\n")
    containers = {
        "a" * 64: dict(
            Id="a" * 64,
            Name="/outside-lab",
            State=dict(Running=True, Status="running"),
            Config=dict(Image="offline-image", Cmd=["sleep", "600"]),
            Mounts=[],
        )
    }
    inspected_names = []

    def inspect(names):
        inspected_names.append(list(names))
        return [
            item
            for item in containers.values()
            if item["Id"] in names or item["Name"].lstrip("/") in names
        ]

    def copy(descriptor, target):
        shutil.copytree(source, target, dirs_exist_ok=True)
        return dict(success=True)

    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")
    monkeypatch.setattr(core, "_inspect_controlled", inspect)
    monkeypatch.setattr(core, "_copy_container_run", copy)
    monkeypatch.setattr(core, "list_containers", lambda **kwargs: [])
    monkeypatch.setattr(core, "_volume_descriptors", lambda *args: [])

    def call(route="/api/adopt", method="POST", **values):
        return api.dispatch(method, route, body=dict(root=str(root), **values))

    return core, root, source, containers, inspected_names, call
