# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Durable local-file operations shared by archive records and their artifacts."""

import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path

from corsi.contracts.models import validate_relative_path


def encode_json(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def sync_directory(directory: Path) -> None:
    """Sync POSIX directory entries after writing a file or creating a directory."""
    if os.name == "nt":
        # Windows has no unprivileged directory equivalent of fsync. Publishing
        # files uses a write-through rename and archive appends flush the file.
        return
    descriptor = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _plain_directory(path: Path) -> bool:
    info = path.lstat()
    return stat.S_ISDIR(info.st_mode) and not (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _publish_windows(temporary, destination, *, replace):
    import ctypes
    from ctypes import wintypes

    move = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
    move.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    move.restype = wintypes.BOOL
    flags = 0x8 | int(replace)  # MOVEFILE_WRITE_THROUGH | optional REPLACE_EXISTING
    if not move(str(temporary), str(destination), flags):
        error = ctypes.get_last_error()
        if not replace and error in {80, 183}:
            if read_regular(destination.parent, destination.name) == temporary.read_bytes():
                return
            raise ValueError(f"Existing artifact differs: {destination}")
        raise ctypes.WinError(error)


def ensure_directory(directory: Path) -> None:
    if directory.exists() or directory.is_symlink():
        if not _plain_directory(directory):
            raise ValueError(f"Not a regular directory: {directory}")
        return
    ensure_directory(directory.parent)
    try:
        directory.mkdir()
    except FileExistsError:
        if not _plain_directory(directory):
            raise ValueError(f"Not a regular directory: {directory}") from None
    sync_directory(directory.parent)


def checked_path(root: Path, relative: str, *, create_parents: bool = False) -> Path:
    validate_relative_path(relative)
    if not _plain_directory(root):
        raise ValueError(f"Not a regular run directory: {root}")
    current = root
    for part in relative.split("/")[:-1]:
        current /= part
        if create_parents:
            ensure_directory(current)
        elif not _plain_directory(current):
            raise ValueError(f"Artifact path traverses a non-directory: {current}")
    path = root / relative
    if (path.exists() or path.is_symlink()) and not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Not a regular file: {path}")
    return path


def read_regular(root: Path, relative: str) -> bytes:
    path = checked_path(root, relative)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError(f"Not a regular file: {path}")
        return stream.read()


def durable_publish(path: Path, data: bytes, *, replace: bool = False) -> None:
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=".archive-", delete=False
        ) as stream:
            temporary = Path(stream.name)
            if stream.write(data) != len(data):
                raise OSError("Incomplete temporary-file write")
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == "nt":
            _publish_windows(temporary, path, replace=replace)
        elif replace:
            os.replace(temporary, path)
        else:
            try:
                os.link(temporary, path)
            except FileExistsError:
                if read_regular(path.parent, path.name) != data:
                    raise ValueError(f"Existing artifact differs: {path}") from None
                with path.open("rb") as stream:
                    os.fsync(stream.fileno())
        sync_directory(path.parent)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def artifact_digest(root: Path, relative: str) -> str:
    return hashlib.sha256(read_regular(root, relative)).hexdigest()


_SECRET_KEYS = frozenset(
    {
        "token",
        "password",
        "passwd",
        "secret",
        "api_key",
        "apikey",
        "access_token",
        "refresh_token",
        "authorization",
        "client_secret",
        "private_key",
    }
)


def redact(value: object, secrets: tuple[str, ...] = ()) -> object:
    """Redact credential fields and caller-supplied secret values, preserving token counts."""
    if isinstance(value, dict):
        return {
            key: "[REDACTED]"
            if key.lower().replace("-", "_") in _SECRET_KEYS
            else redact(item, secrets)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item, secrets) for item in value]
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, "[REDACTED]")
    return value
