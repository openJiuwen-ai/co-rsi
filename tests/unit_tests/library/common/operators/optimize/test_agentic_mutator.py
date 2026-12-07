# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Actual CLI subprocess delivery and Scope enforcement, without paid model calls."""

import json
import os
from dataclasses import replace

import pytest

from corsi.adapters.workers.agentic.cli import completion
from corsi.contracts.models import DiagnosisReport
from corsi.contracts.validation import InvalidOperatorOutput
from library.common.operators.optimize.agentic_mutator import DEFAULT_OBJECTIVE, AgenticMutator
from tests.unit_tests.adapters.workers.candidate_workspace import candidate, config, context


@pytest.fixture
def script(tmp_path):
    path = tmp_path / "fake_agent.py"
    path.write_text(
        """import json,os,re,sys,time,subprocess
from pathlib import Path
backend,mode=sys.argv[1:3]
args=sys.argv[3:]
if backend=='codex':
 prompt=sys.stdin.read(); workspace=Path(args[args.index('--cd')+1])
elif backend=='workswarm':
 prompt=Path(args[args.index('--_prompt-file')+1]).read_text(); workspace=Path(re.search(r'WORKSPACE: (.+)',prompt)[1])
 assert Path.cwd()!=workspace
 (Path.cwd()/'memory.db').write_text('Runtime metadata, not source delivery')
elif backend=='pi':
 prompt=Path(re.match(r'Read (.+) and complete',args[-1])[1]).read_text(); workspace=Path.cwd()
else:
 prompt=Path(args[0]).read_text(); workspace=Path(args[1])
assert 'DIAGNOSIS:' in prompt and 'ATTEMPT HISTORY:' in prompt
assert 'not visible' not in prompt
assert 'CORSI_CANNBENCH_PASSWORD' not in os.environ
print('echo secret='+os.environ.get('EXTRA_TEST_TOKEN','absent'))
if mode!='unchanged':
 (workspace/'main.py').write_text('def solve():\\n    return 2\\n')
 (workspace/'new.py').write_text('# new source\\n')
 if (workspace/'old.py').exists(): (workspace/'old.py').unlink()
if mode=='readonly': (workspace/'reference.txt').write_text('tampered')
if mode=='forbidden': (workspace/'hidden.py').write_text('unauthorized')
if mode=='symlink': os.symlink('main.py',workspace/'link.py')
if mode in ('hang','background'):
 child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])
 Path(os.environ['AGENTIC_TEST_PID_FILE']).write_text(str(child.pid))
 if mode=='hang': time.sleep(60)
if mode=='exit': sys.exit(7)
if backend=='codex': print(json.dumps({'type':'turn.failed' if mode=='protocol_error' else 'turn.completed'}))
if backend=='pi': print(json.dumps({'type':'error' if mode=='protocol_error' else 'agent_end'}))
""",
        encoding="utf-8",
    )
    return path


def test_defaults_and_objective_override():
    normalized = AgenticMutator.normalize_config({}, base_dir=None)
    assert (
        normalized["objective"] == DEFAULT_OBJECTIVE
        and normalized["agent"]["backend"] == "workswarm"
    )
    assert (
        AgenticMutator(objective="User-defined objective").config["objective"]
        == "User-defined objective"
    )


@pytest.mark.parametrize(
    "value",
    [
        dict(agent=dict(backend="unknown")),
        dict(objective=""),
        dict(timeout=0),
        dict(agent=dict(backend="command", command="runner")),
        dict(agent=dict(env=["KEY=value"])),
        dict(agent=dict(args=["--api-key=secret"])),
        dict(agent=dict(backend="pi", provider="p")),
        dict(agent=dict(backend="codex", provider="p")),
        dict(agent=dict(command="   ")),
        dict(agent=dict(args=["{unknown_placeholder}"])),
    ],
)
def test_invalid_configuration_is_rejected(value):
    with pytest.raises(ValueError):
        AgenticMutator(**value)


@pytest.mark.parametrize("backend", ["workswarm", "codex", "pi", "command"])
@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_all_protocols_deliver_add_delete_and_receive_history(
    tmp_path, script, backend, monkeypatch
):
    monkeypatch.setenv("CORSI_CANNBENCH_PASSWORD", "not-for-agent")
    monkeypatch.setenv("EXTRA_TEST_TOKEN", "sensitive-test-value")
    store, parent, guard, scope = candidate(tmp_path)
    records = {}
    with store.edit(parent, guard) as view:
        AgenticMutator(**config(script, backend, objective="User-defined objective")).optimize(
            view,
            DiagnosisReport(parent.snapshot_id, "Improve the source using public feedback"),
            context(scope, records),
        )
        assert b"return 2" in view.read_bytes("main.py")
        assert view.read_bytes("new.py") == b"# new source\n" and "old.py" not in view.list_paths()
        assert view.read_bytes("reference.txt") == b"read-only"
    prompt = records.get("agentic-input", {}).get("prompt", "")
    assert "User-defined objective" in prompt
    assert "Previous mechanism failed" in prompt
    assert "sensitive-test-value" not in json.dumps(records)
    assert records.get("agentic-usage", {}).get("complete") is False


@pytest.mark.parametrize("with_service", [False, True], ids=["plain", "service"])
@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_task_file_includes_only_available_context(tmp_path, script, with_service):
    store, parent, guard, scope = candidate(tmp_path)
    records = {}
    task = tmp_path / "TASK.md"

    class ProbeService:
        @staticmethod
        def instructions():
            return "Use the fixture probe only when needed."

        def __call__(self, directory):
            pass

    class CapturingMutator(AgenticMutator):
        def session_service(self, workspace, state, candidate_view, ctx):
            return ProbeService() if with_service else None

        def prepare_session(self, workspace, state, prompt_file, ctx):
            task.write_bytes(prompt_file.read_bytes())

    ctx = context(scope, records)
    if not with_service:
        ctx = replace(ctx, experiences=())
    with store.edit(parent, guard) as view:
        CapturingMutator(**config(script)).optimize(
            view,
            DiagnosisReport(parent.snapshot_id, "Use public Train evidence"),
            ctx,
        )
        assert b"return 2" in view.read_bytes("main.py")
    prompt = task.read_text()
    assert prompt == records["agentic-input"]["prompt"]
    assert all(
        f"## {name}" in prompt
        for name in ("Platform delivery rules", "Workspace and scope", "Evidence")
    )
    assert "Use public Train evidence" in prompt
    assert ("## Platform services" in prompt) is with_service
    assert ("Use the fixture probe only when needed" in prompt) is with_service
    assert ("Previous mechanism failed" in prompt) is with_service


@pytest.mark.parametrize("mode", ["readonly", "forbidden", "symlink"])
@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_invalid_delivery_never_partially_imports(tmp_path, script, mode):
    store, parent, guard, scope = candidate(tmp_path)
    with store.edit(parent, guard) as view:
        with pytest.raises(InvalidOperatorOutput):
            AgenticMutator(**config(script, mode=mode)).optimize(
                view, DiagnosisReport(parent.snapshot_id, "fix"), context(scope, {})
            )
        assert view.read_bytes("main.py") == parent.files["main.py"].content
        assert view.read_bytes("old.py") == b"old"


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_failed_delivery_cleans_staging_before_retry(tmp_path, script):
    store, parent, guard, scope = candidate(tmp_path)
    staged = []

    class CapturingMutator(AgenticMutator):
        def prepare_session(self, workspace, state, prompt_file, ctx):
            assert prompt_file.is_file()
            staged.append((workspace, state, prompt_file))

    diagnosis = DiagnosisReport(parent.snapshot_id, "fix")
    failed_records, retry_records = {}, {}
    with store.edit(parent, guard) as view:
        with pytest.raises(InvalidOperatorOutput, match="Agent reported failed delivery"):
            CapturingMutator(**config(script, mode="exit")).optimize(
                view, diagnosis, context(scope, failed_records)
            )
        assert not any(path.exists() for path in staged[0])
        assert view.read_bytes("main.py") == parent.files["main.py"].content
        assert view.read_bytes("old.py") == b"old"

        CapturingMutator(**config(script)).optimize(
            view, diagnosis, context(scope, retry_records)
        )
        assert b"return 2" in view.read_bytes("main.py")

    assert staged[1] != staged[0]
    assert not any(path.exists() for path in staged[1])
    assert failed_records["agentic-input"]["session_id"] != retry_records["agentic-input"]["session_id"]
    assert retry_records["agentic-usage"]["parent_snapshot"] == parent.snapshot_id


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_unchanged_delivery_does_not_create_diff(tmp_path, script):
    store, parent, guard, scope = candidate(tmp_path)
    with store.edit(parent, guard) as view:
        AgenticMutator(**config(script, mode="unchanged")).optimize(
            view, DiagnosisReport(parent.snapshot_id, "fix"), context(scope, {})
        )
        assert store.create_candidate(parent, view).snapshot is None


@pytest.mark.parametrize("backend", ["codex", "pi"])
def test_zero_exit_cannot_hide_protocol_failure(backend):
    assert not completion(backend, 0, '{"type":"error"}\n')



def test_large_evidence_uses_readable_lossless_sidecar_outside_product(tmp_path):
    from library.common.operators.optimize.agentic_mutator import evidence_reference
    evidence = "公共反馈及完整路径\n" * 60000
    state = tmp_path / "state"
    state.mkdir()
    reference = evidence_reference(state, "stage-inputs", evidence)
    path = state / "evidence-stage-inputs.txt"
    assert len(reference) < 400
    assert str(path) in reference
    assert path.read_text(encoding="utf-8") == evidence
    assert evidence_reference(state, "small", "DIAGNOSIS: precise direction") == "DIAGNOSIS: precise direction"
    assert not (state / "evidence-small.txt").exists()


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_large_stage_evidence_does_not_flood_managed_agent_prompt(tmp_path, script):
    store, parent, guard, scope = candidate(tmp_path)
    records, captured = {}, {}
    large = "public measurement " * 40000

    class CapturingMutator(AgenticMutator):
        def prepare_session(self, workspace, state, prompt_file, ctx):
            captured["prompt"] = prompt_file.read_text()
            captured["evidence"] = (state / "evidence-stage-inputs.txt").read_text()
    ctx = replace(context(scope, records), inputs={"public_feedback": large})
    with store.edit(parent, guard) as view:
        diagnosis = DiagnosisReport(parent.snapshot_id, "Implement direction")
        CapturingMutator(**config(script)).optimize(view, diagnosis, ctx)
        assert b"return 2" in view.read_bytes("main.py")
    assert len(captured["prompt"]) < 20000
    assert large in captured["evidence"]
    assert "evidence-stage-inputs.txt" in captured["prompt"]
