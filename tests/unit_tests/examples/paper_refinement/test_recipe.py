# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate shipped and historical Paper Recipe bindings."""

import pytest
import yaml

from corsi.kernel.recipe import RecipeError, normalize_recipe
from tests.support.paths import PROJECT

SCENARIO = PROJECT / "examples" / "paper_refinement"


pytestmark = pytest.mark.unit


def test_recipe_normalizes_as_shipped():
    text = (SCENARIO / "recipe.yaml").read_text()
    assert "api_key:" not in text  # keys via env only
    assert yaml.safe_load(text)["evaluation"]["pairwise"]["name"] == "PaperPairwiseEvaluator"
    recipe = normalize_recipe(yaml.safe_load(text), base_dir=SCENARIO)
    operators = recipe.config["orchestrator"]["operators"]
    expected = {"diagnose": "task", "optimize": "task", "filter": "checks", "gate": "gate"}
    assert {
        stage: operators[stage]["config"]["function"]["module"] for stage in expected
    } == {stage: f"examples.paper_refinement.src.{module}" for stage, module in expected.items()}


def test_frozen_paper_bindings_load_current_functions(local_component_checks):
    value = yaml.safe_load((SCENARIO / "recipe.yaml").read_text())
    recipe = normalize_recipe(value, base_dir=SCENARIO, frozen=True)
    operators = recipe.config["orchestrator"]["operators"]
    for stage in ("diagnose", "optimize", "filter", "gate"):
        assert operators[stage]["config"]["function"] == value["orchestrator"]["operators"][stage]["config"]["function"]


def test_legacy_paper_component_references_load_as_generic():
    value = yaml.safe_load((SCENARIO / "recipe.yaml").read_text())
    operators = value["orchestrator"]["operators"]
    historical = {
        "diagnose": ("library.operators.diagnose.paper", "PaperReviewDiagnoser", {}),
        "optimize": (
            "library.specialized.paper_artifact.mutator",
            "PaperSectionMutator",
            dict(objective="Focused edits", max_patch_lines=23, evidence_chars=4000),
        ),
        "filter": (
            "library.domains.paper.paper_filter",
            "PaperIntegrityGuard",
            dict(compile=False, cache_dir="paper-cache"),
        ),
        "gate": (
            "library.domains.paper.paper_gate",
            "PaperPairedGate",
            dict(accept_tie=True, l1_min_delta=0.2),
        ),
    }
    for stage, (module, name, settings) in historical.items():
        operators[stage] = dict(module=module, name=name, config=settings)
    with pytest.raises(RecipeError, match="Frozen Paper binding requires the original CO-RSI version"):
        normalize_recipe(value, base_dir=SCENARIO, components=False, frozen=True)
    normalized = normalize_recipe(value, base_dir=SCENARIO)
    operators = normalized.config["orchestrator"]["operators"]
    assert {stage: operators[stage]["name"] for stage in historical} == {
        "diagnose": "ArtifactDiagnoser",
        "optimize": "ArtifactPatch",
        "filter": "TaskFunctionFilter",
        "gate": "TaskFunctionGate",
    }
    diagnose, patch, checks, gate = (operators[stage]["config"] for stage in historical)
    assert diagnose["output_retries"] == 1
    assert patch["objective"] == "Focused edits" and patch["evidence_chars"] == 4000
    assert patch["parameters"]["max_patch_lines"] == 23
    assert checks["parameters"]["compile_latex"] is False
    assert checks["parameters"]["cache_dir"] == str(SCENARIO / "paper-cache")
    assert gate["parameters"] == dict(accept_tie=True, l1_min_delta=0.2)
