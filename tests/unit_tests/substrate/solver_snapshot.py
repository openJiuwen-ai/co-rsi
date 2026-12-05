# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""File layout shared by patch, snapshot and pipeline tests."""

from corsi.contracts.models import FileState, ScopeSpec
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot


def solver_snapshot(directory):
    store = SnapshotStore(directory, FileRules(lambda _: True, "all"))
    root = store.save(
        build_snapshot(
            {
                "main.py": FileState(b"def solve():\n    return 1\n", True),
                "reference.txt": FileState(b"Read-only reference"),
                "secret.txt": FileState(b"not visible"),
            }
        )
    )
    scope = ScopeSpec(("main.py", "new.py"), ("reference.txt",))
    return store, root, scope
