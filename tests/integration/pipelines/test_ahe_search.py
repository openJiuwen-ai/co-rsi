# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
import sys

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.execution.supervisor import decode
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.reporting import read_report
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.paths import PROJECT


# Both protocol classes retain an activation recovery; shared mutation/Gate
# windows need one representative each, after the same valid edit.
@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize(
    "invalid_delivery,boundary",
    [
        ("malformed", "optimize:saved"),
        ("malformed", "ahe:activated"),
        ("mismatch", "gate:committed"),
        ("mismatch", "ahe:activated"),
    ],
)
def test_ahe_declines_then_keeps_harm_and_resumes_without_reediting(
    recipe_config, tmp_path, boundary, invalid_delivery
):
    mixed = invalid_delivery == "mismatch" and boundary == "ahe:activated"
    first_edit, second_edit = (3, 2) if mixed else (2, 3)
    final_attribution = "INEFFECTIVE" if mixed else "HARMFUL"
    config = recipe_config
    overlay = yaml.safe_load((PROJECT / "library/recipes/ahe.yaml").read_text(encoding="utf-8"))
    config["orchestrator"] = overlay["orchestrator"]
    config["orchestrator"]["config"] = dict(
        overlay["orchestrator"]["config"], max_steps=4, target_score=2.0
    )
    config["target"]["adapter"] = dict(module="tests.support.ahe_search", name="Target")
    config["evaluation"]["benchmark"]["module"] = "tests.support.ahe_search"
    log, agent = tmp_path / "agent.jsonl", tmp_path / "edit.py"
    agent.write_text(
        """import json,sys
from pathlib import Path
workspace,prompt_file,log=map(Path,sys.argv[1:])
prompt=prompt_file.read_text()
step=len(log.read_text().splitlines()) if log.exists() else 0
with log.open('a') as stream: stream.write(json.dumps(prompt)+'\\n')
if step==0:
 (workspace/'solver.py').write_text('def solve():\\n    return 99\\n')
 FIRST_DELIVERY
else:
 assert DECLINE_REASON in prompt
 if step<3:
  if step==2 and MIXED:
   assert 'MIXED' in prompt and 'return 1' in prompt
  (workspace/'solver.py').write_text('def solve():\\n    return '+str(FIRST_EDIT if step==1 else SECOND_EDIT)+'\\n')
  (workspace/'__pycache__').mkdir(exist_ok=True)
  (workspace/'__pycache__'/'runtime.pyc').write_bytes(b'cache')
 else:
  assert FINAL_ATTRIBUTION in prompt and 'rollback_sources' in prompt and 'return FIRST_EDIT' in prompt
 print('<MANIFEST>'+json.dumps(dict(failure_evidence=['train-0 trace'],root_cause='missing strategy',
 targeted_fix='general fix',changes=[dict(path='solver.py',fix_tasks=['train-0'],risk_tasks=['train-1'])]))+'</MANIFEST>')
""".replace(
            "FIRST_DELIVERY",
            "print('malformed manifest')"
            if invalid_delivery == "malformed"
            else "print(json.dumps(dict(failure_evidence=[],root_cause='cause',targeted_fix='fix',changes=[dict(path='other.py')])))",
        )
        .replace(
            "DECLINE_REASON",
            repr(
                "manifest is not valid JSON"
                if invalid_delivery == "malformed"
                else "Declared paths differ from actual changes"
            ),
        )
        .replace("if step==2 and MIXED", f"if step==2 and {mixed}")
        .replace("FIRST_EDIT", str(first_edit))
        .replace("SECOND_EDIT", str(second_edit))
        .replace("FINAL_ATTRIBUTION", repr(final_attribution)),
        encoding="utf-8",
    )
    config["orchestrator"]["operators"]["optimize"]["config"]["agent"] = dict(
        backend="command",
        command=sys.executable,
        args=[str(agent), "{workspace}", "{prompt_file}", str(log)],
    )
    directory = tmp_path / "run"

    def checkpoint(label):
        if label == boundary and log.exists() and len(log.read_text().splitlines()) == 2:
            raise RuntimeError("interrupt AHE")

    parsed = normalize_recipe(config, base_dir=tmp_path, components=False)
    with create_run(parsed, run_dir=directory) as run:
        root = run.root_id
        run._kernel.checkpoint = checkpoint
        with pytest.raises(RuntimeError, match="interrupt AHE"):
            run.run()
        assert len(log.read_text().splitlines()) == 2
        mutation = run._kernel.journal.get("call:attempt-0:optimize:identity")
        assert decode(mutation["input"])["ctx"].config["run_id"] == run.run_id
        if boundary == "ahe:activated":
            assert run.version_state()["current_version"] != root
        else:
            assert run.version_state()["current_version"] == root
        assert run.version_state()["selected_version"] is None
    with resume_run(directory) as run:
        result = run.run()
        updated = run.candidates(status="updated")
        declined = run.candidates(status="no_change")
        assert len(updated) == 2 and len(declined) == (2 if invalid_delivery == "malformed" else 1)
        rejected = run.candidates(status="rejected_filter")
        assert len(rejected) == (1 if invalid_delivery == "mismatch" else 0)
        assert updated[1]["parent_snapshot_id"] == updated[0]["snapshot_id"]
        assert result["selected_version"] == updated[-1]["snapshot_id"]
        assert run.version_state()["current_version"] == result["selected_version"]
        assert not run._kernel.archive.query(stage="select")
        assert run._kernel.config["fixed_operator_stages"] == ["gate"]
        assert run._kernel.config["operators"]["gate"]["name"] == "AHEAttributionGate"
        published = read_report(directory)
        journal = run._kernel.journal
        call = journal.get("call:attempt-1:filter:identity")
        assert decode(call["input"])["artifacts"]["manifest"].call_key == "attempt-1:optimize"
        args = decode(journal.get("attempt-1:filter:start:0")["args"])
        assert args[-1].inputs == {"declared_paths": ["solver.py"]}
        refs = published["call_artifacts"]["attempt-2:gate"]
        attribution = json.loads((directory / refs[0]["path"]).read_text())
        assert attribution["changes"][0]["verdict"] == final_attribution
        if mixed:
            refs = published["call_artifacts"]["attempt-1:gate"]
            attribution = json.loads((directory / refs[0]["path"]).read_text())
            assert attribution["changes"][0]["verdict"] == "MIXED"
        assert (
            next(
                call
                for call in run._kernel.archive.query(kind="stage_result", stage="gate")
                if call["event"]["attempt_id"] == "attempt-2"
            )["event"]["reason"]
            == f"Retained evaluated AHE edit (1 {final_attribution})"
        )
    store = SnapshotStore(directory, FileRules(lambda _: True, "test"))
    final = store.load(result["selected_version"])
    assert f"return {second_edit}" in final.files["solver.py"].content.decode()
    assert set(final.files) == {"solver.py"}
    calls = [
        json.loads(line) for line in (directory / "target-calls.jsonl").read_text().splitlines()
    ]
    assert len(calls) == 6  # two tasks: baseline + two valid candidates, no parent reruns
    assert len(log.read_text().splitlines()) == 4
    messages = (tmp_path / "model.jsonl").read_text().splitlines()
    assert len(messages) == 12  # per-task debugger + overview for each edit attempt
    assert "train-0" in json.loads(json.loads(messages[0])[1]["content"])["evidence"]
    with resume_run(directory) as run:
        assert run.run() == result
    assert len(log.read_text().splitlines()) == 4
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 12

    if (invalid_delivery, boundary) == ("malformed", "optimize:saved"):
        from corsi.checkpoint.branch import create

        output = tmp_path / "branch"
        create(directory, output, selection=dict(source_run_id=result["run_id"], checkpoint_id="round:3"))
        directory.rename(tmp_path / "moved-source")
        with resume_run(output) as run:
            branched = run.run()
            assert branched["selected_version"] == result["selected_version"]
            started = run._kernel.archive.query(kind="attempt_started")
            assert [entry["event"]["attempt_id"] for entry in started] == ["attempt-3"]
        natural_prompt, branch_prompt = map(json.loads, log.read_text().splitlines()[-2:])
        assert "HARMFUL" in natural_prompt and "HARMFUL" in branch_prompt


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize(
    "direction,baseline,candidate",
    [
        ("maximize", 1, 2),
        ("minimize", 2, 1),
    ],
)
@pytest.mark.parametrize(
    "threshold_case,expected_reason,expected_attempts",
    [
        ("baseline_equal", "target_score", 0),
        ("candidate_equal", "target_score", 1),
        ("unmet", "max_steps", 1),
    ],
)
def test_ahe_uses_primary_direction_after_committed_reports(
    recipe_config,
    tmp_path,
    direction,
    baseline,
    candidate,
    threshold_case,
    expected_reason,
    expected_attempts,
):
    config = recipe_config
    maximize = direction == "maximize"
    scores = {
        "baseline_equal": 0.5 if maximize else 1,
        "candidate_equal": 1 if maximize else 0.5,
        "unmet": 1.1 if maximize else 0.4,
    }
    source = tmp_path / config["target"]["source"]
    (source / "solver.py").write_text(f"def solve():\n    return {baseline}\n")
    overlay = yaml.safe_load((PROJECT / "library/recipes/ahe.yaml").read_text())
    config["orchestrator"] = overlay["orchestrator"]
    config["orchestrator"]["config"].update(
        max_steps=1, target_score=scores[threshold_case], use_debugger=False
    )
    config["target"]["adapter"] = dict(module="tests.support.ahe_search", name="Target")
    config["evaluation"]["benchmark"].update(
        module="tests.support.ahe_search", name="Benchmark" if maximize else "MinimizeBenchmark"
    )
    manifest = dict(
        failure_evidence=["Train feedback"],
        root_cause="Existing rule",
        targeted_fix="New rule",
        changes=[dict(path="solver.py", fix_tasks=[], risk_tasks=[])],
    )
    script = tmp_path / "edit.py"
    solver_text = f"def solve():\n    return {candidate}\n"
    script.write_text(
        "from pathlib import Path\nimport sys\n"
        f"(Path(sys.argv[1]) / 'solver.py').write_text({solver_text!r})\n"
        f"print({'<MANIFEST>' + json.dumps(manifest) + '</MANIFEST>'!r})\n"
    )
    config["orchestrator"]["operators"]["optimize"]["config"]["agent"] = dict(
        backend="command",
        command=sys.executable,
        args=[str(script), "{workspace}", "{prompt_file}"],
    )
    directory = tmp_path / "run"
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        result = run.run()
        assert result["reason"] == expected_reason
        assert result["selected_version"] == run.version_state()["current_version"]
        assert (result["selected_version"] != run.root_id) == bool(expected_attempts)
    report = read_report(directory)
    assert len(report["attempts"]) == expected_attempts
    assert len(report["evaluations"]) == 1 + expected_attempts
    assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 2 * (
        1 + expected_attempts
    )
    if expected_attempts:
        assert report["call_artifacts"]["attempt-0:gate"]
