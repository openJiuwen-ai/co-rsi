# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recipe configuration, assembly and persistent execution contracts."""

import json
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
import yaml

from corsi.kernel import assembly
from corsi.kernel.assembly import RunConflict, create_run, open_preflighted_run, resume_run
from corsi.kernel.state.journal import Journal
from tests.support.recipe import journal, resolve


def test_full_pipeline_resume_saved_inputs_and_closed_handle(recipe_config, tmp_path):
    recipe = resolve(recipe_config, tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        result = run.run()
        run_id, root = run.run_id, run.root_id
        assert result["attempts"][0]["terminal"]["event"]["status"] == "promoted"
        assert result["usage"]["known_tokens"] == 30
        assert run.run() == result
    with pytest.raises(RuntimeError, match="closed"):
        run.run()
    (tmp_path / "seed/solver.py").unlink()
    (tmp_path / "seed").rmdir()
    with resume_run(directory) as restored:
        assert restored.run_id == run_id and restored.root_id == root
        assert restored.run() == result
        audit = restored.audit(result["selected_version"])
        assert audit["metrics"]["score"] == 1
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 1
    assert len((tmp_path / "prepare.log").read_text().splitlines()) == 1
    events = [
        json.loads(line)["event"] for line in (directory / "archive.jsonl").read_text().splitlines()
    ]
    assert len({e["record_id"] for e in events}) == len(events)


def test_execution_environment_wraps_reconciliation_on_preflighted_resume(
    recipe_config, tmp_path, monkeypatch,
):
    recipe = resolve(recipe_config, tmp_path)
    directory = tmp_path / "run"
    calls = []
    reconcile = assembly.ProcessExecutor.reconcile

    def record_reconcile(executor):
        calls.append("reconcile")
        return reconcile(executor)

    @contextmanager
    def execution_environment(config):
        assert config["orchestrator"] == recipe.config["orchestrator"]
        calls.append("enter")
        try:
            yield
        finally:
            calls.append("exit")

    monkeypatch.setattr(assembly.ProcessExecutor, "reconcile", record_reconcile)
    with create_run(recipe, run_dir=directory, execution_environment=execution_environment) as run:
        run_id = run.run_id
        assert calls[:-1] and set(calls[:-1]) == {"reconcile"}
        assert calls[-1] == "enter"
    assert calls[-2:] == ["enter", "exit"]

    calls.clear()
    with open_preflighted_run(
        directory, checked_recipe=recipe, resume=True, execution_environment=execution_environment,
    ) as restored:
        assert restored.run_id == run_id
        assert calls[0] == "enter"
        assert calls[1:] and set(calls[1:]) == {"reconcile"}
    assert calls[-1] == "exit"


@pytest.mark.usefixtures("local_component_checks")
def test_new_runs_and_semantic_conflict(recipe_config, tmp_path):
    recipe = resolve(recipe_config, tmp_path)
    with create_run(recipe, run_dir=tmp_path / "a") as a:
        first = a.run_id
    with create_run(recipe, run_dir=tmp_path / "b") as b:
        assert b.run_id != first
    with pytest.raises(RunConflict):
        with create_run(recipe, run_dir=tmp_path / "a"):
            pass
    changed = recipe.config
    changed["name"] = "display label"
    changed["target"]["source"] += "/../seed"
    with resume_run(tmp_path / "a", recipe=resolve(changed, tmp_path)) as restored:
        assert restored.run_id == first
    changed["loop"]["max_attempts"] = 2
    with pytest.raises(RunConflict, match="loop.max_attempts"):
        with resume_run(tmp_path / "a", recipe=resolve(changed, tmp_path)):
            pass


@pytest.mark.usefixtures("local_component_checks")
def test_prepare_retries_are_bounded_and_not_reset(recipe_config, tmp_path):
    recipe_config["evaluation"]["benchmark"]["config"]["failures"] = 100
    recipe = resolve(recipe_config, tmp_path)
    with pytest.raises(assembly.ExecutionFailed):
        with create_run(recipe, run_dir=tmp_path / "run"):
            pass
    assert len((tmp_path / "prepare.log").read_text().splitlines()) == 3
    with pytest.raises(assembly.ExecutionFailed):
        with resume_run(tmp_path / "run"):
            pass
    assert len((tmp_path / "prepare.log").read_text().splitlines()) == 3


@pytest.mark.usefixtures("local_component_checks")
def test_private_resources_cannot_become_public_tasks(recipe_config, tmp_path):
    recipe_config["evaluation"]["benchmark"]["config"]["invalid"] = True
    with pytest.raises(RunConflict, match="undeclared public resource"):
        with create_run(resolve(recipe_config, tmp_path), run_dir=tmp_path / "run"):
            pass
    records = [
        json.loads(line)["event"]
        for line in (tmp_path / "run/archive.jsonl").read_text().splitlines()
    ]
    assert not any(e.get("metadata", {}).get("key") == "recipe:benchmark" for e in records)


def test_single_owner_across_prepare_and_run(recipe_config, tmp_path):
    recipe = resolve(recipe_config, tmp_path)
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        code = "from corsi.kernel.assembly import resume_run,RunBusy\ntry:\n with resume_run(__import__('sys').argv[1]): pass\nexcept RunBusy: raise SystemExit(23)"
        result = subprocess.run([sys.executable, "-c", code, str(run.directory)], timeout=20)
        assert result.returncode == 23
        assert journal(run.directory, run.run_id).get("run") is None


@pytest.mark.usefixtures("local_component_checks")
def test_captured_prices_and_fixed_deadline(recipe_config, tmp_path, monkeypatch):
    price = tmp_path / "prices.yaml"
    data = yaml.safe_load(Path("config/model_prices.example.yaml").read_text())
    price.write_text(yaml.safe_dump(data))
    recipe_config["loop"]["budget"]["price_file"] = str(price)
    with create_run(resolve(recipe_config, tmp_path), run_dir=tmp_path / "run") as run:
        saved = journal(run.directory, run.run_id).get("recipe:identity")
        run_id = run.run_id
    price.unlink()
    monkeypatch.setenv("CORSI_PRICES_FILE", "/missing/prices.json")
    with resume_run(tmp_path / "run") as run:
        assert journal(run.directory, run.run_id).get("recipe:identity") == saved
        result = run.run()
        assert journal(run.directory, run_id).get("run")["deadline"] == saved["deadline"]
        assert result["usage"]["known_tokens"] == 30


@pytest.mark.usefixtures("local_component_checks")
def test_environment_does_not_override_worker_config(recipe_config, tmp_path, monkeypatch):
    monkeypatch.setenv("CORSI_MODEL_NAME", "wrong-model")
    monkeypatch.setenv("CORSI_MODEL_API_BASE", "https://wrong.example.invalid")
    monkeypatch.setenv("CORSI_MODEL_API_KEY", "rotation-secret-first")
    recipe = resolve(recipe_config, tmp_path)
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        run_id = run.run_id
    monkeypatch.setenv("CORSI_MODEL_API_KEY", "rotation-secret-second")
    with resume_run(tmp_path / "run") as run:
        run.run()
        saved = journal(run.directory, run_id).get("recipe:identity")
        assert saved["config"]["worker"]["model_name"] == "offline"
    for path in (tmp_path / "run").rglob("*"):
        if path.is_file():
            content = path.read_bytes()
            assert b"rotation-secret-first" not in content
            assert b"rotation-secret-second" not in content


@pytest.mark.usefixtures("local_component_checks")
def test_nonempty_directory_is_untouched(recipe_config, tmp_path):
    recipe = resolve(recipe_config, tmp_path)
    directory = tmp_path / "unrelated"
    directory.mkdir()
    sentinel = directory / "keep.txt"
    sentinel.write_text("original")
    with pytest.raises(RunConflict):
        with create_run(recipe, run_dir=directory):
            pass
    assert list(directory.iterdir()) == [sentinel]
    assert sentinel.read_text() == "original"


@pytest.mark.usefixtures("local_component_checks")
def test_uncaptured_seed_change_is_rejected(recipe_config, tmp_path, monkeypatch):
    recipe = resolve(recipe_config, tmp_path)
    original = Journal.put

    def interrupt(self, key, value):
        if key == "recipe:identity":
            raise SystemExit(79)
        return original(self, key, value)

    with monkeypatch.context() as patch:
        patch.setattr(Journal, "put", interrupt)
        with pytest.raises(SystemExit):
            with create_run(recipe, run_dir=tmp_path / "run"):
                pass
    (tmp_path / "seed/solver.py").write_text("def solve(): return 3\n")
    with pytest.raises(assembly.ExecutionFailed, match="Initial managed assets changed"):
        with resume_run(tmp_path / "run"):
            pass


@pytest.mark.usefixtures("local_component_checks")
def test_elapsed_deadline_cannot_launch_work(recipe_config, tmp_path, monkeypatch):
    recipe = resolve(recipe_config, tmp_path)
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        identity = journal(run.directory, run.run_id).get("recipe:identity")
    with resume_run(tmp_path / "run") as run:
        monkeypatch.setattr(assembly.time, "time", lambda: identity["deadline"] + 1)
        result = run.run()
        assert result["reason"] == "deadline"
        assert result["attempts"] == []
        assert not (tmp_path / "model.jsonl").exists()


def test_source_only_change_after_loading_preserves_binding(recipe_config, tmp_path, monkeypatch):
    module = tmp_path / "recipe_component.py"
    module.write_text("from tests.support.recipe_components import Target\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    recipe_config["target"]["adapter"]["module"] = "recipe_component"
    recipe = resolve(recipe_config, tmp_path)
    module.write_text(
        "from tests.support.recipe_components import Target\n# changed implementation\n"
    )
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        assert run.root_id
    assert (tmp_path / "run/archive.jsonl").is_file()


@pytest.mark.usefixtures("local_component_checks")
def test_resume_may_change_observation_options_but_keeps_execution_identity(
    recipe_config, tmp_path
):
    recipe_config["observability"] = dict(batch_size=1, log_level="INFO")
    directory = tmp_path / "observation-options"
    with create_run(resolve(recipe_config, tmp_path), run_dir=directory) as run:
        identity = journal(directory, run.run_id).get("recipe:identity")
    changed = json.loads(json.dumps(recipe_config))
    changed["observability"] = dict(batch_size=8, log_level="ERROR")
    with resume_run(directory, recipe=resolve(changed, tmp_path)) as run:
        assert run._kernel.observation_options["batch_size"] == 8
        assert run._kernel.observation_options["log_level"] == "ERROR"
        assert journal(directory, run.run_id).get("recipe:identity") == identity
    changed["loop"]["concurrency"] = dict(max_operator_calls=2, max_active_workers=2)
    with pytest.raises(RunConflict, match="identity changed"):
        with resume_run(directory, recipe=resolve(changed, tmp_path)):
            pytest.fail("Execution concurrency changed on resume")


@pytest.mark.usefixtures("local_component_checks")
def test_historical_recipe_concurrency_alias_and_owned_event_lifetime(recipe_config, tmp_path):
    from corsi.kernel.recipe import ResolvedRecipe

    recipe_config["loop"]["max_attempts"] = 0
    recipe_config["loop"]["concurrency"] = dict(max_operator_calls=2, max_active_workers=2)
    canonical = resolve(recipe_config, tmp_path)
    legacy = canonical.config
    legacy["loop"]["concurrency"] = dict(calls=2, executions=2)
    historical = ResolvedRecipe(legacy, canonical.implementations)
    directory = tmp_path / "old-concurrency"
    with create_run(historical, run_dir=directory) as run:
        owned = run._kernel.events
        assert run._kernel.executor.events is owned
        assert run._kernel.journal.events is owned
        run.run()
        identity = journal(directory, run.run_id).get("recipe:identity")
    assert owned.closed
    with resume_run(directory, recipe=canonical) as run:
        run.run()
        assert journal(directory, run.run_id).get("recipe:identity") == identity
        assert run._kernel.events is not owned
    assert run._kernel.events.closed
