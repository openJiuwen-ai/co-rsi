# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned CANNBench source delivery checks for the generic Filter."""
from pathlib import PurePosixPath

from corsi.contracts.models import Decision


def check_artifact(parent, candidate, diff, rollout, ctx):
    required = ("project/build.sh", "project/setup.py", "project/cann_bench/__init__.py")
    missing = [name for name in required if not candidate.files.get(name)]
    if missing:
        return Decision(False, "Missing: " + ", ".join(missing))
    changed = {p for p in parent.files.keys() | candidate.files.keys()
               if parent.files.get(p) != candidate.files.get(p)}
    if any(not p.startswith("project/") and p != "delivery.json" for p in changed):
        return Decision(False, "Source delivery changed a non-project path")
    binaries = {".so", ".o", ".a", ".whl", ".run", ".pyc"}
    if any(PurePosixPath(p).suffix in binaries or
           any(part in ("build", "dist", "__pycache__") for part in PurePosixPath(p).parts)
           for p in changed):
        return Decision(False, "Deliver source, not build artifacts")
    if not changed - {"delivery.json", "project/DELIVERY.md"}:
        return Decision(False, "No source change beyond delivery notes")
    return Decision(True, "Source project delivered; platform verifies next")
