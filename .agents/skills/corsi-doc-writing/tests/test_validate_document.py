# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise the public document validator against a real Git index."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def git(repo: Path, *args: str) -> None:
    """Set up a real repository and a tracked fixture."""
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("git executable not found")
    subprocess.run([Path(executable).absolute(), "-C", str(repo), *args], capture_output=True, check=True)


def write(root: Path, path: str, content: str) -> Path:
    """Write a fixture with parents as needed."""
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def document(root: Path, path: str, kind: str = "N", *, body: str = "# Example\n", **fields: object) -> Path:
    """Write current metadata using the same explicit fields as the templates."""
    metadata = {
        "title": "Example",
        "type": kind,
        "id": Path(path).parent.name if kind == "D" else Path(path).stem,
        "author": "first-writer",
        "author_email": None,
        "modules": ["kernel"],
        "files": [],
    }
    metadata.update(fields)
    return write(root, path, f"---\n{yaml.safe_dump(metadata)}---\n\n{body}")


def snapshot(root: Path) -> dict[Path, tuple[int, bytes | str | None]]:
    """Record file content and write times, including the real Git index."""
    files = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            content: bytes | str | None = os.readlink(path)
        elif path.is_file():
            content = path.read_bytes()
        else:
            content = None
        files[path.relative_to(root)] = (path.lstat().st_mtime_ns, content)
    return files


def run(root: Path, *documents: Path, extra: tuple[str, ...] = ()) -> subprocess.CompletedProcess[str]:
    """Invoke the script with normal Python bytecode settings and detect any write."""
    repo = root.parents[1]
    tool = repo.parent / "scripts"
    if not tool.exists():
        shutil.copytree(SCRIPTS, tool, ignore=shutil.ignore_patterns("__pycache__"))
    args = [item for path in documents for item in ("--document", str(path))]
    env = os.environ.copy()
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    env.pop("PYTHONPYCACHEPREFIX", None)
    before = snapshot(repo.parent)
    result = subprocess.run(
        [sys.executable, str(tool / "validate_document.py"), "--root", str(root), *args, *extra],
        cwd=repo.parent,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert snapshot(repo.parent) == before
    return result


@pytest.fixture
def root(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    root = repo / ".agents/agent-docs"
    root.mkdir(parents=True)
    return root


def test_current_documents_accept_tracked_references(root: Path) -> None:
    repo = root.parents[1]
    write(repo, "src/kernel implementation.py", "code\n")
    image = write(root, "notes/diagram.svg", "<svg/>\n")
    design = document(
        root,
        "designs/D-20261105-kernel/design.md",
        "D",
        files=["src/kernel implementation.py"],
        body="# Kernel\n\n[Spec](../../specs/S-01-run.md#run) · [Note][note]\n\n"
        "[note]: ../../notes/N-20261118-recovery.md\n\n"
        '<a href="../../../../src/kernel%20implementation.py">source</a>\n'
        "![Diagram](../../notes/diagram.svg)\n",
    )
    spec = document(
        root,
        "specs/S-01-run.md",
        "S",
        body="# Run\n\n[Design](../designs/D-20261105-kernel/design.md)\n",
    )
    note = document(
        root,
        "notes/N-20261118-recovery.md",
        body="# Recovery\n\n[External](https://example.com/ref) · [Here](#recovery)\n\n`[literal](/tmp/example)`\n",
        author=None,
        author_note="Historical attribution unavailable",
        modules=["kernel", "sandbox"],
    )
    git(repo, "add", ".")
    assert image.is_file()
    result = run(root, design, spec, note)
    assert result.returncode == 0, result.stderr
    assert "Validated 3 source document(s)" in result.stdout


@pytest.mark.parametrize(
    ("path", "kind", "fields", "reason"),
    [
        ("designs/kernel/design.md", "D", {}, "use D-YYYYMMDD"),
        ("designs/D-20260230-kernel/design.md", "D", {}, "valid YYYYMMDD"),
        ("designs/D-20261105-kernel/design.md", "D", {"id": "kernel"}, "matching id and modules"),
        ("designs/D-20261105-kernel/design.md", "D", {"modules": ["sandbox"]}, "matching id and modules"),
        ("notes/kernel/N-20261118-recovery.md", "N", {}, "use notes/N-YYYYMMDD"),
        ("notes/recovery.md", "N", {}, "use N-YYYYMMDD"),
        ("specs/kernel/S-01-run.md", "S", {}, "use specs/S-NN"),
        ("specs/S_01_run.md", "S", {}, "use specs/S-NN"),
        ("specs/S-00-run.md", "S", {}, "use specs/S-NN"),
        ("specs/S-001-run.md", "S", {}, "use specs/S-NN"),
        ("specs/S-01-run.md", "S", {"id": "S-02-run"}, "id must match"),
        ("notes/N-20260229-recovery.md", "N", {}, "valid YYYYMMDD"),
        ("notes/N-20261118-recovery.md", "N", {"id": "recovery"}, "id must match"),
        ("notes/N-20261118-recovery.md", "N", {"modules": []}, "modules must contain"),
    ],
)
def test_document_layout_rejected_without_writes(root: Path, path: str, kind: str, fields: dict, reason: str) -> None:
    selected = document(root, path, kind, **fields)
    git(root.parents[1], "add", ".")
    result = run(root, selected)
    assert result.returncode == 2
    assert reason in result.stderr


def test_historical_metadata_remains_readable(root: Path) -> None:
    repo = root.parents[1]
    design = write(
        root,
        "designs/active/SDD-001-kernel/design.md",
        "---\nid: SDD-001\nstage: active\nowner: '@old-dri'\n---\n\n# Original design\n",
    )
    feature = write(
        root,
        "features/kernel/F_01_change.md",
        "---\nauthor: original\ndesigns: [SDD-001]\n---\n\n# Historical feature\n",
    )
    bugfix = write(root, "bugfix/kernel/B_01_old.md", "---\ndesigns: null\n---\n\n# History\n")
    spec = write(
        root,
        "specs/corsi/S_13_old.md",
        "---\nauthor: null\nauthor_note: unknown\n---\n\n# Spec\n",
    )
    write(root, "INDEX.md", "# Historical index\n")
    write(root, "features/F_02_legacy.md", "# Unrelated\n\n[Old evidence](/tmp/probe.log)\n")
    git(repo, "add", ".")
    git(
        repo,
        "-c",
        "user.name=test",
        "-c",
        "user.email=test@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "-c",
        "core.hooksPath=/dev/null",
        "commit",
        "-qm",
        "History",
    )
    result = run(root, design, feature, bugfix, spec)
    assert result.returncode == 0, result.stderr
    assert "Validated 4 source document(s)" in result.stdout


def test_current_schema_rejects_committed_spec_without_email(root: Path) -> None:
    repo = root.parents[1]
    spec = document(root, "specs/S-01-events.md", "S")
    spec.write_text(spec.read_text().replace("author_email: null\n", ""))
    git(repo, "add", ".")
    git(
        repo,
        "-c",
        "user.name=test",
        "-c",
        "user.email=test@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "-c",
        "core.hooksPath=/dev/null",
        "commit",
        "-qm",
        "Spec",
    )
    result = run(root, spec, extra=("--current-schema",))
    assert result.returncode == 2
    assert "missing required fields: author_email" in result.stderr


@pytest.mark.parametrize("field", ["author", "author_email", "type", "id"])
def test_missing_field_rejected_without_writes(root: Path, field: str) -> None:
    repo = root.parents[1]
    note = document(root, "notes/N-20261118-recovery.md")
    header, body = note.read_text(encoding="utf-8").split("---", 2)[1:]
    metadata = yaml.safe_load(header)
    del metadata[field]
    note.write_text(f"---\n{yaml.safe_dump(metadata)}---{body}", encoding="utf-8")
    git(repo, "add", ".")
    result = run(root, note)
    assert result.returncode == 2
    assert f"missing required fields: {field}" in result.stderr


@pytest.mark.parametrize(
    ("body", "files", "reason"),
    [
        ("[Absolute](/tmp/probe.log)", [], "relative repository file path"),
        ("[File URI](file:///tmp/probe.log)", [], "relative repository path"),
        ("[Home](%7E/user/probe.log)", [], "relative repository file path"),
        ("[Windows](C:/Users/user/probe.log)", [], "relative repository path"),
        ("[Untracked](untracked.md)", [], "tracked by this Git repository"),
        ("[Directory](..)", [], "tracked by this Git repository"),
        ('[Reference][bad]\n\n[bad]: untracked.md "A title"', [], "tracked by this Git repository"),
        ("[unused]: /tmp/probe.log", [], "relative repository file path"),
        ("![Ignored](../designs/testing/log.txt)", [], "ignored directory"),
        ("<img src='untracked.md'>", [], "tracked by this Git repository"),
        ("[Other repo](../../../another/file.md)", [], "another repository"),
        ("[Symlink](foreign.md)", [], "tracked by this Git repository"),
        ("[Missing](missing.md)", [], "invalid reference"),
        ("# Invalid files list", ["untracked.py"], "tracked by this Git repository"),
    ],
)
def test_bad_reference_rejected_without_writes(root: Path, body: str, files: list[str], reason: str) -> None:
    repo = root.parents[1]
    valid = document(root, "notes/N-20261118-valid.md")
    invalid = document(root, "notes/N-20261118-invalid.md", body=body, files=files)
    write(root, "notes/untracked.md", "# local artifact\n")
    write(repo, "untracked.py", "# local artifact\n")
    ignored = write(root, "designs/testing/log.txt", "ignored\n")
    write(repo, ".gitignore", "**/testing/\n")
    foreign = write(repo, "another/file.md", "foreign\n")
    link = invalid.with_name("foreign.md")
    link.symlink_to(write(repo.parent, "outside.md", "outside\n"))
    git(repo, "add", str(valid), str(invalid), str(foreign), str(link))
    git(repo, "add", "-f", str(ignored))
    git(foreign.parent, "init", "-q")
    result = run(root, valid, invalid)
    assert result.returncode == 2
    assert reason in result.stderr


def test_untracked_source_and_fix_rejected_without_writes(root: Path) -> None:
    note = document(root, "notes/N-20261118-recovery.md")
    result = run(root, note)
    assert result.returncode == 2
    assert "source document must be tracked" in result.stderr
    git(root.parents[1], "add", str(note))
    result = run(root, note, extra=("--fix",))
    assert result.returncode == 2
    assert "unrecognized arguments: --fix" in result.stderr


@pytest.mark.parametrize("tracked", [False, True])
def test_duplicate_spec_number_rejected_without_writes(root: Path, tracked: bool) -> None:
    first = document(root, "specs/S-01-run.md", "S")
    second = document(root, "specs/S-01-cleanup.md", "S", modules=["sandbox"])
    git(root.parents[1], "add", str(first))
    if tracked:
        git(root.parents[1], "add", str(second))
    result = run(root, first)
    assert result.returncode == 2
    assert "duplicate Spec number S-01" in result.stderr
    assert "S-01-cleanup.md" in result.stderr
