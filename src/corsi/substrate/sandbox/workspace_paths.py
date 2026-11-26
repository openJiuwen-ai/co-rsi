# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Filesystem checks shared by native adapters; not an OS sandbox."""

from pathlib import Path


def is_link(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def checked_directory(directory, *, reject_hardlinks=False):
    """Reject link aliases before reading candidate or Worker workspace files."""
    directory = Path(directory)
    if is_link(directory):
        raise ValueError("Directory links and junctions are unsupported")
    root = directory.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Expected a directory")
    for path in root.rglob("*"):
        if is_link(path):
            raise ValueError("Symlinks and junctions are unsupported")
        if reject_hardlinks and path.is_file() and path.stat().st_nlink > 1:
            raise ValueError("Hard-linked files are unsupported in Worker workspaces")
    return root
