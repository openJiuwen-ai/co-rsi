# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explicit Recipe assembly and offline continuous-turn execution."""

import os
from pathlib import Path

import pytest
import yaml

from corsi.adapters.workers.continuous_session.drivers.base import DriverCapabilities, SessionDriver
from corsi.adapters.workers.continuous_session.manager import read_json, write_json
from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import load_recipe
from corsi.kernel.registry import builtin_registry
from tests.support.paths import PROJECT


class RecipeSessionDriver(SessionDriver):
    """No network/model fixture behind the normal trusted extension interface."""

    backend = "recipe-offline"
    capabilities = DriverCapabilities(True, False, False, True)

    def normalize_config(self, config):
        if config != {"env_names": ["PYTHONPATH"]}:
            raise ValueError("Fixture only accepts its explicit import environment")
        return dict(config)

    def run_turn(self, turn, workspace, prompt_file, state_dir):
        checkpoint = Path(turn["directory"]) / "recipe-native.json"
        prior = read_json(checkpoint) if checkpoint.exists() else None
        sid = prior["session_id"] if prior else "recipe-native-session"
        if turn["previous_session_id"] != (sid if prior else None):
            raise ValueError("Conversation identity was not preserved")
        history = prior["history"] if prior else []
        source = workspace / "solver.py"
        history.append(
            dict(
                parent=source.read_text(),
                parent_snapshot=turn["parent_snapshot"],
                attempt_id=turn["attempt_id"],
                prompt=prompt_file.read_text(),
            )
        )
        source.write_text(source.read_text() + "# offline candidate\n")
        write_json(checkpoint, dict(session_id=sid, history=history))
        identity = {
            key: turn[key]
            for key in ("schema", "scope_id", "binding", "backend", "attempt_id", "sequence")
        }
        write_json(
            Path(turn["receipt_path"]),
            dict(
                identity,
                status="completed",
                dispatched=True,
                safe_to_resume=True,
                native_session_id=sid,
                resumed=bool(prior),
                history_evidence=dict(prior_turns=len(history) - 1),
            ),
        )
        return dict(status="completed", native_session_id=sid)


def recipe_with_continuous_session(recipe_config, tmp_path):
    fragment = yaml.safe_load((PROJECT / "library/recipes/continuous_session.yaml").read_text())
    recipe_config["orchestrator"]["operators"]["optimize"] = fragment["orchestrator"]["operators"][
        "optimize"
    ]
    recipe_config["loop"].update(fragment["loop"])
    recipe_config["worker"] = None
    recipe_config["orchestrator"]["operators"]["optimize"]["config"]["session"].update(
        directory=str(tmp_path / "conversation"),
        scope_id="0123456789abcdef",
        model="offline-model",
        input_fingerprint="a" * 64,
    )
    return recipe_config


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_shipped_recipe_fragment_assembles_jiuwen_without_dispatch(
    recipe_config, tmp_path, monkeypatch
):
    monkeypatch.setenv("CORSI_MODEL_API_KEY", "offline-test-placeholder")
    monkeypatch.setenv("CORSI_MODEL_BASE_URL", "http://127.0.0.1:1")
    value = recipe_with_continuous_session(recipe_config, tmp_path)
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(value))
    recipe = load_recipe(path)
    assert (
        recipe.config["orchestrator"]["operators"]["optimize"]["module"]
        == value["orchestrator"]["operators"]["optimize"]["module"]
    )
    assert (
        recipe.config["orchestrator"]["operators"]["optimize"]["name"]
        == value["orchestrator"]["operators"]["optimize"]["name"]
    )
    assert recipe.implementations["orchestrator.operators.optimize"]["retry_safe"] is False
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        assert run.root_id
    assert not (tmp_path / "conversation").exists()
    assert not (tmp_path / "model.jsonl").exists()
    # Opt-in exports do not change the existing agentic alias.
    entry = builtin_registry().resolve("optimize", "agentic_mutator")
    assert entry.module == "library.operators.optimize.agentic_mutator"
    assert entry.implementation == "AgenticMutator"
    with pytest.raises(ValueError):
        builtin_registry().resolve("optimize", "continuous_session_mutator")


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_formal_recipe_two_turns_keep_session_and_rejected_parent(
    recipe_config, tmp_path, monkeypatch
):
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join((str(PROJECT / "src"), str(PROJECT))))
    value = recipe_with_continuous_session(recipe_config, tmp_path)
    value["loop"].update(max_attempts=2, stage_timeout=40, total_timeout=180)
    optimize = value["orchestrator"]["operators"]["optimize"]["config"]
    optimize["timeout"] = 20
    optimize["session"].update(
        backend="recipe-offline",
        adapter=dict(module=__name__, name="RecipeSessionDriver"),
        driver=dict(env_names=["PYTHONPATH"]),
    )
    value["orchestrator"]["operators"]["gate"]["config"] = dict(strict=True)
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(value))
    with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
        result = run.run()
        root = run.root_id
    assert result["reason"] == "attempt_limit"
    assert result["selected_version"] == root
    assert [row["terminal"]["event"]["status"] for row in result["attempts"]] == [
        "rejected_gate",
        "rejected_gate",
    ]
    checkpoint = read_json(tmp_path / "conversation/recipe-native.json")
    assert [row["attempt_id"] for row in checkpoint["history"]] == ["attempt-0", "attempt-1"]
    assert [row["parent_snapshot"] for row in checkpoint["history"]] == [root, root]
    assert [row["parent"] for row in checkpoint["history"]] == [
        (tmp_path / "seed/solver.py").read_text()
    ] * 2
    assert '"status": "rejected_gate"' in checkpoint["history"][1]["prompt"]
    state = read_json(tmp_path / "conversation/session.json")
    assert state["status"] == "ready" and state["sequence"] == 2
    assert state["native_session_id"] == checkpoint["session_id"]
    with resume_run(tmp_path / "run") as run:
        assert run.run() == result
    assert len(read_json(tmp_path / "conversation/recipe-native.json")["history"]) == 2
    assert not (tmp_path / "model.jsonl").exists()


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_formal_ace_tally_and_curate_share_session_and_current_parent(
    recipe_config, tmp_path, monkeypatch
):
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join((str(PROJECT / "src"), str(PROJECT))))
    value = recipe_with_continuous_session(recipe_config, tmp_path)
    value["loop"].update(stage_timeout=40, total_timeout=180)
    value["orchestrator"].update(
        use="ace", config=dict(max_steps=1, max_reflection_rounds=1, curator_frequency=1)
    )
    del value["orchestrator"]["operators"]["gate"]
    del value["orchestrator"]["operators"]["select"]
    value["orchestrator"]["operators"]["rollout"] = dict(use="ace_task_stream_sampler")
    value["orchestrator"]["operators"]["diagnose"] = dict(
        use="ace_playbook_reflector",
        config=dict(
            components=dict(instruction=["solver.py"]),
            optimization_object=dict(kind="instruction", paths=["solver.py"]),
        ),
    )
    value["worker"] = dict(
        client=dict(module="tests.support.method_operators", name="OfflineModel"),
        provider="test",
        model_name="offline",
    )
    optimize = value["orchestrator"]["operators"]["optimize"]["config"]
    optimize["timeout"] = 20
    optimize["optimization_object"] = dict(kind="instruction", paths=["solver.py"])
    optimize["session"].update(
        backend="recipe-offline",
        adapter=dict(module=__name__, name="RecipeSessionDriver"),
        driver=dict(env_names=["PYTHONPATH"]),
    )
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(value))
    with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
        result = run.run()
        root = run.root_id
    checkpoint = read_json(tmp_path / "conversation/recipe-native.json")
    history = checkpoint["history"]
    assert [row["attempt_id"] for row in history] == ["attempt-0-tally", "attempt-0-curate"]
    original = (tmp_path / "seed/solver.py").read_text()
    assert [row["parent"] for row in history] == [original, original + "# offline candidate\n"]
    assert history[0]["parent_snapshot"] == root
    attempts = {
        attempt["attempt_id"]: attempt["terminal"]["event"] for attempt in result["attempts"]
    }
    tally = attempts["attempt-0-tally"]
    curate = attempts["attempt-0-curate"]
    assert tally["status"] == curate["status"] == "updated"
    assert tally["parent"]["snapshot_id"] == root
    assert tally["candidate"]["snapshot_id"] != root
    assert curate["parent"] == tally["candidate"]
    assert history[1]["parent_snapshot"] == tally["candidate"]["snapshot_id"]
    assert "ACE PHASE: tally" in history[0]["prompt"]
    assert "ACE PHASE: curate" in history[1]["prompt"]
    assert '"kind": "instruction", "paths": ["solver.py"]' in history[0]["prompt"]
    state = read_json(tmp_path / "conversation/session.json")
    assert state["status"] == "ready" and state["sequence"] == 2
    assert state["native_session_id"] == checkpoint["session_id"]
    with resume_run(tmp_path / "run") as run:
        assert run.run() == result
    assert read_json(tmp_path / "conversation/recipe-native.json")["history"] == history
    reflections = (tmp_path / "model.jsonl").read_text().splitlines()
    assert len(reflections) == 1 and "[ACE: reflect]" in reflections[0]
