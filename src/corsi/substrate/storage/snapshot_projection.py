# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Bounded projection of canonical snapshot JSON, retaining full identity checks."""

import base64
import hashlib
import json
import re

from corsi.contracts.models import FileState, validate_relative_path


def read_selected(stream, snapshot_id, select):
    from corsi.substrate.storage.snapshot_store import SnapshotError, _canonical, _check_id

    decoder = json.JSONDecoder()
    buffer = ""
    limit = 16 * 1024 * 1024

    def fill():
        nonlocal buffer
        chunk = stream.read(65536)
        if not chunk:
            raise SnapshotError("Truncated or invalid snapshot JSON")
        buffer += chunk
        if len(buffer) > limit:
            raise SnapshotError("Snapshot record exceeds projection limit (16 MiB)")

    def token(value):
        nonlocal buffer
        while len(buffer) < len(value):
            fill()
        if not buffer.startswith(value):
            raise SnapshotError("Expected canonical snapshot JSON")
        buffer = buffer[len(value):]

    def value():
        nonlocal buffer
        while True:
            try:
                result, end = decoder.raw_decode(buffer)
                break
            except ValueError:
                fill()
        raw, buffer = buffer[:end], buffer[end:]
        if raw.encode("utf-8") != _canonical(result):
            raise SnapshotError("Noncanonical snapshot record")
        return result

    try:
        token('{"files":{')
        digest = hashlib.sha256(b'{"files":{')
        files, names, previous = {}, set(), None
        while True:
            if not buffer:
                fill()
            if buffer.startswith("}"):
                token("}")
                break
            if previous is not None:
                token(",")
                digest.update(b",")
            name = value()
            validate_relative_path(name)
            if previous is not None and name <= previous:
                raise SnapshotError("Unsorted or duplicate snapshot path")
            if any("/".join(name.split("/")[:i]) in names for i in range(1, len(name.split("/")))):
                raise SnapshotError("File/directory path conflict")
            names.add(name)
            previous = name
            token(":")
            entry = value()
            if (
                not isinstance(entry, dict)
                or set(entry) != {"content", "executable"}
                or not isinstance(entry["executable"], bool)
            ):
                raise SnapshotError("Invalid snapshot file record")
            encoded = entry["content"]
            alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
            encoding_error = "Invalid or noncanonical Base64"
            if not isinstance(encoded, str) or len(encoded) % 4:
                raise SnapshotError(encoding_error)
            if re.fullmatch(r"[A-Za-z0-9+/]*={0,2}", encoded) is None:
                raise SnapshotError(encoding_error)
            if encoded.endswith("=="):
                if len(encoded) < 4 or alphabet.index(encoded[-3]) & 15:
                    raise SnapshotError(encoding_error)
            elif encoded.endswith("="):
                if len(encoded) < 4 or alphabet.index(encoded[-2]) & 3:
                    raise SnapshotError(encoding_error)
            digest.update(_canonical(name) + b":" + _canonical(entry))
            if select(name):
                files[name] = FileState(base64.b64decode(encoded, validate=True), entry["executable"])
        token(',"parent_id":')
        parent = value()
        token(',"root_id":')
        root = value()
        token(',"snapshot_id":')
        stored = value()
        token("}")
        if buffer or stream.read(1):
            raise SnapshotError("Trailing snapshot data")
        _check_id(root)
        _check_id(stored)
        if parent is None:
            if root != stored:
                raise SnapshotError("Invalid root ancestry")
        else:
            _check_id(parent)
            if stored in (parent, root):
                raise SnapshotError("Invalid successor ancestry")
        digest.update(b'},"parent_id":' + _canonical(parent))
        if parent is not None:
            digest.update(b',"root_id":' + _canonical(root))
        digest.update(b"}")
        if stored != snapshot_id or digest.hexdigest() != snapshot_id:
            raise SnapshotError("Snapshot content or ancestry does not match its identifier")
        return files
    except (ValueError, TypeError) as exc:
        raise SnapshotError(f"Invalid projected snapshot: {exc}") from exc
