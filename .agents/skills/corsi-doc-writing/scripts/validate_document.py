#!/usr/bin/env python3
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate selected managed documents without changing files or the Git index."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Direct invocation must not create bytecode files for the imported helpers.
sys.dont_write_bytecode = True

import yaml  # noqa: E402
from document_support import committed_text, repository_root, tracked_files, validate_references  # noqa: E402
from lib_frontmatter import is_legacy, parse_frontmatter, validate_metadata  # noqa: E402


def validate_spec_number(path: Path) -> None:
    """Check the selected Spec against siblings, including not-yet-staged drafts."""
    number = int(path.name.split("-", 2)[1])
    for sibling in path.parent.glob("S-*.md"):
        match = re.match(r"S-([0-9]+)-", sibling.name)
        if sibling != path and match and int(match[1]) == number:
            raise ValueError(f"duplicate Spec number S-{number:02d}: {path.name}, {sibling.name}")


def validate_documents(root: Path, documents: list[Path], *, current_schema: bool = False) -> int:
    """Check the requested source documents against the current Git worktree."""
    root = root.resolve()
    repo = repository_root(root)
    tracked = tracked_files(repo)
    paths = dict.fromkeys(path.absolute() for path in documents)
    for path in paths:
        if path != path.resolve() or not path.is_relative_to(root) or not path.is_relative_to(repo):
            raise ValueError(f"{path}: select a source Markdown file inside the managed root")
        if not path.is_file() or path.suffix != ".md":
            raise ValueError(f"{path}: expected a Markdown file")
        if path.name == "INDEX.md" or path.is_relative_to(root / "designs" / "testing"):
            raise ValueError(f"{path}: excluded from managed source documents")
        if path not in tracked:
            raise ValueError(f"{path}: source document must be tracked by Git")
        try:
            metadata, body = parse_frontmatter(path.read_text(encoding="utf-8"))
            relative = path.relative_to(root)
            original = (
                committed_text(repo, path)
                if not current_schema
                and relative.parts[0]
                in {
                    "designs",
                    "specs",
                    "features",
                    "bugfix",
                }
                else None
            )
            legacy = original is not None and is_legacy(relative, original)
            files = validate_metadata(relative, metadata, legacy=legacy)
            if not legacy and metadata.get("type") == "S":
                validate_spec_number(path)
        except (ValueError, yaml.YAMLError) as exc:
            raise ValueError(f"{path}: {exc}") from exc
        validate_references(path, body, files, repo, tracked)
    return len(paths)


def main(argv: list[str] | None = None) -> int:
    """Report validation results for explicitly selected paths."""
    repo = Path(__file__).resolve().parents[4]
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=repo / ".agents/agent-docs")
    parser.add_argument("--document", type=Path, action="append", required=True)
    parser.add_argument(
        "--current-schema", action="store_true", help="require current metadata even for committed files"
    )
    args = parser.parse_args(argv)
    try:
        count = validate_documents(args.root, args.document, current_schema=args.current_schema)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Document validation failed: {exc}", file=sys.stderr)
        return 2
    print(f"Validated {count} source document(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
