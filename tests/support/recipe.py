# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recipe configuration and journal factories shared by contract and integration tests."""

import yaml

from corsi.kernel.recipe import normalize_recipe
from corsi.kernel.state.journal import Journal
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.paths import PROJECT


def offline_recipe():
    path = PROJECT / "tests/fixtures/offline-recipe.yaml"
    return yaml.safe_load(path.read_text())


def make_config(tmp_path):
    seed = tmp_path / "seed"
    seed.mkdir()
    (seed / "solver.py").write_text("def solve():\n    return 1\n")
    return offline_recipe()


def resolve(config, tmp_path):
    return normalize_recipe(config, base_dir=tmp_path)


def journal(directory, run_id):
    store = SnapshotStore(directory, FileRules(lambda _: True, "test"))
    return Journal(Archive(directory, run_id, snapshots={run_id: store}))
