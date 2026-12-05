# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Actual CLI subprocess delivery and Scope enforcement, without paid model calls."""

import os
import sys

import pytest

from corsi.contracts.models import DiagnosisReport
from library.common.operators.optimize.agentic_mutator import AgenticMutator
from tests.unit_tests.adapters.workers.candidate_workspace import candidate, context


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


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_custom_command_can_receive_prompt_on_stdin(tmp_path):
    script = tmp_path / "stdin_agent.py"
    script.write_text(
        ("import sys; from pathlib import Path; p=sys.stdin.read(); assert 'DIAGNOSIS:' in p; "
            "Path('main.py').write_text('def solve():\\n    return 2\\n')")
    )
    store, parent, guard, scope = candidate(tmp_path)
    with store.edit(parent, guard) as view:
        AgenticMutator(
            agent=dict(backend="command", command=sys.executable, args=[str(script)], stdin=True)
        ).optimize(view, DiagnosisReport(parent.snapshot_id, "fix"), context(scope, {}))
        assert b"return 2" in view.read_bytes("main.py")
