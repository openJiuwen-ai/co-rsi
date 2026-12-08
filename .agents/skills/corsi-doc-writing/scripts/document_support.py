# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resolve document and reference paths using read-only Git queries."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt


class ReferenceHTML(HTMLParser):
    """Collect href and src values from embedded HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.targets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.targets.extend(value for key, value in attrs if key in {"href", "src"} and value)


def git(repo: Path, *args: str, input_bytes: bytes | None = None, allowed: tuple[int, ...] = (0,)) -> bytes:
    """Run a read-only Git query and retain NUL-delimited paths."""
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("git executable not found")
    result = subprocess.run(
        [str(Path(executable).absolute()), "--no-optional-locks", "-C", str(repo), *args],
        input=input_bytes,
        capture_output=True,
        check=False,
    )
    if result.returncode not in allowed:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Git query failed")
    return result.stdout


def repository_root(directory: Path) -> Path:
    """Identify the Git working tree that owns the managed root."""
    return Path(os.fsdecode(git(directory, "rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()


def committed_text(repo: Path, path: Path) -> str | None:
    """Read the HEAD version for legacy detection, including in an unborn repository."""
    name = path.relative_to(repo).as_posix()
    entry = git(repo, "--literal-pathspecs", "ls-tree", "HEAD", "--", name, allowed=(0, 128))
    if not entry:
        return None
    return git(repo, "cat-file", "blob", f"HEAD:{name}").decode("utf-8")


def tracked_files(repo: Path) -> set[Path]:
    """Read tracked files and symlinks, excluding gitlinks and unmerged entries."""
    entries = git(repo, "ls-files", "--stage", "-z").split(b"\0")
    paths = set()
    for entry in filter(None, entries):
        descriptor, name = entry.split(b"\t", 1)
        mode, _, stage = descriptor.split()
        if stage == b"0" and mode in {b"100644", b"100755", b"120000"}:
            paths.add(repo / os.fsdecode(name))
    return paths


def markdown_targets(body: str) -> Iterator[str]:
    """Yield destinations for Markdown links, images and embedded HTML."""
    parser = MarkdownIt("commonmark").enable("table")
    # Inspect every parsed URL, including schemes the renderer normally drops.
    parser.validateLink = lambda url: True
    html = ReferenceHTML()
    environment: dict = {}
    for token in parser.parse(body, environment):
        for item in token.children or [token]:
            if item.type in {"link_open", "image"}:
                target = item.attrGet("href" if item.type == "link_open" else "src")
                if target is not None:
                    yield target
            elif item.type in {"html_inline", "html_block"}:
                html.feed(item.content)
    yield from html.targets
    for definition in environment.get("references", {}).values():
        yield definition["href"]
    for definition in environment.get("duplicate_refs", []):
        yield definition["href"]


def local_path(target: str, parent: Path, *, markdown: bool) -> Path | None:
    """Resolve a portable destination, or skip an external URL and a local anchor."""
    if markdown:
        url = urlsplit(target)
        if url.scheme.lower() in {"http", "https"} and url.hostname:
            return None
        if url.scheme or url.netloc:
            raise ValueError("use a stable HTTP(S) URL or a relative repository path")
        if not url.path and url.fragment:
            return None
        path = unquote(url.path)
    else:
        path = target
    if not path or path.startswith(("/", "~")):
        raise ValueError("use a relative repository file path")
    if "\\" in path or ":" in path:
        raise ValueError("use a relative repository file path")
    return parent / path


def validate_references(document: Path, body: str, files: list[str], repo: Path, tracked: set[Path]) -> None:
    """Validate local targets and reject ignored paths, even when they contain force-added files."""
    targets = [(target, True) for target in markdown_targets(body)]
    targets.extend((target, False) for target in files)
    referenced_paths: dict[Path, str] = {document: str(document.relative_to(repo))}
    for target, markdown in targets:
        try:
            candidate = local_path(target, document.parent if markdown else repo, markdown=markdown)
            if candidate is None:
                continue
            name = Path(os.path.abspath(candidate))
            resolved = candidate.resolve(strict=True)
            if name not in tracked or resolved not in tracked or not resolved.is_file():
                raise ValueError("target must be a file tracked by this Git repository")
            referenced_paths[name] = target
            referenced_paths[resolved] = target
        except (ValueError, OSError, RuntimeError) as exc:
            raise ValueError(f"{document}: invalid reference {target!r}: {exc}") from exc
    directories: dict[Path, str] = {}
    for path, target in referenced_paths.items():
        for directory in path.relative_to(repo).parents:
            if directory != Path("."):
                directories.setdefault(directory, target)
    for directory, target in directories.items():
        if os.path.lexists(repo / directory / ".git"):
            raise ValueError(f"{document}: reference or source belongs to another repository: {target!r}")
    names = b"".join(os.fsencode(path) + b"/\0" for path in directories)
    ignored = git(repo, "check-ignore", "--no-index", "-z", "--stdin", input_bytes=names, allowed=(0, 1))
    if ignored:
        path = Path(os.fsdecode(ignored.split(b"\0", 1)[0]))
        raise ValueError(f"{document}: ignored directory in reference or source: {directories[path]!r}")
