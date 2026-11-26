# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for candidate factory."""

import dataclasses
import json
import sys

import pytest

from corsi.contracts.interfaces import OptimizeContext
from corsi.contracts.models import ScopeSpec
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore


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


def config(script, backend="command", mode="edit", **kwargs):
    args = [str(script), backend, mode]
    if backend == "command":
        args += ["{prompt_file}", "{workspace}"]
    return dict(
        agent=dict(
            backend=backend,
            command=sys.executable,
            args=args,
            env=["EXTRA_TEST_TOKEN", "AGENTIC_TEST_PID_FILE"],
        ),
        **kwargs,
    )


def candidate(tmp_path):
    seed = tmp_path / "seed"
    seed.mkdir()
    for name, content in dict(
        **{
            "main.py": "def solve():\n    return 1\n",
            "old.py": "old",
            "reference.txt": "read-only",
            "secret.txt": "not visible",
        }
    ).items():
        (seed / name).write_text(content)
    store = SnapshotStore(tmp_path / "store", FileRules(lambda _: True, "test"))
    parent = store.capture(seed, [p.name for p in seed.iterdir()])
    scope = ScopeSpec(("main.py", "new.py", "old.py"), ("reference.txt",))
    return store, parent, ScopeGuard(scope), scope


def context(scope, records):
    return OptimizeContext(
        call_id="attempt-1",
        config=dict(scope=json.dumps(dataclasses.asdict(scope))),
        experiences=(
            dict(
                attempt_id="attempt-0",
                parent_id="p",
                candidate_id="c",
                status="rejected_gate",
                evaluations=[],
                summary_source="operator",
                summary="Previous mechanism failed; try another approach.",
            ),
        ),
        record=lambda name, value: records.setdefault(name, value),
    )


def alive(pid):
    from corsi.kernel.execution.process_scope import ProcessProbe

    identity = ProcessProbe().identity(pid)
    return identity is not None and not identity["zombie"]
