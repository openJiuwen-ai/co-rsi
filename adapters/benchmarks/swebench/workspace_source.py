# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare a frozen SWE-bench checkout for the trusted Broker artifact store."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from corsi.agents.source_artifact import sha256_file, verified_artifact
from corsi.substrate.process.slots import resource_slot
from corsi.substrate.sandbox.git_workspace import workspace_store_environment
from corsi.substrate.storage._archive_storage import read_regular
from corsi.substrate.telemetry.runtime_logging import progress_logger

_TRANSIENT_FETCH_ERRORS = (
    "gnutls_handshake",
    "connection reset",
    "temporarily unavailable",
    "rpc failed",
    "http 502",
    "http 503",
    "http 504",
)
RAW_DEPENDENCY_URL = re.compile(
    r"https://raw\.githubusercontent\.com/(?P<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/"
    r"(?P<commit>[a-f0-9]{40})/(?P<path>[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)"
)


def _checkout_key(repository, commit):
    return sha256(f"{repository}:{commit}".encode()).hexdigest()


def _read_member(archive, path):
    member = archive.getmember("./" + path)
    if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE):
        raise ValueError("SWE-bench checkout member is not a regular file")
    with archive.extractfile(member) as stream:
        return stream.read()


def cached_dependency(url):
    """Read an official dependency from an existing, verified detached checkout."""
    url_match = RAW_DEPENDENCY_URL.fullmatch(url)
    directory = os.environ.get(workspace_store_environment(prefer_legacy=True))
    if url_match is None or not directory or not Path(directory).is_absolute():
        return None
    repository, commit, path = url_match.group("repo", "commit", "path")
    if any(part.lower() in (".", "..", ".git") for part in f"{repository}/{path}".split("/")):
        return None
    try:
        root = Path(directory).resolve(strict=True)
        key = _checkout_key(repository, commit)
        descriptor = json.loads(read_regular(root, f"checkout-{key}.json"))
        artifact = verified_artifact(descriptor, root, label="SWE-bench workspace")
        with tarfile.open(artifact, "r:gz") as archive:
            if _read_member(archive, ".git/HEAD") == (commit + "\n").encode("ascii"):
                return _read_member(archive, path).decode("utf-8")
    except (OSError, ValueError, KeyError, EOFError, tarfile.TarError):
        return None
    return None


def publish_workspace(repository: Path, commit: str, destination: Path) -> dict:
    """Package a frozen Git checkout, including the metadata needed to export a diff."""
    repository = repository.resolve(strict=True)
    if not repository.is_dir():
        raise ValueError("Workspace input must be a local Git repository")
    return _publish(repository.as_uri(), commit, destination)


def _publish(origin, commit, destination, *, cancelled=lambda: False):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("SWE-bench requires a full base commit")
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("Git is required to prepare a SWE-bench workspace")
    git_path = str(Path(executable).absolute())

    def git(*args):
        subprocess.run([git_path, *args], check=True, env=env, timeout=120)

    with TemporaryDirectory(prefix=".swebench-workspace-", dir=destination) as temporary:
        root = Path(temporary)
        source = root / "source"
        # Clone only the requested commit. Worktree changes, other branches and
        # configuration from the input checkout do not enter the artifact.
        git("init", "-q", str(source))
        fetch = [
            git_path,
            "-C",
            str(source),
            "-c",
            "http.version=HTTP/1.1",
            "fetch",
            "--quiet",
            "--no-tags",
            "--depth=1",
            origin,
            commit,
        ]
        for attempt in range(3):
            if cancelled():
                raise InterruptedError("SWE-bench checkout preparation cancelled")
            try:
                result = subprocess.run(fetch, env=env, timeout=120, capture_output=True)
            except subprocess.TimeoutExpired:
                error = "Git fetch timed out after 120 seconds"
                transient = True
            else:
                if result.returncode == 0:
                    break
                error = result.stderr.decode("utf-8", errors="replace").strip()
                reason = error.lower()
                transient = any(marker in reason for marker in _TRANSIENT_FETCH_ERRORS)
            if attempt == 2 or not transient:
                raise ValueError(f"Cannot fetch SWE-bench base commit {commit}: {error}")
            sleep(2**attempt)
        git(
            "-C",
            str(source),
            "-c",
            "core.hooksPath=" + os.devnull,
            "-c",
            "core.autocrlf=false",
            "checkout",
            "--detach",
            "--quiet",
            commit,
        )
        staging = root / "workspace.tar.gz"
        with tarfile.open(staging, mode="w:gz") as archive:
            archive.add(source, arcname=".")
        digest = sha256_file(staging)
        artifact = destination / (digest + ".tar.gz")
        descriptor = {"key": digest, "sha256": digest}
        receipt = root / "receipt.json"
        receipt.write_text(json.dumps(descriptor) + "\n", encoding="utf-8")
        staging.replace(artifact)
        receipt.replace(destination / (digest + ".json"))
        return descriptor


def cached_checkout(repository, commit, *, offline, cancelled=lambda: False):
    """Reuse an exact Git checkout or publish it once into the shared trusted store."""
    if (
        not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
        or any(part in (".", "..") for part in repository.split("/"))
        or not re.fullmatch(r"[0-9a-f]{40}", commit)
    ):
        raise ValueError("Invalid SWE-bench source repository or base commit")
    environment = workspace_store_environment(prefer_legacy=True)
    directory = os.environ.get(environment)
    if not directory or not Path(directory).is_absolute():
        raise ValueError(f"SWE-bench preparation requires an absolute {environment} directory")
    root = Path(directory).resolve(strict=True)
    key = _checkout_key(repository, commit)
    lookup = f"checkout-{key}.json"
    with resource_slot(root / ".preparation-locks" / key, 1, deadline=monotonic() + 300):
        if (root / lookup).exists():
            descriptor = json.loads(read_regular(root, lookup))
        else:
            if offline:
                raise ValueError(f"Offline SWE-bench checkout is missing: {repository}@{commit}")
            descriptor = _publish(f"https://github.com/{repository}.git", commit, root, cancelled=cancelled)
            with TemporaryDirectory(prefix=".checkout-index-", dir=root) as temporary:
                stage = Path(temporary) / "index.json"
                stage.write_text(json.dumps(descriptor) + "\n", encoding="utf-8")
                stage.replace(root / lookup)
        verified_artifact(descriptor, root, label="SWE-bench workspace")
    return descriptor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--base-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    artifact = publish_workspace(args.repository, args.base_commit, args.output)
    progress_logger(__name__, sys.stdout).info("%s", json.dumps(artifact))


if __name__ == "__main__":
    main()
