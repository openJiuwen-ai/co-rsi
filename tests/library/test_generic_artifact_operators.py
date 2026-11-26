# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Core task-context, multi-role, and managed-worker behavior, without paid calls."""

import hashlib
import json
import os
import sys
from argparse import Namespace
from types import SimpleNamespace

import pytest

from corsi.contracts.interfaces import DiagnoseContext, OptimizeContext
from corsi.contracts.models import ScopeView
from corsi.substrate.evaluation.evaluator import Evaluator, Task
from library.operators.diagnose.artifact import ArtifactAgentDiagnoser, ArtifactDiagnoser
from library.operators.optimize.artifact import ArtifactAgent, ArtifactPatch
from tests.support.evaluation import Benchmark, Target
from tests.support.paths import PROJECT


class Candidate:
    def __init__(self, files):
        self.files = dict(files)

    def list_paths(self):
        return tuple(self.files)

    def read_bytes(self, path):
        return self.files[path]

    def access(self, path):
        return "readonly" if path.startswith("context/") else "editable"

    def write_bytes(self, path, content):
        if self.access(path) != "editable":
            raise ValueError("readonly")
        self.files[path] = content

    def delete(self, path):
        del self.files[path]


@pytest.mark.parametrize(
    "path,knowledge",
    [
        ("paper.tex", "Only use frozen evidence."),
        ("kernel.cpp", "Preserve kernel input/output interfaces."),
    ],
)
def test_same_diagnosis_patch_and_evaluator_use_task_owned_context(path, knowledge):
    candidate = Candidate(
        {
            path: b"old",
            "context/KNOWLEDGE.md": knowledge.encode(),
            "context/task.json": json.dumps({"objective": "Improve this task"}).encode(),
        }
    )
    seen, records = [], {}

    class Model:
        async def invoke(self, *, messages):
            data = json.loads(messages[-1]["content"])
            seen.append(data)
            if "components" in data:
                output = {"summary": "Edit the indicated source", "findings": []}
            else:
                output = {"operations": [{"op": "write", "path": path, "content": "improved"}]}
            return SimpleNamespace(content=json.dumps(output))

    model = Model()
    rollout = dict(split="train", snapshot_id="parent", items=[])
    diagnosis = ArtifactDiagnoser().diagnose(
        ScopeView("parent", candidate.files),
        rollout,
        DiagnoseContext(call_id="diagnose", model=model, record=records.__setitem__),
    )
    ArtifactPatch().optimize(
        candidate,
        diagnosis,
        OptimizeContext(call_id="optimize", model=model, record=records.__setitem__),
    )
    assert candidate.files[path] == b"improved"
    assert all(
        data["knowledge"] == knowledge and data["task"]["objective"] == "Improve this task"
        for data in seen
    )
    benchmark, target, events = Benchmark(), Target(), []
    evaluator = Evaluator((Task("one", "one", "train", {}),), target, benchmark, events.append)
    result = evaluator.evaluate(
        run_id="run", evaluation_id="eval", snapshot_id="candidate", split="train"
    )
    assert target.calls == ["one"] and benchmark.calls == 1
    assert result["metrics"] == {"score": 0}


def test_agent_count_mismatch_is_rejected_before_model_execution():
    from library.operators._artifact_task import roles

    task = {
        "agents": [
            {"id": name, "objective": name, "editable": [name + ".py"]} for name in ("a", "b")
        ]
    }
    with pytest.raises(ValueError, match="num_agents must match"):
        roles({"context/task.json": json.dumps(task).encode()}, num_agents=4)


def test_restored_tetris_directions_and_parent_policies_match_original():
    from library.operators._artifact_task import roles

    root = PROJECT / "examples/artifact_optimization/tasks/tetris_legacy_six"
    files = {
        p.relative_to(root).as_posix(): p.read_bytes()
        for folder in ("agents", "context")
        for p in (root / folder).rglob("*")
        if p.is_file()
    }
    source = json.loads(files["context/reference/provenance.json"])
    # The archived digests identify the source before repository copyright headers.
    notice = b"Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.\n"
    py_header = b"# coding: utf-8\n# " + notice
    js_header = b"// " + notice
    for path, original_digest in source["files"].items():
        if path.endswith(".py"):
            patch = source["runtime_patches"].get(path)
            expected_digest = patch["sha256"] if patch else original_digest
            assert files[path].startswith(py_header)
            assert hashlib.sha256(files[path][len(py_header):]).hexdigest() == expected_digest
    expected = {"expectimax", "monte-carlo", "tactics", "adaptive", "distillation", "self-play"}
    task = json.loads(files["context/task.json"])
    assert task["num_agents"] == 6 and {r["id"] for r in task["agents"]} == expected
    for role in task["agents"]:
        assert source["directions"][role["id"]] in files[role["objective_file"]].decode()
        assert (
            hashlib.sha256(files[f"agents/{role['id']}/policy.mjs"].removeprefix(js_header)).hexdigest()
            == source["policies"][role["id"]]["initial_sha256"]
        )
    resolved = roles(files, 6)
    assert len(resolved) == 6
    assert all(source["directions"][role["id"]] in role["objective"] for role in resolved)


@pytest.mark.skipif(os.name != "posix", reason="Managed Agent process supervision requires POSIX")
def test_generic_diagnosis_and_optimizer_use_existing_managed_worker(tmp_path):
    worker = tmp_path / "worker.py"
    worker.write_text(
        """import sys
from pathlib import Path
prompt=Path(sys.argv[1]).read_text()
workspace=Path(sys.argv[2])
assert "TASK CONTEXT" in prompt and "domain knowledge" in prompt
if "PLATFORM_DIAGNOSIS" in prompt or "Platform diagnosis rules" in prompt:
    report=workspace/".diagnosis/REPORT.md"
    assert report.is_file() and report.read_bytes() == b""
    report.write_text("Use the task's knowledge to improve main.py")
else:
    (workspace/"main.py").write_text("improved")
""",
        encoding="utf-8",
    )
    config = dict(
        agent=dict(
            backend="command",
            command=sys.executable,
            args=[str(worker), "{prompt_file}", "{workspace}"],
        )
    )
    files = {"main.py": b"old", "context/KNOWLEDGE.md": b"domain knowledge"}
    records = {}
    diagnosis = ArtifactAgentDiagnoser(**config).diagnose(
        ScopeView("parent", files),
        dict(split="train", snapshot_id="parent", items=[]),
        DiagnoseContext(call_id="diagnosis", record=records.__setitem__),
    )
    assert "knowledge" in diagnosis.summary and files["main.py"] == b"old"
    candidate = Candidate(files)
    ArtifactAgent(**config).optimize(
        candidate, diagnosis, OptimizeContext(call_id="modify", record=records.__setitem__)
    )
    assert candidate.files["main.py"] == b"improved"


def test_diagnosis_report_is_writable_with_existing_file_only_tools():
    import asyncio
    from library.operators.diagnose.agentic_diagnoser import _DiagnosisWorkspace, AgenticDiagnoser
    from corsi.adapters.workers.agentic.workspace import staging
    from corsi.agents.miniagent.resources.runtime.workspace import WorkspaceBundle
    from corsi.agents.miniagent.resources.tools.files import attach
    from corsi.contracts.validation import InvalidOperatorOutput

    parent = ScopeView("parent", {"main.tex": b"unchanged"})
    workspace = _DiagnosisWorkspace(parent)
    assert workspace.access("main.tex") == "readonly"
    assert workspace.access(workspace.report_path) == "editable"
    with staging(workspace.files, 1024 * 1024) as (_, directory, state):
        bundle = WorkspaceBundle(directory, "")
        attach(bundle, directory, editable_paths=[workspace.report_path])
        with pytest.raises(ValueError, match="existing file in the edit list"):
            asyncio.run(
                bundle.tools["write_file"].call(dict(path="main.tex", content="forbidden"), None)
            )
        asyncio.run(
            bundle.tools["write_file"].call(
                dict(path=workspace.report_path, content="Located diagnosis"), None
            )
        )
        workspace.write_bytes(
            workspace.report_path, (directory / workspace.report_path).read_bytes()
        )
        assert (directory / "main.tex").read_bytes() == b"unchanged"
    assert (
        AgenticDiagnoser()
        .parse_report(workspace.read_bytes(workspace.report_path).decode(), parent, {}, None)
        .summary
        == "Located diagnosis"
    )
    assert parent.files == {"main.tex": b"unchanged"}
    with pytest.raises(InvalidOperatorOutput, match='did not deliver'):
        AgenticDiagnoser().parse_report('', parent, {}, None)
@pytest.mark.parametrize("mode", ["distill", "self-play"])
def test_tetris_training_rejects_missing_feature_rows(mode, tmp_path, monkeypatch):
    pytest.importorskip("torch")
    arena = (
        PROJECT
        / "examples/artifact_optimization/tasks/tetris_legacy_six/context/tools/tetris_arena"
    )
    monkeypatch.syspath_prepend(str(arena))
    import learning

    args = Namespace(
        mode=mode,
        output=tmp_path / "output",
        policy=tmp_path / "policy.mjs",
        engine=tmp_path / "engine.mjs",
        teacher=tmp_path / "policy.mjs" if mode == "distill" else None,
        opponents=[],
        checkpoint=None,
        episodes=1,
        epochs=1,
        threads=1,
        seed=1,
    )
    args.policy.write_text("export function decide() { return 0; }")
    args.engine.write_text("")
    decisions = [{"player": "p0", "index": 0}, {"player": "p0", "index": 0}]
    game = {
        "invalid": [],
        "decisions": decisions,
        "record": {"durationTicks": 6, "result": {"winnerId": "p0"}},
        "eliminations": {f"p{i}": i if i else None for i in range(6)},
    }

    def features_for_one_decision(actual_decisions):
        assert actual_decisions == decisions
        return [[[0.0] * 7]]

    monkeypatch.setattr(learning, "match", lambda *_: game)
    monkeypatch.setattr(learning, "feature_rows", features_for_one_decision)

    with pytest.raises(ValueError, match="zip.*longer"):
        learning.execute(args)

    report = json.loads((args.output / "report.json").read_text())
    assert report["complete"] is False
    assert report["losses"] == []
    assert not (args.output / "dataset.json").exists()

