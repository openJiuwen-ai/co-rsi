# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Directory ownership at the public Recipe assembly entry point."""

import pytest

from corsi.kernel.assembly import RunConflict, create_run
from corsi.kernel.recipe import normalize_recipe


def test_nonempty_directory_is_untouched(recipe_config, tmp_path):
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path, components=False)
    directory = tmp_path / "unrelated"
    directory.mkdir()
    sentinel = directory / "keep.txt"
    sentinel.write_bytes(b"original")

    with pytest.raises(RunConflict, match="New run directory must be empty"):
        with create_run(recipe, run_dir=directory):
            pytest.fail("Assembly accepted a directory containing external files")

    assert list(directory.iterdir()) == [sentinel]
    assert sentinel.read_bytes() == b"original"
