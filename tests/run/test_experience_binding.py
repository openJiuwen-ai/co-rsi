# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experience must survive rejection/recovery and actually reach the next mutator."""

import os

import pytest

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Managed Kernel requires POSIX")


@pytest.mark.unit
@pytest.mark.usefixtures("configuration_checks")
def test_recipe_experience_is_optional_and_checks_model_capability(recipe_config, tmp_path):
    from corsi.kernel.recipe import RecipeError
    from tests.support.recipe import resolve

    plain = resolve(recipe_config, tmp_path)
    assert "experience" not in plain.config
    recipe_config["experience"] = dict(operator=dict(use="model_summary"))
    with pytest.raises(RecipeError, match="capabilities"):
        resolve(recipe_config, tmp_path)
    recipe_config["experience"]["operator"] = dict(use="facts_only")
    configured = resolve(recipe_config, tmp_path)
    assert configured.config["experience"]["timeout"] == 60
