# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Strategy identity is fixed by public initialization, before any model call."""

import hashlib
import importlib
import json
import time
from pathlib import Path

import pytest

from corsi.kernel import assembly
from corsi.kernel.assembly import RunConflict, create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.kernel.state.journal import Journal
from tests.support.rrsi import recipe


def replace_source_fingerprint(tmp_path, monkeypatch, module_name):
    module = importlib.import_module(module_name)
    replacement = tmp_path / (module_name.rsplit(".", 1)[-1] + "-changed.py")
    replacement.write_bytes(Path(module.__file__).read_bytes() + b"\n# alternate source identity\n")
    monkeypatch.setattr(module, "__file__", str(replacement))
    return hashlib.sha256(replacement.read_bytes()).hexdigest()


def test_rrsi_initialization_persists_fingerprints_and_reuses_them_on_resume(tmp_path):
    directory = tmp_path / "run"
    with create_run(
        normalize_recipe(recipe(tmp_path, attempts=2), base_dir=tmp_path), run_dir=directory
    ) as run:
        assert run._kernel.journal.get("run") is None
        expected = {
            key: hashlib.sha256(
                Path(importlib.import_module(name).__file__).read_bytes()
            ).hexdigest()
            for key, name in (
                ("policy", "library._rrsi"),
                ("controller", "library.orchestrators.rrsi"),
            )
        }
        saved = json.loads((directory / assembly._identity_path()).read_bytes())
        assert saved["orchestrator_implementation"] == expected
        assert run._kernel.config["orchestrator_implementation"] == expected
    with resume_run(directory) as run:
        assert run._kernel.journal.get("recipe:identity") == saved
        assert run._kernel.config["orchestrator_implementation"] == expected
        assert run._kernel.journal.get("run") is None
    assert not (tmp_path / "worker.jsonl").exists()


@pytest.mark.parametrize("module_name", ["library._rrsi", "library.orchestrators.rrsi"])
def test_changed_rrsi_strategy_is_rejected_between_init_and_first_run(
    tmp_path, monkeypatch, module_name
):
    directory = tmp_path / "run"
    with create_run(
        normalize_recipe(recipe(tmp_path, attempts=2), base_dir=tmp_path), run_dir=directory
    ):
        before = (directory / assembly._identity_path()).read_bytes()
    changed = replace_source_fingerprint(tmp_path, monkeypatch, module_name)
    role = "policy" if module_name == "library._rrsi" else "controller"
    assert changed != json.loads(before)["orchestrator_implementation"][role]
    with pytest.raises(RunConflict, match="Frozen orchestration implementation differs"):
        with resume_run(directory):
            pass
    assert (directory / assembly._identity_path()).read_bytes() == before
    assert not (tmp_path / "worker.jsonl").exists()


def test_rrsi_strategy_change_during_preparation_is_rejected(tmp_path, monkeypatch):
    resolved = normalize_recipe(recipe(tmp_path, attempts=2), base_dir=tmp_path)
    original = Journal.put

    def change_after_prepare(self, key, value):
        saved = original(self, key, value)
        if key == "recipe:prepared":
            replace_source_fingerprint(tmp_path, monkeypatch, "library._rrsi")
        return saved

    monkeypatch.setattr(Journal, "put", change_after_prepare)
    with pytest.raises(RunConflict, match="Orchestrator implementation"):
        with create_run(resolved, run_dir=tmp_path / "run"):
            pass
    assert not (tmp_path / "worker.jsonl").exists()


def test_unfingerprinted_legacy_rrsi_initialization_is_not_silently_upgraded(tmp_path):
    resolved = normalize_recipe(recipe(tmp_path, attempts=2), base_dir=tmp_path)
    directory = tmp_path / "run"
    (directory / "runtime").mkdir(parents=True)
    started = time.time()
    identity = dict(
        run_id="legacy-rrsi-initialization",
        config=resolved.config,
        implementations=resolved.implementations,
        started_at=started,
        deadline=started + 180,
        expected_root=assembly._source_snapshot(resolved.config["target"]).snapshot_id,
    )
    identity_path = directory / assembly._identity_path()
    before = json.dumps(identity).encode()
    identity_path.write_bytes(before)
    with pytest.raises(RunConflict, match="Frozen orchestration implementation differs"):
        with resume_run(directory):
            pass
    assert identity_path.read_bytes() == before
    assert not (tmp_path / "worker.jsonl").exists()


def test_non_rrsi_initialization_keeps_existing_identity_shape(recipe_config, tmp_path):
    directory = tmp_path / "run"
    with create_run(normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=directory) as run:
        saved = json.loads((directory / assembly._identity_path()).read_bytes())
        assert "orchestrator_implementation" not in saved
        assert "orchestrator_implementation" not in run._kernel.config
    with resume_run(directory) as run:
        assert run._kernel.journal.get("recipe:identity") == saved
    assert not (tmp_path / "model.jsonl").exists()
