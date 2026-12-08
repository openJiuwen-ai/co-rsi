# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Export a Git patch from an isolated Git checkout."""

import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from corsi.agents.source_artifact import artifact_mounts, unpack_artifact
from corsi.substrate.sandbox.task_workspace import LEGACY_PATCH_RESULT, PATCH_RESULT

WORKSPACE_ARCHIVE = "/opt/corsi-git-workspace.tar.gz"
LEGACY_WORKSPACE_ARCHIVE = "/opt/corsi-swebench-workspace.tar.gz"
WORKSPACE_STORE = "CORSI_GIT_WORKSPACE_ARTIFACTS"
LEGACY_WORKSPACE_STORE = "CORSI_SWEBENCH_WORKSPACE_ARTIFACTS"


def _git_executable() -> Path:
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("Git is required to prepare a repository workspace")
    return Path(executable).absolute()


def workspace_store_environment(*, prefer_legacy=False):
    if prefer_legacy and os.environ.get(LEGACY_WORKSPACE_STORE):
        return LEGACY_WORKSPACE_STORE
    return WORKSPACE_STORE if os.environ.get(WORKSPACE_STORE) else LEGACY_WORKSPACE_STORE


def workspace_mounts(task, *, legacy=False):
    """Resolve a frozen checkout from the Broker's trusted artifact store."""
    artifact = task["artifact"]
    environment = LEGACY_WORKSPACE_STORE if legacy else workspace_store_environment()
    if environment == WORKSPACE_STORE and os.environ.get(LEGACY_WORKSPACE_STORE):
        key = artifact.get("key") if isinstance(artifact, dict) else None
        if isinstance(key, str) and re.fullmatch(r"[a-f0-9]{64}", key):
            receipt = Path(os.environ[WORKSPACE_STORE]) / f"{key}.json"
            if not os.path.lexists(receipt):
                environment = LEGACY_WORKSPACE_STORE
    return artifact_mounts(
        artifact,
        environment=environment,
        target=LEGACY_WORKSPACE_ARCHIVE if legacy else WORKSPACE_ARCHIVE,
        label="Repository workspace",
    )


def stage_workspace(task, destination: Path, *, timeout: float, legacy=False) -> Path:
    """Create a private writable checkout and verify its original Git identity."""
    archive = LEGACY_WORKSPACE_ARCHIVE if legacy else WORKSPACE_ARCHIVE
    workspace = unpack_artifact(task["artifact"], Path(archive), destination)
    if export_patch(workspace, task["base_commit"], timeout=timeout):
        raise ValueError("Repository workspace contains changes relative to its base")
    head = (
        subprocess.check_output([_git_executable(), "rev-parse", "HEAD"], cwd=workspace, timeout=timeout)
        .decode("ascii")
        .strip()
    )
    if head != task["base_commit"]:
        raise ValueError("Repository workspace HEAD differs from its frozen base")
    return workspace


def write_patch_result(task, workspace: Path, *, timeout: float, legacy=False) -> None:
    patch = export_patch(workspace, task["base_commit"], timeout=timeout)
    result = Path("/tmp/task") / (LEGACY_PATCH_RESULT if legacy else PATCH_RESULT)
    stream = NamedTemporaryFile(dir=result.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(patch)
        temporary.replace(result)
    finally:
        temporary.unlink(missing_ok=True)


def export_patch(workspace: Path, base_commit: str, *, timeout: float) -> bytes:
    """Export tracked and non-ignored changes without touching the checkout index."""
    if not re.fullmatch(r"[0-9a-f]{40}", base_commit):
        raise ValueError("Expected a full Git base commit")
    deadline = time.monotonic() + timeout
    executable = _git_executable()
    with TemporaryDirectory(prefix="corsi-repository-index-") as temporary:
        environment = dict(os.environ, GIT_INDEX_FILE=str(Path(temporary) / "index"))

        def git(*args):
            return subprocess.check_output(
                [executable, *args],
                cwd=workspace,
                env=environment,
                timeout=max(0, deadline - time.monotonic()),
            )

        git("read-tree", base_commit)
        git("add", "--all", "--", ".")
        return git(
            "diff",
            "--cached",
            "--binary",
            "--full-index",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            base_commit,
            "--",
        )
