# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explicit native-session extension contract has no benchmark assumptions."""

import sys

import pytest

from corsi.adapters.workers.continuous_session.driver import DriverCapabilities, SessionDriver
from corsi.adapters.workers.continuous_session.manager import SessionManager
from corsi.adapters.workers.continuous_session.registry import (
    builtin_driver,
    driver_sources,
    resolve_driver,
)


@pytest.fixture
def extension(tmp_path, monkeypatch):
    path = tmp_path / "continuous_session_test_extension.py"
    path.write_text("""from pathlib import Path
from corsi.adapters.workers.continuous_session.driver import DriverCapabilities, SessionDriver
from corsi.adapters.workers.continuous_session.manager import TURN_IDENTITY, write_json
class FakeDriver(SessionDriver):
    backend = "fake-agent"
    capabilities = DriverCapabilities(True, False, False, True)
    def normalize_config(self, config):
        if config:
            raise ValueError("No settings are accepted")
        return {}
    def run_turn(self, turn, workspace, prompt_file, state_dir):
        session = turn.get("previous_session_id") or "same-native-session"
        receipt = {key: turn[key] for key in TURN_IDENTITY}
        write_json(Path(turn["receipt_path"]), dict(receipt, status="completed", dispatched=True,
                   safe_to_resume=True, native_session_id=session))
        return {"native_session_id": session}
""")
    monkeypatch.syspath_prepend(str(tmp_path))
    yield {"module": path.stem, "name": "FakeDriver"}, path
    sys.modules.pop(path.stem, None)


def test_only_jiuwen_is_built_in_and_other_backends_never_fall_back():
    assert builtin_driver("jiuwenswarm") == {
        "module": "adapters.workers.jiuwenswarm.session",
        "name": "JiuwenSwarmSessionDriver",
    }
    for backend in ("codex", "claude", "pi", "dsh", "liteagent", "command"):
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
    assert binding["module"] == "library.common.operators.optimize.agentic_mutator"
    assert binding["name"] == "AgenticMutator"
    assert implementation["retry_safe"] is False
    assert binding["config"]["session"]["backend"] == "jiuwenswarm"
    assert not (tmp_path / "conversation").exists()
    assert not (tmp_path / "model.jsonl").exists()


@pytest.mark.parametrize(
    ("module_prefix", "frozen"),
    [
        ("corsi.", "f54de572270d36b816966059b6cf0f252db2999893b3c56db8f0831d32fd7822"),
        ("", "5f2ea218e01b003921f03e15624410fb6c8a43b908e5cdcd99a00fcbc956ceab"),
        ("corsi.", "b6482f9dc3f532bc05c408116fd341547c9634eb0d3eeadf3fbb056bd8eb7d17"),
        ("", "0f49831602b64bd09b036f2d4fa2b45c7bac9f9836b90d8a37f597bf9a40d4e0"),
        ("", "7bc00ce3e12204a3093143807248e1ebdd5e12ef7744be1ce69dc9e4ffb16a25"),
        ("corsi.", "7bc00ce3e12204a3093143807248e1ebdd5e12ef7744be1ce69dc9e4ffb16a25"),
        ("", "604c6656a0d7d8fd2774a97a92511a905adccf4bbfde38d7718d44670f4715a2"),
        ("corsi.", "604c6656a0d7d8fd2774a97a92511a905adccf4bbfde38d7718d44670f4715a2"),
        ("", "8cb1e5bf18444c3a2f05d047526958cb44183373dfcc11b1b861e2b27de3cea8"),
        ("corsi.", "8cb1e5bf18444c3a2f05d047526958cb44183373dfcc11b1b861e2b27de3cea8"),
        ("", "e384ed16df26f630422bfec8d26c29fe2cdaf25bb31934cffc8ba36386b1313c"),
        ("corsi.", "e384ed16df26f630422bfec8d26c29fe2cdaf25bb31934cffc8ba36386b1313c"),
        ("corsi.", "4df6dab6c53b53b9702ad5c2a4ae95b53cc93319414377d623751b77461ecfcc"),
        ("", "46ca8ae37ded0b6f04d08188dbc70074d3c137a0027a70fd89c38dacf6d8f1a4"),
        ("corsi.", "46ca8ae37ded0b6f04d08188dbc70074d3c137a0027a70fd89c38dacf6d8f1a4"),
        ("", "928f79bb659c82a53f3f92cfa9af5328ae51bfbf0e7a849eaa4cc72fa5b4e56a"),
        ("corsi.", "928f79bb659c82a53f3f92cfa9af5328ae51bfbf0e7a849eaa4cc72fa5b4e56a"),
    ],
    ids=[
        "pre-relocation",
        "upstream-relocated",
        "swebench-pre-relocation",
        "swebench-relocated",
        "pre-workspace-contract",
        "pre-workspace-contract-alias",
        "workspace-pr",
        "workspace-pr-alias",
        "upstream-formatted",
        "upstream-formatted-alias",
        "upstream-published",
        "upstream-published-alias",
        "pre-ruff-alias",
        "pre-managed-search",
        "pre-managed-search-alias",
        "pre-rebase-managed-search",
        "pre-rebase-managed-search-alias",
    ],
)
def test_relocated_jiuwen_driver_loads_frozen_binding(tmp_path, module_prefix, frozen):
    from corsi.adapters.workers.continuous_session.turn import normalize_session

    driver, current = resolve_driver("jiuwenswarm")
    previous = dict(current, module=module_prefix + "adapters.workers.continuous_session.drivers.jiuwenswarm")
    old, _ = resolve_driver("jiuwenswarm", previous)
    assert type(old) is type(driver)
    archived = dict(
        directory=str(tmp_path),
        scope_id="archive-scope-0001",
        backend="jiuwenswarm",
        model="fixture",
        input_fingerprint="a" * 64,
        adapter=previous,
        bundle_digest=frozen,
        driver=dict(
            source_dir=str(tmp_path),
            core_source_dir=str(tmp_path),
            api_key_env="TEST_KEY",
            base_url_env="TEST_URL",
        ),
    )
    with pytest.raises(ValueError, match="implementation changed"):
        normalize_session(archived, base_dir=None)
    with pytest.raises(ValueError, match="implementation changed"):
        normalize_session(dict(archived, bundle_digest="0" * 64), base_dir=None)


def test_container_session_interoperates_with_old_image_receipts(tmp_path, monkeypatch):
    import json
    import time
    from types import SimpleNamespace
    from urllib.parse import urlsplit

    from corsi.adapters.workers.continuous_session import container
    from corsi.adapters.workers.continuous_session.manager import TURN_IDENTITY, SessionLease, write_json

    current = builtin_driver("jiuwenswarm")
    instance = container.ContainerSession(
        dict(directory=str(tmp_path), model="fixture", driver={}, adapter=current, history_policy="best_effort"),
        dict(timeout=10, max_product_bytes=100),
    )
    instance.checkpoint_root.mkdir()
    state = tmp_path / "state"
    state.mkdir()
    turn = dict(
        schema="continuous-session-v1",
        scope_id="old-image-test-scope",
        backend="jiuwenswarm",
        sequence=1,
        previous_session_id=None,
        binding="frozen",
        attempt_id="attempt-0",
        call_key="optimize:attempt-0",
        parent_snapshot="a" * 64,
        receipt_path=str(tmp_path / "controller-receipt.json"),
    )
    lease = SessionLease(None, {}, turn)
    context = SimpleNamespace(record=object(), config={"run_id": "run"})
    monkeypatch.setenv("CORSI_EXECUTION_ID", "execution")
    monkeypatch.setattr(container, "client_from_environment", lambda: SimpleNamespace(url=urlsplit("http://localhost")))
    instance.prepare_session(lease, state, context)

    payload = json.loads((state / "broker-session.json").read_bytes())
    assert payload["adapter"] == dict(current, module="corsi.adapters.workers.continuous_session.drivers.jiuwenswarm")
    assert instance.session["adapter"] == current


    (state / "conversation").rename(tmp_path / "conversation")
    receipt = {key: turn[key] for key in (*TURN_IDENTITY, "parent_snapshot") if key != "call_key"}
    receipt.update(status="completed", safe_to_resume=True, native_session_id="retained", finished_at=time.time())
    receipt_path = state / "broker-session-receipt.json"
    write_json(receipt_path, dict(receipt, call_key="some-other-call"))
    with pytest.raises(ValueError, match="does not match the leased turn"):
        instance.prepare_delivery(lease, state)
    write_json(receipt_path, receipt)
    instance.prepare_delivery(lease, state)
    assert lease.validate_delivery()["call_key"] == turn["call_key"]
