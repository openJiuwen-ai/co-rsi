# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import base64

import pytest

from corsi.contracts.models import FileState
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotError, SnapshotStore, build_snapshot


def test_projection_checks_full_identity_without_decoding_context(tmp_path, monkeypatch):
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    root = store.save(
        build_snapshot(
            {
                "context/knowledge/doc": FileState(b"knowledge" * 100000, False),
                "project/build.sh": FileState(b"echo ok", True),
            }
        )
    )
    snapshot = store.save(build_snapshot(dict(root.files), parent=root))
    decode = base64.b64decode

    def selected_only(data, **kwargs):
        assert len(data) < 100
        return decode(data, **kwargs)

    monkeypatch.setattr(base64, "b64decode", selected_only)
    with store.materialize_selected(snapshot.snapshot_id, lambda p: p.startswith("project/")) as workspace:
        assert not (workspace / "context").exists()
        assert (workspace / "project/build.sh").read_bytes() == b"echo ok"
        assert (workspace / "project/build.sh").stat().st_mode & 0o111
    path = store.directory / (snapshot.snapshot_id + ".json")
    path.write_text(path.read_text().replace("a25vd2xl", "b25vd2xl", 1))
    with pytest.raises(SnapshotError):
        with store.materialize_selected(snapshot.snapshot_id, lambda p: p.startswith("project/")):
            pytest.fail("corrupt context accepted")


def test_cann_target_uses_project_projection(tmp_path, monkeypatch):
    import io
    import tarfile
    from types import SimpleNamespace

    from adapters.targets.cannbench.product import CannBenchProduct

    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    snapshot = store.save(
        build_snapshot(
            {
                "context/knowledge/doc": FileState(b"private knowledge", False),
                "project/build.sh": FileState(b"echo ok", True),
            }
        )
    )
    monkeypatch.setattr(SnapshotStore, "load", lambda *a: pytest.fail("full snapshot loaded"))
    target = CannBenchProduct(tmp_path, "level1/exp")
    target.execution = SimpleNamespace(
        score_project=lambda snapshot, task, data, project, **kw: {"artifacts": [project]},
    )
    result = target.execute(
        snapshot.snapshot_id,
        SimpleNamespace(public_input={"spec_dir": "level1/exp"}, task_id="t", content_id="c", repetition=0),
        timeout=10,
    )
    data = (tmp_path / result["output"]["project"]["path"]).read_bytes()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as bundle:
        assert bundle.getnames() == ["build.sh"]


def test_large_snapshot_projects_and_reopens_with_original_identity(tmp_path, monkeypatch):
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    large = b"\x01" * (16 * 1024 * 1024 + 1)
    root = store.save(build_snapshot({"context.bin": FileState(large, False)}))
    snapshot = store.save(
        build_snapshot(
            {
                **root.files,
                "project/data.bin": FileState(large, True),
            },
            parent=root,
        )
    )

    reopened = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"), create=False)
    decode = base64.b64decode

    def bounded_decode(data, **kwargs):
        assert len(data) <= 65536
        return decode(data, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(base64, "b64decode", bounded_decode)
        with reopened.materialize_selected(snapshot.snapshot_id, lambda path: path.startswith("project/")) as workspace:
            assert not (workspace / "context.bin").exists()
            assert (workspace / "project/data.bin").read_bytes() == large
            assert (workspace / "project/data.bin").stat().st_mode & 0o111
    assert reopened.load(snapshot.snapshot_id) == snapshot
