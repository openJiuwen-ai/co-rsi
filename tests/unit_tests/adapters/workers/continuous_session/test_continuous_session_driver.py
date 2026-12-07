# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explicit native-session extension contract has no benchmark assumptions."""

import sys

import pytest

from corsi.adapters.workers.continuous_session.drivers.base import DriverCapabilities, SessionDriver
from corsi.adapters.workers.continuous_session.drivers.registry import (
    BUILTIN_DRIVERS,
    driver_sources,
    resolve_driver,
)
from corsi.adapters.workers.continuous_session.manager import SessionManager


@pytest.fixture
def extension(tmp_path, monkeypatch):
    path = tmp_path / "continuous_session_test_extension.py"
    path.write_text("""from pathlib import Path
from corsi.adapters.workers.continuous_session.drivers.base import DriverCapabilities, SessionDriver
from corsi.adapters.workers.continuous_session.manager import write_json
class FakeDriver(SessionDriver):
    backend = "fake-agent"
    capabilities = DriverCapabilities(True, False, False, True)
    def normalize_config(self, config):
        if config:
            raise ValueError("No settings are accepted")
        return {}
    def run_turn(self, turn, workspace, prompt_file, state_dir):
        session = turn.get("previous_session_id") or "same-native-session"
        receipt = {key: turn[key] for key in ("schema", "scope_id", "binding", "backend", "attempt_id", "sequence")}
        write_json(Path(turn["receipt_path"]), dict(receipt, status="completed", dispatched=True,
                   safe_to_resume=True, native_session_id=session))
        return {"native_session_id": session}
""")
    monkeypatch.syspath_prepend(str(tmp_path))
    yield {"module": path.stem, "name": "FakeDriver"}, path
    sys.modules.pop(path.stem, None)


def test_only_jiuwen_is_built_in_and_other_backends_never_fall_back():
    assert set(BUILTIN_DRIVERS) == {"jiuwenswarm"}
    assert BUILTIN_DRIVERS["jiuwenswarm"] == {
        "module": "adapters.workers.continuous_session.drivers.jiuwenswarm",
        "name": "JiuwenSwarmSessionDriver",
    }
    for backend in ("codex", "claude", "pi", "command"):
        with pytest.raises(ValueError, match="No session adapter is enabled"):
            resolve_driver(backend)


def test_extension_can_resume_two_turns_without_core_backend_branch(tmp_path, extension):
    spec, path = extension
    driver, resolved = resolve_driver("fake-agent", spec)
    assert resolved == spec and isinstance(driver, SessionDriver)
    assert driver.normalize_config({}) == {}
    driver.capabilities.validate_policy("best_effort")
    manager = SessionManager(
        str(tmp_path / "session"),
        scope_id="0123456789abcdef",
        binding="a" * 64,
        backend="fake-agent",
    )
    sessions = []
    for i in range(2):
        with manager.turn(attempt_id=f"attempt-{i}", parent_snapshot=str(i) * 64) as lease:
            result = driver.run_turn(lease.turn, tmp_path, tmp_path / "TASK.md", tmp_path)
            sessions.append(result["native_session_id"])
            lease.validate_delivery()
    assert sessions == ["same-native-session", "same-native-session"]
    assert driver_sources(driver) == (path.resolve(),)


@pytest.mark.parametrize(
    "spec",
    [
        {"module": "x"},
        {"module": "../x", "name": "Driver"},
        {"module": "pathlib", "name": "Path"},
        {"module": "os", "name": "path"},
    ],
)
def test_invalid_extension_contract_is_rejected(spec):
    with pytest.raises(ValueError):
        resolve_driver("fake-agent", spec)


def test_extension_backend_cannot_impersonate_another(extension):
    spec, _ = extension
    with pytest.raises(ValueError, match="backend or capabilities"):
        resolve_driver("another-agent", spec)


@pytest.mark.parametrize("backend", ["", "Fake Agent", "../../driver", None])
def test_invalid_backend_is_rejected(backend):
    with pytest.raises(ValueError, match="backend name"):
        resolve_driver(backend)


def test_runtime_dependency_sources_are_checked(tmp_path, extension):
    spec, path = extension
    driver, _ = resolve_driver("fake-agent", spec)
    extra = tmp_path / "runtime.txt"
    extra.write_text("frozen implementation")

    def implementation_files():
        return (extra,)

    driver.implementation_files = implementation_files
    assert set(driver_sources(driver)) == {path.resolve(), extra.resolve()}
    extra.unlink()
    with pytest.raises(ValueError, match="implementation file is missing"):
        driver_sources(driver)


@pytest.mark.parametrize(
    "capabilities,policy,error",
    [
        (DriverCapabilities(False, True, True, True), "best_effort", "cannot resume"),
        (DriverCapabilities(True, True, True, False), "best_effort", "cannot isolate"),
        (DriverCapabilities(True, False, True, True), "full_required", "full uncompressed"),
        (DriverCapabilities(True, True, False, True), "full_required", "full uncompressed"),
        (DriverCapabilities(True, True, True, True), "invented", "Unknown history"),
    ],
)
def test_unsupported_history_policy_is_rejected_before_dispatch(capabilities, policy, error):
    with pytest.raises(ValueError, match=error):
        capabilities.validate_policy(policy)


def test_full_history_requires_both_observability_and_compaction_control():
    DriverCapabilities(True, True, True, True).validate_policy("full_required")


@pytest.mark.usefixtures("local_component_checks")
def test_shipped_recipe_fragment_resolves_jiuwen_without_dispatch(recipe_config, tmp_path):
    from corsi.kernel.recipe import normalize_recipe
    from tests.unit_tests.adapters.workers.continuous_session.session_inputs import recipe_with_continuous_session

    config = recipe_with_continuous_session(recipe_config, tmp_path)
    recipe = normalize_recipe(config, base_dir=tmp_path)
    binding = recipe.config["orchestrator"]["operators"]["optimize"]
    implementation = recipe.implementations["orchestrator.operators.optimize"]
    assert binding["module"] == "library.common.operators.optimize.continuous_session_mutator"
    assert binding["name"] == "ContinuousSessionMutator"
    assert implementation["retry_safe"] is False
    assert binding["config"]["session"]["backend"] == "jiuwenswarm"
    assert not (tmp_path / "conversation").exists()
    assert not (tmp_path / "model.jsonl").exists()


def test_relocated_jiuwen_driver_loads_frozen_binding(tmp_path):
    from library.common.operators.optimize.continuous_session_mutator import (
        normalize_session,
    )

    driver, current = resolve_driver("jiuwenswarm")
    previous = dict(current, module="corsi." + current["module"])
    old, _ = resolve_driver("jiuwenswarm", previous)
    assert type(old) is type(driver)
    # Frozen by the built-in driver at 9acbe2d6.
    frozen = "f54de572270d36b816966059b6cf0f252db2999893b3c56db8f0831d32fd7822"
    archived = dict(
        directory=str(tmp_path), scope_id="archive-scope-0001", backend="jiuwenswarm",
        model="fixture", input_fingerprint="a" * 64, adapter=previous, bundle_digest=frozen,
        driver=dict(
            source_dir=str(tmp_path), core_source_dir=str(tmp_path),
            api_key_env="TEST_KEY", base_url_env="TEST_URL",
        ),
    )
    restored = normalize_session(archived, base_dir=None)
    assert restored["adapter"] == previous
    assert restored["bundle_digest"] == frozen
    with pytest.raises(ValueError, match="implementation changed"):
        normalize_session(dict(archived, bundle_digest="0" * 64), base_dir=None)


def test_container_session_sends_driver_name_supported_by_old_images(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from urllib.parse import urlsplit

    from corsi.adapters.workers.continuous_session import container

    current = BUILTIN_DRIVERS["jiuwenswarm"]
    instance = container.ContainerSession(
        dict(directory=str(tmp_path), model="fixture", driver={}, adapter=current,
             history_policy="best_effort"),
        dict(timeout=10, max_product_bytes=100),
    )
    instance.checkpoint_root.mkdir()
    state = tmp_path / "state"
    state.mkdir()
    lease = SimpleNamespace(
        state={},
        turn=dict(previous_session_id=None, binding="frozen", attempt_id="attempt-0"),
    )
    context = SimpleNamespace(record=object(), config={"run_id": "run"})
    monkeypatch.setenv("CORSI_EXECUTION_ID", "execution")
    monkeypatch.setattr(container, "client_from_environment",
                        lambda: SimpleNamespace(url=urlsplit("http://localhost")))
    instance.prepare_session(lease, state, context)

    payload = json.loads((state / "broker-session.json").read_bytes())
    assert payload["adapter"] == dict(current, module="corsi." + current["module"])
    assert instance.session["adapter"] == current
