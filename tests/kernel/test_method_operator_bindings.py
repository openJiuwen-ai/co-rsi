# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import hashlib
from types import SimpleNamespace

import pytest
import yaml

from corsi.contracts.models import ArtifactRef, OperatorContext, ScopeSpec, ScopeView
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.kernel.execution.supervisor import encode
from corsi.kernel.recipe import RecipeError, normalize_recipe
from corsi.orchestration.operators import OperatorBindings
from corsi.orchestration.runtime import OrchestrationRuntime
from corsi.substrate.storage.scope_guard import ScopeGuard
from library.operators.filter.candidate_dedup import CandidateDedupFilter
from tests.support.paths import PROJECT


def test_evaluation_entry_loads_and_enforces_zero_attempts(recipe_config, tmp_path):
    from corsi.orchestration.assembly import assemble, load
    from library.orchestrators import default

    entry = load("evaluation")
    assert entry.normalize_config({}) == {}
    assert entry.prepare({}) == ({}, {}, False)
    assert type(assemble("evaluation", {}).algorithm) is default.Orchestrator
    recipe_config["orchestrator"] = dict(use="evaluation", config={}, operators={})
    recipe_config["worker"] = None
    recipe_config["loop"]["max_attempts"] = 0
    assert normalize_recipe(recipe_config, base_dir=tmp_path, components=False)
    recipe_config["loop"]["max_attempts"] = 1
    with pytest.raises(RecipeError, match=r"loop\.max_attempts=0"):
        normalize_recipe(recipe_config, base_dir=tmp_path, components=False)


@pytest.mark.parametrize(
    "method, stages, conflict",
    [
        ("ace", {"rollout", "diagnose", "optimize", "filter"}, "select"),
        ("ahe", {"rollout", "diagnose", "optimize", "filter", "gate"}, "gate"),
    ],
)
def test_method_recipe_rejects_explicit_unavailable_stages(
    recipe_config, tmp_path, method, stages, conflict
):
    overlay = yaml.safe_load((PROJECT / f"library/recipes/{method}.yaml").read_text())
    recipe_config["orchestrator"] = overlay["orchestrator"]
    result = normalize_recipe(recipe_config, base_dir=tmp_path, components=False)
    actual = result.config["orchestrator"]["operators"]
    assert actual.keys() == stages
    if method == "ahe":
        assert actual["gate"]["name"] == "AHEAttributionGate"
    overlay["orchestrator"]["operators"][conflict] = {
        "use": "greedy_best" if method == "ace" else "ahe_attribution_gate"
    }
    with pytest.raises(RecipeError, match=rf"orchestrator.operators.{conflict}"):
        normalize_recipe(recipe_config, base_dir=tmp_path, components=False)


@pytest.mark.parametrize(
    "scenario, error",
    [
        ("good", None),
        ("missing", "Required artifact missing"),
        ("corrupted", "Artifact integrity mismatch"),
        ("uncommitted", "not a committed successful call"),
        ("wrong_stage", "not visible"),
        ("wrong_candidate", "different candidate"),
    ],
)
def test_managed_artifact_checks_the_exact_committed_source(tmp_path, scenario, error):
    content = b'{"changes":[]}'
    path = tmp_path / "delivery.json"
    path.write_bytes(b"{}" if scenario == "corrupted" else content)
    refs = {
        "event": {"artifacts": [{"path": path.name, "sha256": hashlib.sha256(content).hexdigest()}]}
    }
    records = {"producer:artifacts:0": refs}
    facts = {
        "producer": {},
        "producer:execution:0": {"status": "completed"},
        "call:producer:identity": {"stage": "gate" if scenario == "wrong_stage" else "optimize"},
        "call:producer:terminal": {
            "status": "completed",
            "value": encode(
                {"snapshot_id": "another" if scenario == "wrong_candidate" else "edited"}
            ),
        },
    }
    if scenario == "uncommitted":
        facts["call:producer:terminal"] = {"status": "failed"}
    runtime = OrchestrationRuntime(
        SimpleNamespace(
            journal=SimpleNamespace(get=facts.get, key=lambda key: key),
            archive=SimpleNamespace(get=records.get, directory=tmp_path),
            config={"max_retries": 0},
        )
    )
    source = ArtifactRef("producer", "absent" if scenario == "missing" else "delivery")
    item = dict(
        ctx=OperatorContext(call_id="consumer"),
        mutation={"snapshot_id": "edited"},
        artifacts={"manifest": source},
    )
    if error:
        with pytest.raises(InvalidOperatorOutput, match=error):
            runtime._bind_inputs("filter", item, "consumer")
    else:
        assert runtime._bind_inputs("filter", item, "consumer")["ctx"].inputs == {
            "manifest": {"changes": []}
        }
        report = {"snapshot_id": "edited"}
        assert runtime._bind_inputs("gate", dict(item, child_report=report), "gate")[
            "ctx"
        ].inputs == {"manifest": {"changes": []}}
        assert item["ctx"].inputs == {}


@pytest.mark.parametrize("tool_value, duplicate", [(b"", True), (None, False), (b"new", False)])
def test_final_values_use_all_selected_parameters_and_scope(tool_value, duplicate):
    candidate_files = {"prompt": b"same", "other": b"outside", "secret": b"hidden"}
    if tool_value is not None:
        candidate_files["tool"] = tool_value
    snapshots = {
        "other-parent-edit": ScopeView(
            "other-parent-edit",
            {"prompt": b"same", "tool": b"", "other": b"reference", "secret": b"hidden"},
        ),
        "parent": ScopeView("parent", {"prompt": b"old", "tool": b"new"}),
    }
    kernel = SimpleNamespace(
        scope=ScopeGuard(ScopeSpec(("prompt", "tool", "other"), no_access_globs=("secret",))),
        snapshots=SimpleNamespace(
            load=snapshots.__getitem__, view=lambda snapshot, scope: snapshot
        ),
        operators={
            "optimize": {
                "config": {
                    "optimization_object": {
                        "kind": "resources",
                        "paths": ["tool", "prompt", "secret"],
                    }
                }
            }
        },
    )
    candidate = ScopeView("candidate", candidate_files)
    inputs = OperatorBindings(kernel)._comparison_inputs(
        {"parent": "parent", "comparison_versions": ("parent", "other-parent-edit")}, candidate
    )
    assert tuple(inputs["candidate_values"]) == ("prompt", "tool")
    decision = CandidateDedupFilter().check(
        None, candidate, (), None, OperatorContext(call_id="check", inputs=inputs)
    )
    assert decision.accepted is not duplicate


def test_declared_paths_filter_accepts_only_paths_and_diff():
    from library.operators.filter.declared_change_paths import DeclaredChangePathsFilter

    operator = DeclaredChangePathsFilter()
    ctx = OperatorContext(call_id="filter", inputs={"declared_paths": ["solver.py"]})
    assert operator.check(None, None, (SimpleNamespace(path="solver.py"),), None, ctx).accepted
    assert not operator.check(None, None, (SimpleNamespace(path="other.py"),), None, ctx).accepted
