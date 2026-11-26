# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.execution.supervisor import decode
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from library.operators._shared.ace.playbook import MARKER
from tests.support.paths import PROJECT


def ace_recipe(recipe_config, tmp_path, mode):
    config = recipe_config
    overlay = yaml.safe_load((PROJECT / "library/recipes/ace.yaml").read_text())
    config["orchestrator"] = overlay["orchestrator"]
    config["orchestrator"]["config"] = dict(
        overlay["orchestrator"]["config"], mode=mode, eval_steps=1
    )
    path = "prompts/system.md"
    seed = tmp_path / "seed" / path
    seed.parent.mkdir(parents=True)
    original = (
        "Keep native behavior" + MARKER + "[prob-00001] helpful=0 harmful=0 :: Check inputs\n"
    )
    seed.write_text(original)
    config["target"]["include"] = [path]
    config["scope"]["editable"] = [path]
    config["target"]["adapter"] = dict(module="tests.support.ace_search", name="Target")
    config["evaluation"]["benchmark"]["module"] = "tests.support.ace_search"
    config["worker"]["client"] = dict(module="tests.support.ace_search", name="Model")
    return config


@pytest.mark.parametrize("mode", ["offline", "online"])
# Mutation persistence is shared; activation/current-version state is ACE-specific.
@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize("boundary", ["ace:activated", "diagnosis:delivered"])
def test_ace_keeps_learning_versions_and_selects_by_mode(recipe_config, tmp_path, mode, boundary):
    config = ace_recipe(recipe_config, tmp_path, mode)
    path = "prompts/system.md"
    directory = tmp_path / "run"

    def checkpoint(label):
        if label == boundary:
            raise RuntimeError("interrupt after current version update")

    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        root = run.root_id

        def stop(label):
            if boundary == "diagnosis:delivered" and label == "call:committed":
                if (
                    run._kernel.journal.get("call:attempt-0-reflection-1:diagnose:terminal")
                    is not None
                ):
                    assert run._kernel.journal.get("call:attempt-0-tally:optimize:identity") is None
                    checkpoint(boundary)
            checkpoint(label)

        run._kernel.checkpoint = stop
        with pytest.raises(RuntimeError, match="interrupt after current"):
            run.run()
        if boundary == "ace:activated":
            assert run.version_state()["current_version"] != root
        else:
            assert run.version_state()["current_version"] == root
        assert run.version_state()["selected_version"] is None
    with resume_run(directory) as run:
        result = run.run()
        updated = run.candidates(status="updated")
        assert len(updated) == 4
        latest = updated[-1]["snapshot_id"]
        assert result["selected_version"] == (root if mode == "offline" else latest)
        assert run.version_state()["selected_version"] == result["selected_version"]
        assert run.version_state()["current_version"] == latest
        archive = run._kernel.archive
        assert set(run._kernel.operators) == {"diagnose", "filter", "optimize", "rollout"}
        assert not archive.query(stage="select") and not archive.query(stage="gate")
        source = decode(run._kernel.journal.get("call:attempt-0-curate:optimize:identity")["input"])
        assert source["diagnosis"].parent_snapshot_id == root
        assert source["parent"] == updated[0]["snapshot_id"]
        assert source["artifacts"]["reflection"].call_key == "attempt-0-reflection-1:diagnose"
        assert source["inputs"]["operation"] == "curate"
        original = EvaluationRecorder(archive).load("attempt-0-reflection-0:train")[-1]["report"][
            "conditions"
        ]
        reflected = EvaluationRecorder(archive).load("attempt-0-reflection-1:train")[-1]["report"][
            "conditions"
        ]
        assert reflected["tasks"] == original["tasks"]
        assert reflected["execution_inputs"][0][0] == original["tasks"][0][0]
        assert "execution_inputs" not in original
    store = SnapshotStore(directory, FileRules(lambda _: True, "test"))
    learned = store.load(latest).files[path].content.decode()
    assert learned.startswith("Keep native behavior" + MARKER)
    assert "helpful=2" in learned and "lesson-1" in learned and "lesson-2" in learned
    calls = [
        json.loads(line) for line in (directory / "target-calls.jsonl").read_text().splitlines()
    ]
    assert sum(c["split"] == "train" for c in calls) == 4  # initial + reflection retry per task
    if mode == "online":
        assert all(c["split"] == "train" for c in calls)
        assert result["online_score"] == 0 and result["online_tasks"] == 2
    else:
        assert sum(c["split"] == "val" for c in calls) == 3
    messages = (tmp_path / "model.jsonl").read_text().splitlines()
    assert len(messages) == 6
    initial = json.loads(json.loads(messages[0])[1]["content"])
    assert "Question" in initial["evidence"]
    with resume_run(directory) as run:
        assert run.run() == result
    assert (tmp_path / "model.jsonl").read_text().splitlines() == messages


@pytest.mark.usefixtures("local_component_checks")
def test_first_rollout_failure_retains_ace_attempt_parent(recipe_config, tmp_path):
    config = ace_recipe(recipe_config, tmp_path, "online")
    config["orchestrator"]["config"]["max_steps"] = 1
    config["orchestrator"]["operators"]["rollout"] = dict(
        module="tests.support.ace_search", name="FailingRollout"
    )
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
        root = run.root_id
        assert result["selected_version"] == root
        (node,) = run.candidates(status="failed")
        assert node["parent_snapshot_id"] == root
        assert set(node["stages"]) == {"rollout"}
        start = run._kernel.archive.get("attempt-0-reflection-0:start")["event"]
        assert start["parent"]["snapshot_id"] == root


@pytest.mark.usefixtures("local_component_checks")
def test_ace_reuses_committed_reflection_after_source_change(recipe_config, tmp_path, monkeypatch):
    from pathlib import Path

    from corsi.substrate.storage.archive import Archive
    from library.operators._shared.ace import playbook

    config = ace_recipe(recipe_config, tmp_path, "online")
    directory = tmp_path / "run"
    originals = {}
    write_artifact = Archive.write_json_artifact

    def previous_writer(archive, relative, content):
        if isinstance(content, dict) and {"stage", "role", "input", "implementation"} <= content.keys():
            binding = dict(content["implementation"], source_sha256="a" * 64)
            artifact = write_artifact(archive, relative, dict(content, implementation=binding))
            path = archive.directory / artifact["path"]
            originals[path] = path.read_bytes()
            return artifact
        return write_artifact(archive, relative, content)

    with monkeypatch.context() as previous, create_run(
        normalize_recipe(config, base_dir=tmp_path), run_dir=directory
    ) as run:
        previous.setattr(Archive, "write_json_artifact", previous_writer)

        def stop(label):
            if label == "ace:activated":
                raise RuntimeError("interrupt after activation")

        run._kernel.checkpoint = stop
        with pytest.raises(RuntimeError, match="interrupt after activation"):
            run.run()

    log = tmp_path / "model.jsonl"
    committed = log.read_bytes().splitlines()
    original_read = Path.read_bytes
    playbook_source = Path(playbook.__file__).resolve()

    def changed_source(path):
        data = original_read(path)
        return data + b"\n# changed since activation\n" if path == playbook_source else data

    monkeypatch.setattr(Path, "read_bytes", changed_source)
    with resume_run(directory) as run:
        assert run.run()["reason"] == "stream_finished"
    requests = log.read_bytes().splitlines()
    assert requests[:len(committed)] == committed
    assert all(requests.count(request) == 1 for request in committed)
    assert originals and all(path.read_bytes() == value for path, value in originals.items())
