# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import base64
import json
import os
from pathlib import Path
import pytest
from corsi.contracts.models import FileState
from corsi.substrate.storage.snapshot_store import SnapshotStore, FileRules, build_snapshot, SnapshotError


def test_projection_checks_full_identity_without_decoding_context(tmp_path, monkeypatch):
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    root = store.save(build_snapshot({"context/knowledge/doc": FileState(b"knowledge" * 100000, False), "project/build.sh": FileState(b"echo ok", True)}))
    snapshot = store.save(build_snapshot(dict(root.files), parent=root))
    decode = base64.b64decode
    def selected_only(data, **kwargs):
        assert len(data) < 100
        return decode(data, **kwargs)
    monkeypatch.setattr(base64, 'b64decode', selected_only)
    with store.materialize_selected(snapshot.snapshot_id, lambda p: p.startswith('project/')) as workspace:
        assert not (workspace / 'context').exists()
        assert (workspace / 'project/build.sh').read_bytes() == b'echo ok'
        assert (workspace / 'project/build.sh').stat().st_mode & 0o111
    path = store.directory / (snapshot.snapshot_id + '.json')
    path.write_text(path.read_text().replace('a25vd2xl', 'b25vd2xl', 1))
    with pytest.raises(SnapshotError):
        with store.materialize_selected(snapshot.snapshot_id, lambda p: p.startswith('project/')):
            pytest.fail('corrupt context accepted')


@pytest.mark.skipif(os.name != 'posix' or os.getuid() != 0, reason='Root UID isolated Worker')
def test_agents_share_readonly_bytes_but_edit_separate_projects():
    from corsi.adapters.workers.agentic.workspace import staging, scan, _SHARED
    before = {'context/knowledge/doc': b'shared test knowledge', 'project/build.sh': b'original'}
    with staging(before, 1000, shared_readonly={'context/knowledge/doc'}) as (_, a, _):
        with staging(before, 1000, shared_readonly={'context/knowledge/doc'}) as (_, b, _):
            assert (a/'context/knowledge/doc').resolve() == (b/'context/knowledge/doc').resolve()
            assert (a/'context/knowledge/doc').stat().st_uid == 0
            assert not (a/'context/knowledge/doc').stat().st_mode & 0o222
            import subprocess, sys
            denied = subprocess.run([sys.executable, '-c', "import pathlib,sys;pathlib.Path(sys.argv[1]).write_text('bad')", str((a/'context/knowledge/doc').resolve())], user=10001, group=10001, capture_output=True)
            assert denied.returncode != 0
            assert (a/'context/knowledge/doc').read_bytes() == before['context/knowledge/doc']
            (a/'project/build.sh').write_bytes(b'changed')
            assert (b/'project/build.sh').read_bytes() == b'original'
            assert scan(b, 1000, _SHARED[str(b)]) == before
            (b/'context/knowledge/doc').unlink()
            (b/'context/knowledge/doc').symlink_to('/etc/passwd')
            with pytest.raises(Exception, match='Shared readonly resource changed'):
                scan(b, 1000, _SHARED[str(b)])


def test_cann_target_uses_project_projection(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import io, tarfile
    from corsi.adapters.targets.cannbench.product import CannBenchProduct
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    snapshot = store.save(build_snapshot({'context/knowledge/doc': FileState(b'private knowledge', False), 'project/build.sh': FileState(b'echo ok', True)}))
    monkeypatch.setattr(SnapshotStore, 'load', lambda *a: pytest.fail('full snapshot loaded'))
    result = CannBenchProduct(tmp_path, 'level1/exp').execute(snapshot.snapshot_id, SimpleNamespace(public_input={'spec_dir':'level1/exp'}, task_id='t', content_id='c', repetition=0), timeout=10)
    data = (tmp_path/result['output']['project']['path']).read_bytes()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as bundle:
        assert bundle.getnames() == ['build.sh']


@pytest.mark.skipif(os.name != 'posix' or os.getuid() != 0, reason='Root UID isolated Worker')
def test_shared_context_is_readable_under_production_umask():
    import subprocess, sys
    from corsi.adapters.workers.agentic.workspace import staging, scan
    before={'context/knowledge/doc':b'public frozen knowledge'}
    import tempfile
    cache=Path(tempfile.gettempdir())/'corsi-root-readonly-v1'
    cache.mkdir(mode=0o700,exist_ok=True)
    cache.chmod(0o700)
    previous=os.umask(0o077)
    try:
        with staging(before, 1000, shared_readonly=set(before)) as (_, workspace, _):
            target=(workspace/'context/knowledge/doc').resolve()
            read=subprocess.run([sys.executable,'-c',"import pathlib,sys;print(pathlib.Path(sys.argv[1]).read_text())",str(target)],user=10001,group=10001,capture_output=True,text=True)
            assert read.returncode == 0, read.stderr
            assert read.stdout.strip() == 'public frozen knowledge'
            assert scan(workspace,1000) == before
    finally:
        os.umask(previous)
