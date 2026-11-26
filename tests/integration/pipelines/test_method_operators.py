# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Three method groups via their public Recipes, real stage processes and recovery."""

import json
from collections import Counter

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from library.operators._shared.ace.playbook import MARKER
from tests.support.paths import PROJECT

pytestmark = pytest.mark.usefixtures("local_component_checks")


# Recipe/content behavior varies by method; journal recovery is shared. The
# playbook case covers interruption here, alongside the dedicated search tests.
@pytest.mark.parametrize(
    "method,crash_at",
    [
        ("gepa", None),
        ("ace", "diagnose:saved"),
        ("opro", None),
    ],
)
def test_method_recipe_executes_and_resumes_without_duplicate_calls(
    recipe_config, tmp_path, method, crash_at
):
    config = recipe_config
    fragment = yaml.safe_load((PROJECT / f"library/recipes/{method}.yaml").read_text())
    path = "prompts/system.md"
    seed = tmp_path / "seed" / path
    seed.parent.mkdir(parents=True)
    original = "Keep interfaces"
    if method == "ace":
        original += MARKER + "[prob-00001] helpful=0 harmful=0 :: Check inputs\n"
    seed.write_text(original)
    config["target"]["include"] = [path]
    config["scope"]["editable"] = [path]
    config["target"]["adapter"] = dict(module="tests.support.method_operators", name="Target")
    config["worker"]["client"] = dict(module="tests.support.method_operators", name="OfflineModel")
    config["orchestrator"] = fragment["orchestrator"]
    config["loop"].update(fragment["loop"], max_attempts=1)
    if method == "ace":
        config["orchestrator"]["config"].update(max_reflection_rounds=1, max_steps=1)
    elif method == "gepa":
        config["orchestrator"]["config"]["max_iterations"] = 1
    else:
        config["orchestrator"]["config"]["candidate_count"] = 1
    recipe = normalize_recipe(config, base_dir=tmp_path)
    directory = tmp_path / "run"
    model_log = tmp_path / "model.jsonl"
    calls_log = directory / "target-calls.jsonl"

    with create_run(recipe, run_dir=directory) as run:
        root = run.root_id
        if crash_at:

            def interrupt_after_diagnosis(label):
                terminal = "call:attempt-0-reflection-0:diagnose:terminal"
                if label == "call:committed" and run._kernel.journal.get(terminal) is not None:
                    raise RuntimeError("simulated interruption")

            run._kernel.checkpoint = interrupt_after_diagnosis
            with pytest.raises(RuntimeError, match="simulated interruption"):
                run.run()
            assert len(model_log.read_text().splitlines()) == 1
        else:
            result_before_resume = run.run()
            completed_logs = model_log.read_bytes(), calls_log.read_bytes()

    with resume_run(directory) as run:
        result = run.run()
    if crash_at is None:
        assert result == result_before_resume
        assert (model_log.read_bytes(), calls_log.read_bytes()) == completed_logs

    selected = result["selected_version"]
    store = SnapshotStore(directory, FileRules(lambda _: True, "method-test"))
    content = store.load(selected).files[path].content.decode()
    assert "Check edge cases" in content
    if method == "ace":
        assert content.startswith("Keep interfaces" + MARKER)
        assert "helpful=1" in content
    else:
        event = result["attempts"][0]["terminal"]["event"]
        assert event["status"] == ("admitted" if method == "gepa" else "promoted")

    messages = [json.loads(line) for line in model_log.read_text().splitlines()]
    assert len(messages) == 2
    assert result["usage"]["known_tokens"] == 30 * len(messages)
    calls = [json.loads(line) for line in calls_log.read_text().splitlines()]
    expected_calls = {
        (root, "val"): 2 if method == "opro" else 1,
        (root, "train"): 1,
        (selected, "val"): 1,
    }
    if method != "ace":
        expected_calls[selected, "train"] = 1
    assert Counter((call["snapshot"], call["split"]) for call in calls) == expected_calls
    if crash_at:
        completed_logs = model_log.read_bytes(), calls_log.read_bytes()
        with resume_run(directory) as run:
            assert run.run() == result
        assert (model_log.read_bytes(), calls_log.read_bytes()) == completed_logs
