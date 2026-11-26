# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Paper recipe end to end with fake judges and an offline worker (I-08)."""

import pytest
import yaml

from corsi.kernel.recipe import normalize_recipe
from tests.support.paths import PROJECT

SCENARIO = PROJECT / "examples" / "paper_refinement"


pytestmark = pytest.mark.unit


def test_recipe_normalizes_as_shipped():
    text = (SCENARIO / "recipe.yaml").read_text()
    assert "api_key:" not in text  # keys via env only
    assert yaml.safe_load(text)["evaluation"]["pairwise"]["name"] == "PaperPairwiseEvaluator"
    assert normalize_recipe(yaml.safe_load(text), base_dir=SCENARIO) is not None
