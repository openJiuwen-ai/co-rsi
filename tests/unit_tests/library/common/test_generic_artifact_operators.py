# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Core task-context, multi-role, and managed-worker behavior, without paid calls."""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

import pytest

from corsi.contracts.benchmark import Task
from corsi.contracts.interfaces import DiagnoseContext, OptimizeContext
from corsi.contracts.models import DiagnosisReport, ScopeView
from corsi.substrate.evaluation.evaluator import Evaluator
from library.common.operators.diagnose.artifact import ArtifactAgentDiagnoser, ArtifactDiagnoser
from library.common.operators.optimize.artifact import ArtifactAgent, ArtifactPatch
from library.common.operators.optimize.artifact_single import (
    ArtifactSingleAgent,
    ArtifactSinglePatch,
    ArtifactSingleSession,
)
from tests.unit_tests.adapters.workers.continuous_session.session_inputs import config as session_config
from tests.support.benchmark import evaluation_prepared
from tests.support.evaluation import Benchmark, Target
from tests.support.paths import PROJECT


class Candidate:
    parent_id = "0" * 64

    def __init__(self, files):
        self.files = dict(files)

    def list_paths(self):
        return tuple(self.files)

    def read_bytes(self, path):
        return self.files[path]

    @staticmethod
    def access(path):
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
    tasks = (Task("one", "one", "train", {}),)
    evaluator = Evaluator(
        tasks, target, benchmark, events.append, prepared=evaluation_prepared(benchmark, tasks)
    )
    result = evaluator.evaluate(
        run_id="run", evaluation_id="eval", snapshot_id="candidate", split="train"
    )
    assert target.calls == ["one"] and benchmark.calls == 1
    assert result["metrics"] == {"score": 0}


def test_agent_count_mismatch_is_rejected_before_model_execution():
    from library.common.operators._artifact_task import roles

    task = {
        "agents": [
            {"id": name, "objective": name, "editable": [name + ".py"]} for name in ("a", "b")
        ]
    }
    with pytest.raises(ValueError, match="num_agents must match"):
        roles({"context/task.json": json.dumps(task).encode()}, num_agents=4)


def test_tetris_resolves_six_directions_and_parent_policy_paths():
    from library.common.operators._artifact_task import roles

    root = PROJECT / "examples/artifact_optimization/tasks/tetris_legacy_six"
    files = {}
    for folder in (root / "agents", root / "context"):
        for path in folder.rglob("*"):
            if path.is_file():
                files[path.relative_to(folder.parent).as_posix()] = path.read_bytes()
    source = json.loads((root / "context/reference/provenance.json").read_bytes())
    expected = {"expectimax", "monte-carlo", "tactics", "adaptive", "distillation", "self-play"}
    assert json.loads(files["context/task.json"])["num_agents"] == 6
    resolved = roles(files, access=Candidate.access)
    assert {role["id"] for role in resolved} == expected
    for role in resolved:
        lane = role["id"]
        policy = f"agents/{lane}/policy.mjs"
        assert source["directions"][lane] in role["objective"]
        assert role["editable"] == [f"agents/{lane}/**"]
        assert not any(p.startswith(f"agents/{other}/") for other in expected - {lane}
                       for p in role["editable"])
        assert files[policy].decode("utf-8").strip()


def role_candidate(*, main_only=False):
    entries = [
        dict(id=role, objective=f"Objective for {role}",
             editable=["main.py" if main_only else f"{role}.py"])
        for role in ("alpha", "beta")
    ]
    return Candidate({
        "context/task.json": json.dumps({"agents": entries}).encode(),
        "alpha.py": b"alpha",
        "beta.py": b"beta",
        "main.py": b"original\n",
    })


def test_single_patch_shares_runtime_hooks_but_binds_each_role_objective():
    rendezvous = Barrier(2, timeout=5)
    objectives = []

    class Patch(ArtifactSinglePatch):
        def prepare(self, candidate, diagnosis, ctx):
            objectives.append(self.objective)
            rendezvous.wait()
            return super().prepare(candidate, diagnosis, ctx)

    class Model:
        async def invoke(self, *, messages):
            request = json.loads(messages[-1]["content"])
            name = request["objective"].removeprefix("Objective for ")
            [editable] = [file["path"] for file in request["files"] if file["access"] == "editable"]
            assert editable == f"{name}.py"
            output = dict(operations=[dict(op="write", path=editable, content=name + "-new")])
            return SimpleNamespace(content=json.dumps(output))

    patch = Patch(objective="Original objective")

    def optimize(role):
        candidate = role_candidate()
        patch.optimize(
            candidate, DiagnosisReport(candidate.parent_id, "Review"),
            OptimizeContext(
                call_id=role, config={"agent_id": role}, model=Model(), record=lambda *_: None,
            ),
        )
        return candidate.read_bytes(f"{role}.py")

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert list(executor.map(optimize, ("alpha", "beta"))) == [b"alpha-new", b"beta-new"]
    assert patch.objective == "Original objective"
    assert sorted(objectives) == ["Objective for alpha", "Objective for beta"]


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_single_agent_uses_role_worker_and_preserves_runtime_service(tmp_path, monkeypatch):
    rendezvous = Barrier(2, timeout=5)
    script = tmp_path / "worker.py"
    script.write_text(
        """import sys
from pathlib import Path
role, marker, prompt, workspace = sys.argv[1:]
assert f"USER OBJECTIVE:\\nObjective for {role}\\n" in Path(prompt).read_text()
(Path(workspace) / f"{role}.py").write_text(marker)
""",
        encoding="utf-8",
    )

    def worker(role, marker):
        return dict(
            backend="command", command=sys.executable,
            args=[str(script), role, marker, "{prompt_file}", "{workspace}"],
        )

    class Agent(ArtifactSingleAgent):
        def prepare_session(self, workspace, state, prompt_file, ctx):
            assert self.config["agent"]["args"][1] == ctx.call_id
            rendezvous.wait()
            super().prepare_session(workspace, state, prompt_file, ctx)

    agent = Agent(
        agent=worker("default", "unselected"),
        role_agents={"alpha": worker("alpha", "one"), "beta": worker("beta", "two")},
    )
    original = agent.config
    service_calls = []

    def service(workspace, state, candidate, ctx):
        service_calls.append(ctx.call_id)

    def optimize(role):
        candidate = role_candidate()
        agent.optimize(
            candidate, DiagnosisReport(candidate.parent_id, "Review"),
            OptimizeContext(call_id=role, config={"agent_id": role}, record=lambda *_: None),
        )
        return candidate.read_bytes(f"{role}.py")

    monkeypatch.setattr(agent, "session_service", service)
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert list(executor.map(optimize, ("alpha", "beta"))) == [b"one", b"two"]
    assert sorted(service_calls) == ["alpha", "beta"]
    assert agent.config is original and agent.config["agent"]["args"][1] == "default"


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_single_session_isolates_concurrent_roles_and_reuses_their_turns(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join((str(PROJECT / "src"), str(PROJECT))))
    rendezvous = Barrier(2, timeout=10)
    bound_sessions = []

    class Session(ArtifactSingleSession):
        def prepare_session(self, workspace, state, prompt_file, ctx):
            role = ctx.config["agent_id"]
            assert f"USER OBJECTIVE:\nObjective for {role}\n" in prompt_file.read_text()
            bound_sessions.append((role, self.session["directory"], self.session["scope_id"]))
            rendezvous.wait()
            super().prepare_session(workspace, state, prompt_file, ctx)

    session = Session(**session_config(tmp_path))
    base_session, base_config = session.session, session.config

    def optimize(role, turn):
        candidate = role_candidate(main_only=True)
        records = {}
        session.optimize(
            candidate, DiagnosisReport(candidate.parent_id, "Review"),
            OptimizeContext(
                call_id=f"attempt-{turn}-agent-{role}",
                config={"agent_id": role, "run_id": "run"},
                record=records.__setitem__,
            ),
        )
        assert candidate.read_bytes("main.py").endswith(b"# edited by offline turn\n")
        return records["session-continuity"]["sequence"]

    with ThreadPoolExecutor(max_workers=2) as executor:
        for turn in (0, 1):
            calls = [executor.submit(optimize, role, turn) for role in ("alpha", "beta")]
            assert [call.result() for call in calls] == [turn + 1] * 2
    for role in ("alpha", "beta"):
        assert len({binding for binding in bound_sessions if binding[0] == role}) == 1
    assert len({directory for _, directory, _ in bound_sessions}) == 2
    assert len({scope for _, _, scope in bound_sessions}) == 2
    assert session.session is base_session and session.config is base_config
    assert session._lease is None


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

    from corsi.adapters.workers.agentic.workspace import staging
    from corsi.agents.liteagent.resources.runtime.workspace import WorkspaceBundle
    from corsi.agents.liteagent.resources.tools.files import attach
    from corsi.contracts.validation import InvalidOperatorOutput
    from library.common.operators.diagnose.agentic_diagnoser import (
        AgenticDiagnoser,
        _DiagnosisWorkspace,
    )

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
