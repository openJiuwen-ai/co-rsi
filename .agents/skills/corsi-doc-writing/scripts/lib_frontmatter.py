# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Parse and validate document metadata independently of the file system and Git."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import yaml

_FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)^---[ \t]*\r?(?:\n|\Z)", re.M | re.S)
_COMMON_FIELDS = ("title", "type", "author", "author_email")
_MANAGED_FIELDS = _COMMON_FIELDS + ("id", "modules", "files")
_LEGACY_DESIGN_DIRS = {"proposals", "active", "archive"}
_MODULE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_SPEC_NAME = re.compile(r"S-(0[1-9]|[1-9][0-9]+)-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
_DATED_NAME = re.compile(r"([DN])-([0-9]{8})-([a-z0-9]+(?:-[a-z0-9]+)*)")


def dated_topic(name: str, kind: str) -> str:
    """Validate a dated document name and return its module or topic."""
    match = _DATED_NAME.fullmatch(name)
    if match is None or match[1] != kind:
        raise ValueError(f"use {kind}-YYYYMMDD-<module or topic>")
    try:
        datetime.strptime(match[2], "%Y%m%d")
    except ValueError as exc:
        raise ValueError("document date must be a valid YYYYMMDD date") from exc
    return match[3]


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Return the YAML mapping and the Markdown body."""
    match = _FRONTMATTER.match(text)
    if match is None:
        if text.split("\n", 1)[0].rstrip() == "---":
            raise ValueError("unclosed frontmatter")
        return {}, text
    metadata = yaml.safe_load(match.group(1))
    if metadata is None:
        metadata = {}
    if not isinstance(metadata, dict):
        raise ValueError("frontmatter must be a mapping")
    return metadata, text[match.end():]


def is_legacy(path: Path, committed_text: str) -> bool:
    """Recognize historical layouts and Specs predating the current schema."""
    parts = path.parts
    if len(parts) > 1 and parts[0] in {"features", "bugfix"}:
        return True
    if len(parts) > 1 and parts[0] == "designs":
        return len(parts) == 2 or parts[1] in _LEGACY_DESIGN_DIRS
    if len(parts) > 1 and parts[0] == "specs":
        committed, _ = parse_frontmatter(committed_text)
        return any(field not in committed for field in _MANAGED_FIELDS)
    return False


def validate_metadata(path: Path, metadata: dict, *, legacy: bool) -> list[str]:
    """Validate the selected source and return its declared repository file paths."""
    for field in ("author", "author_email", "author_note"):
        value = metadata.get(field)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"{field} must be a nonempty string or null")

    for field in ("modules", "files", "designs"):
        value = metadata.get(field)
        if value is None and legacy:
            continue
        if field not in metadata:
            continue
        if not isinstance(value, list) or any(
            not isinstance(item, str) or not item.strip() for item in value
        ):
            raise ValueError(f"{field} must be a list of nonempty strings")

    if legacy:
        owner = metadata.get("owner")
        if owner is not None and (not isinstance(owner, str) or not owner.strip()):
            raise ValueError("historical owner must be a nonempty string or null")
        if owner is not None and metadata.get("author") not in (None, owner):
            raise ValueError("author conflicts with historical owner")
    else:
        validate_current_metadata(path, metadata)
    return metadata.get("files") or []


def validate_current_metadata(path: Path, metadata: dict) -> None:
    """Check explicit fields and their relation to a current document's location."""
    parts = path.parts
    section = parts[0] if len(parts) > 1 else ""
    expected_type = {"designs": "D", "specs": "S", "notes": "N"}.get(section, "reference")
    if section in {"features", "bugfix"}:
        raise ValueError("this path is reserved for historical documents")
    if "owner" in metadata:
        raise ValueError("use author instead of the historical owner field")
    required = _COMMON_FIELDS if expected_type == "reference" else _MANAGED_FIELDS
    missing = [field for field in required if field not in metadata]
    if missing:
        raise ValueError(f"missing required fields: {', '.join(missing)}")
    if not isinstance(metadata["title"], str) or not metadata["title"].strip():
        raise ValueError("title must be a nonempty string")
    if metadata["author"] is None and metadata.get("author_note") is None:
        raise ValueError("author is null; record the reason in author_note")
    if metadata["type"] != expected_type:
        raise ValueError(f"type must be {expected_type}")
    if expected_type == "reference":
        return
    if not metadata["modules"] or any(not _MODULE.fullmatch(item) for item in metadata["modules"]):
        raise ValueError("modules must contain module keys in kebab-case")
    module = parts[1]
    if expected_type == "D":
        if len(parts) != 3 or path.name != "design.md":
            raise ValueError("use designs/D-YYYYMMDD-<module>/design.md")
        topic = dated_topic(module, "D")
        if metadata["id"] != module or metadata["modules"] != [topic]:
            raise ValueError("module Design requires matching id and modules")
        return
    if expected_type == "S":
        if len(parts) != 2 or not _SPEC_NAME.fullmatch(path.name):
            raise ValueError("use specs/S-NN-<topic>.md with a positive, zero-padded number")
    else:
        if len(parts) != 2 or path.suffix != ".md":
            raise ValueError("use notes/N-YYYYMMDD-<topic>.md")
        dated_topic(path.stem, "N")
    if metadata["id"] != path.stem:
        raise ValueError(f"{expected_type} id must match the filename stem")
