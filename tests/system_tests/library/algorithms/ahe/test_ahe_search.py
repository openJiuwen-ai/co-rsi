# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
import sys
from pathlib import Path

import pytest
import yaml

from corsi.checkpoint.branch import create as create_branch
from corsi.contracts.models import ArtifactRef
from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.execution.supervisor import decode
from corsi.kernel.recipe import normalize_recipe
from corsi.orchestration.runtime import OrchestrationRuntime
from corsi.substrate.reporting import read_report
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.paths import PROJECT
from tests.support.recipe_components import Target as BaseTarget


class RoundCommitted(Exception):
    pass


class ActivationSaved(Exception):
    pass


class DiagnosisSaved(Exception):
    pass


class FirstEditSaved(Exception):
    pass


def ahe_recipe(config, tmp_path, editor_source):
    overlay = yaml.safe_load((PROJECT / "library/algorithms/ahe/recipe.yaml").read_text())
    config["orchestrator"] = overlay["orchestrator"]
    config["orchestrator"]["config"].update(max_steps=3, target_score=1, use_debugger=False)
    config["target"]["adapter"] = dict(module=__name__, name="RecoveryTarget")
    config["evaluation"]["benchmark"]["module"] = "tests.system_tests.library.algorithms.ahe.two_train_tasks"
    editor = tmp_path / "edit.py"
    editor.write_text(editor_source, encoding="utf-8")
    config["orchestrator"]["operators"]["optimize"]["config"]["agent"] = dict(
        backend="command",
        command=sys.executable,
        args=[str(editor), "{workspace}", "{prompt_file}", str(tmp_path / "agent.jsonl")],
    )
    return normalize_recipe(config, base_dir=tmp_path)


@pytest.mark.usefixtures("direct_evaluation")
def test_ahe_publishes_round_after_saved_activation(recipe_config, tmp_path, monkeypatch):
    directory = tmp_path / "run"
    recipe = ahe_recipe(
        recipe_config,
        tmp_path,
        r"""import json
import sys
from pathlib import Path

workspace, _prompt, log = map(Path, sys.argv[1:])
step = len(log.read_text().splitlines()) if log.exists() else 0
assert step < 2, "The fixture only permits the two original edits"
with log.open("a") as stream:
    print(step, file=stream)
(workspace / "solver.py").write_text("def solve():\n    return 3\n")
manifest = dict(
    failure_evidence=["train-0 trace"],
    root_cause="missing strategy",
    targeted_fix="general fix",
    changes=[dict(path="other.py" if step == 0 else "solver.py",
                  fix_tasks=["train-0"], risk_tasks=["train-1"])],
)
print("<MANIFEST>" + json.dumps(manifest) + "</MANIFEST>")
""",
    )
    edit_log = tmp_path / "agent.jsonl"
    target_log = directory / "target-calls.jsonl"
    with create_run(recipe, run_dir=directory) as run:

        def stop_after_gate(label):
            if label == "call:committed" and run._kernel.journal.get("call:attempt-1:gate:terminal"):
                raise RoundCommitted

        run._kernel.checkpoint = stop_after_gate
        with pytest.raises(RoundCommitted):
            run.run()
        archive = run._kernel.archive
        mismatch = archive.get("attempt-0:terminal")
        assert mismatch["event"]["reason"] == "AHE manifest paths differ from actual diff"
        assert archive.get("attempt-1:activate") is None
        diagnosed = OrchestrationRuntime(run._kernel).artifact(
            "attempt-1:diagnose",
            "ahe-evidence",
            required=True,
        )
        assert diagnosed["declined_edits"] == [
            {"step": 0, "problem": mismatch["event"]["reason"]},
        ]
        committed_gate = run._kernel.journal.get("call:attempt-1:gate:terminal")
    gate_prefix = {path: path.read_bytes() for path in (edit_log, target_log)}

    with resume_run(directory) as run:

        def stop_after_activation(label):
            if label == "ahe:activated":
                raise ActivationSaved

        run._kernel.checkpoint = stop_after_activation
        with pytest.raises(ActivationSaved):
            run.run()
        kernel = run._kernel
        journal, archive = kernel.journal, kernel.archive
        root, run_id = run.root_id, run.run_id
        assert archive.get("checkpoint:round:1") is not None
        assert archive.get("checkpoint:round:2") is None
        assert not (directory / "checkpoints/round-2.json").exists()
        assert journal.get("ahe:step:1") is None

        rejected = archive.get("attempt-0:terminal")
        assert rejected == mismatch
        assert rejected["event"]["status"] == "rejected_filter"
        assert rejected["event"]["reason"] == "AHE manifest paths differ from actual diff"
        assert not archive.evaluation("attempt-0:candidate-train")

        edit = decode(journal.get("attempt-1:optimize")["value"])["snapshot_id"]
        inputs = decode(journal.get("call:attempt-1:optimize:identity")["input"])
        assert inputs["ctx"].config["run_id"] == run_id
        assert inputs["parent"] == root
        candidate = kernel.snapshots.load(edit)
        # Both edits write the same bytes. Only the second declares the actual path.
        assert candidate.parent_id == root
        assert {path: file.content for path, file in candidate.files.items()} == {
            "solver.py": b"def solve():\n    return 3\n",
        }
        filter_input = decode(journal.get("call:attempt-1:filter:identity")["input"])
        assert filter_input["artifacts"]["manifest"] == ArtifactRef("attempt-1:optimize", "ahe-manifest")
        parent_view, candidate_view, _, _, filter_context = decode(journal.get("attempt-1:filter:start:0")["args"])
        assert filter_context.inputs["declared_paths"] == ["solver.py"]
        assert filter_context.inputs["candidate_values"] == dict(candidate_view.files)
        assert dict(parent_view.files) in filter_context.inputs["reference_values"]
        assert run.version_state()["current_version"] == edit
        assert run.version_state()["selected_version"] is None
        activation = archive.get("attempt-1:activate")
        retained = archive.get("attempt-1:terminal")
        assert retained["event"]["status"] == "updated"

        runtime = OrchestrationRuntime(kernel)
        manifest = runtime.artifact("attempt-1:optimize", "ahe-manifest", required=True)
        attribution = runtime.artifact("attempt-1:gate", "ahe-attribution", required=True)
        assert manifest["changes"] == [
            {"path": "solver.py", "predicted_fix_tasks": ["train-0"], "risk_tasks": ["train-1"]},
        ]
        assert attribution["changes"][0]["verdict"] == "MIXED"
        assert attribution["tasks"] == {
            "train-0": {"before": 0, "after": 1, "delta": 1, "flip": "fail_to_pass"},
            "train-1": {"before": 1, "after": 0, "delta": -1, "flip": "pass_to_fail"},
        }
        gate_terminal = journal.get("call:attempt-1:gate:terminal")
        assert gate_terminal == committed_gate and gate_terminal["status"] == "completed"

    prefix = {path: path.read_bytes() for path in (edit_log, target_log)}
    assert prefix == gate_prefix
    assert prefix[edit_log].splitlines() == [b"0", b"1"]
    calls = [json.loads(line) for line in prefix[target_log].splitlines()]
    assert [(row["snapshot"], row["split"], row["score"]) for row in calls] == [
        (root, "train", 0),
        (root, "train", 1),
        (edit, "train", 1),
        (edit, "train", 0),
    ]

    with resume_run(directory) as run:
        journal, archive = run._kernel.journal, run._kernel.archive
        write_event = journal.event

        def stop_after_round(record_id, kind, **fields):
            saved = write_event(record_id, kind, **fields)
            if record_id == "checkpoint:round:2" and kind == "checkpoint_committed":
                raise RoundCommitted
            return saved

        monkeypatch.setattr(journal, "event", stop_after_round)
        with pytest.raises(RoundCommitted):
            run.run()

        assert [row["event"]["metadata"]["checkpoint_id"] for row in archive.query(kind="checkpoint_committed")] == [
            "round:1",
            "round:2",
        ]
        assert archive.get("attempt-0:terminal") == rejected
        assert archive.get("attempt-1:terminal") == retained
        assert archive.get("attempt-1:activate") == activation
        assert journal.get("call:attempt-1:gate:terminal") == gate_terminal
        assert archive.get("attempt-2:start") is None
        round_file = directory / "checkpoints/round-2.json"
        state = decode(json.loads(round_file.read_text())["state"])
        saved = journal.get("ahe:step:1")
        assert state["current"] == saved["current_version"] == edit
        assert state["report"] == saved["evaluation_id"] == "attempt-1:candidate-train"
        assert (
            state["previous"]
            == saved["previous"]
            == {
                "optimize_call": "attempt-1:optimize",
                "gate_call": "attempt-1:gate",
                "rollback_sources": {
                    "solver.py": {"existed": True, "content": "def solve():\n    return 1\n"},
                },
            }
        )
        assert (
            state["declined"]
            == saved["declined"]
            == [
                {"step": 0, "problem": "AHE manifest paths differ from actual diff"},
            ]
        )
        assert set(state["evidence"]) == {
            "attempt-1:optimize/ahe-manifest",
            "attempt-1:gate/ahe-attribution",
        }
        assert state["evidence"]["attempt-1:gate/ahe-attribution"] == dict(
            stage="gate", train_feedback=True, value=attribution
        )
        assert state["evidence"]["attempt-1:optimize/ahe-manifest"] == dict(
            stage="optimize", train_feedback=False, value=manifest
        )
        assert run.version_state()["selected_version"] is None
        assert journal.get("call:attempt-2:optimize:identity") is None

    report = read_report(directory)
    assert len(report["attempts"]) == 2
    assert len(report["evaluations"]) == 2
    assert report["call_artifacts"]["attempt-1:gate"]
    assert all(path.read_bytes() == content for path, content in prefix.items())

    branch = tmp_path / "branch"
    origin = dict(source_run_id=run_id, checkpoint_id="round:2")
    imported = create_branch(directory, branch, selection=origin)
    assert imported["branched_from"] == origin and imported["start_round"] == 3
    assert imported["inherit"]["evaluations"] == ["ahe:baseline", "attempt-1:candidate-train"]
    moved = directory.rename(tmp_path / "moved-source")
    (tmp_path / "seed").rename(tmp_path / "moved-seed")
    with resume_run(branch) as run:

        def stop_after_diagnosis(label):
            if label == "diagnose:saved":
                raise DiagnosisSaved

        run._kernel.checkpoint = stop_after_diagnosis
        with pytest.raises(DiagnosisSaved):
            run.run()
        journal = run._kernel.journal
        key = "attempt-2:diagnose"
        identity = decode(journal.get(f"call:{key}:identity")["input"])
        assert identity["artifacts"] == {
            "previous_manifest": ArtifactRef("attempt-1:optimize", "ahe-manifest"),
            "previous_attribution": ArtifactRef("attempt-1:gate", "ahe-attribution"),
        }
        assert identity["report"]["evaluation_id"] == "attempt-1:candidate-train"
        assert identity["report"]["snapshot_id"] == edit
        diagnosis = decode(journal.get(key)["value"])
        assert diagnosis.parent_snapshot_id == edit
        evidence = OrchestrationRuntime(run._kernel).artifact(key, "ahe-evidence", required=True)
        assert evidence["previous_change_evaluation"] == dict(
            attribution,
            manifest=manifest,
            rollback_sources=saved["previous"]["rollback_sources"],
        )
        assert evidence["declined_edits"] == saved["declined"]
        summary = json.loads(diagnosis.summary)
        assert summary["previous_change_evaluation"] == evidence["previous_change_evaluation"]
        assert summary["declined_edits"] == evidence["declined_edits"]
        assert journal.get("call:attempt-1:optimize:identity") is None
        assert journal.get("call:attempt-1:gate:identity") is None
        assert journal.get("call:attempt-2:diagnose:terminal") is None
        assert journal.get("call:attempt-2:optimize:identity") is None

    assert not (branch / "target-calls.jsonl").exists()
    assert (moved / target_log.name).read_bytes() == prefix[target_log]
    assert edit_log.read_bytes() == prefix[edit_log]


@pytest.mark.usefixtures("direct_evaluation")
def test_ahe_malformed_manifest_reaches_next_diagnosis(recipe_config, tmp_path):
    recipe = ahe_recipe(
        recipe_config,
        tmp_path,
        r"""import json
import sys
from pathlib import Path

workspace, prompt, log = map(Path, sys.argv[1:])
with log.with_suffix(".calls").open("a") as calls:
    calls.write("edit\n")
if log.exists():
    assert log.read_text() == "malformed delivery\n"
    log.with_suffix(".prompt").write_text(prompt.read_text())
    (workspace / "solver.py").write_text("def solve():\n    return 3\n")
    manifest = dict(
        failure_evidence=["train-0 trace"], root_cause="missing strategy",
        targeted_fix="general fix",
        changes=[dict(path="solver.py", fix_tasks=["train-0"], risk_tasks=["train-1"])],
    )
    print("<MANIFEST>" + json.dumps(manifest) + "</MANIFEST>")
else:
    (workspace / "solver.py").write_text("def solve():\n    return 99\n")
    log.write_text("malformed delivery\n")
    print("<MANIFEST>invalid JSON</MANIFEST>")
""",
    )
    directory = tmp_path / "run"
    diagnosis = "attempt-1:diagnose"
    reason = "manifest is not valid JSON"
    with create_run(recipe, run_dir=directory) as run:

        def stop_at_first_edit(label):
            if label == "optimize:saved" and run._kernel.journal.get("attempt-0:optimize") is not None:
                raise FirstEditSaved

        run._kernel.checkpoint = stop_at_first_edit
        with pytest.raises(FirstEditSaved):
            run.run()
        saved = run._kernel.journal.get("attempt-0:optimize")
        assert OrchestrationRuntime(run._kernel).artifact(
            "attempt-0:optimize",
            "ahe-declined",
            required=True,
        ) == {"problem": reason}
        assert run._kernel.journal.get("call:attempt-1:diagnose:identity") is None
    assert (tmp_path / "agent.calls").read_text().splitlines() == ["edit"]

    with resume_run(directory) as run:
        kernel = run._kernel
        journal = kernel.journal

        def observe_edit_then_stop_at_activation(label):
            if label == "optimize:saved" and journal.get("attempt-1:optimize") is not None:
                assert journal.get("call:attempt-1:filter:identity") is None
                assert run.version_state()["current_version"] == run.root_id
                assert [node["snapshot_id"] for node in run.candidates() if node.get("snapshot_id")] == [run.root_id]
                assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 2
            if label == "ahe:activated":
                raise ActivationSaved

        kernel.checkpoint = observe_edit_then_stop_at_activation
        with pytest.raises(ActivationSaved):
            run.run()
        assert journal.get("attempt-0:optimize") == saved

        runtime = OrchestrationRuntime(kernel)
        assert runtime.artifact("attempt-0:optimize", "ahe-declined", required=True) == {
            "problem": reason,
        }
        terminal = kernel.archive.get("attempt-0:terminal")["event"]
        assert (terminal["status"], terminal["reason"]) == ("no_change", reason)
        assert terminal["parent"]["snapshot_id"] == run.root_id
        assert journal.get("call:attempt-0:filter:identity") is None
        assert not kernel.archive.evaluation("attempt-0:candidate-train")
        evidence = runtime.artifact(diagnosis, "ahe-evidence", required=True)
        declined = [{"step": 0, "problem": reason}]
        assert evidence["declined_edits"] == declined
        result = decode(journal.get(diagnosis)["value"])
        assert result.parent_snapshot_id == run.root_id
        assert json.loads(result.summary)["declined_edits"] == declined
        activation = kernel.archive.get("attempt-1:activate")
        current = run.version_state()["current_version"]
        assert journal.get("ahe:step:1") is None
        assert activation is not None and current != run.root_id

    assert (tmp_path / "agent.jsonl").read_text() == "malformed delivery\n"
    assert (tmp_path / "agent.calls").read_text().splitlines() == ["edit", "edit"]
    assert reason in (tmp_path / "agent.prompt").read_text()
    assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 4

    editor_calls = (tmp_path / "agent.calls").read_bytes()
    target_calls = (directory / "target-calls.jsonl").read_bytes()
    assert editor_calls.splitlines() == [b"edit", b"edit"]
    with resume_run(directory) as run:
        kernel = run._kernel
        key = "attempt-2:diagnose"

        def stop_at_diagnosis(label):
            if label == "diagnose:saved" and kernel.journal.get(key) is not None:
                raise DiagnosisSaved

        kernel.checkpoint = stop_at_diagnosis
        with pytest.raises(DiagnosisSaved):
            run.run()
        assert kernel.archive.get("attempt-1:activate") == activation
        assert kernel.journal.get("ahe:step:1")["current_version"] == current
        result = decode(kernel.journal.get(key)["value"])
        assert result.parent_snapshot_id == current
        evidence = OrchestrationRuntime(kernel).artifact(key, "ahe-evidence", required=True)
        assert evidence["declined_edits"] == json.loads(result.summary)["declined_edits"] == declined
        assert kernel.journal.get("call:attempt-2:optimize:identity") is None
    assert (tmp_path / "agent.calls").read_bytes() == editor_calls
    assert (directory / "target-calls.jsonl").read_bytes() == target_calls


class RecoveryTarget(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        text = (
            SnapshotStore(directory, FileRules(lambda _: True, "test"))
            .load(snapshot_id)
            .files["solver.py"]
            .content.decode()
        )
        if not (task.split == "train"):
            raise AssertionError("AHE must never score Gate or Test")
        score = int(("return 1" not in text) if task.task_id == "train-0" else "return 3" not in text)
        with (directory / "target-calls.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(dict(snapshot=snapshot_id, split=task.split, score=score)) + "\n")
        return dict(status="completed", output=score, elapsed=0.01)
