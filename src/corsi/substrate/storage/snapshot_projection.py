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
    metadata_limit = 16 * 1024 * 1024

    def fill():
        nonlocal buffer
        chunk = stream.read(65536)
        if not chunk:
            raise SnapshotError("Truncated or invalid snapshot JSON")
        buffer += chunk
        if len(buffer) > metadata_limit:
            raise SnapshotError("Snapshot metadata exceeds projection limit (16 MiB)")

    def token(value):
        nonlocal buffer
        length = len(value)
        while len(buffer) < length:
            fill()
        if not buffer.startswith(value):
            raise SnapshotError("Expected canonical snapshot JSON")
        buffer = buffer[length:]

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

    def content(digest, selected):
        nonlocal buffer
        decoded = bytearray() if selected else None
        error = "Invalid or noncanonical Base64"
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        while True:
            end = buffer.find('"')
            final = end >= 0
            if not final:
                # Keep the last quartet until the closing quote confirms padding is final.
                end = max(0, (len(buffer) // 4 - 1) * 4)
                if not end:
                    fill()
                    continue
            block = buffer[:end]
            pattern = r"[A-Za-z0-9+/]*={0,2}" if final else r"[A-Za-z0-9+/]*"
            if len(block) % 4 or re.fullmatch(pattern, block) is None:
                raise SnapshotError(error)
            if block.endswith("==") and alphabet.index(block[-3]) & 15:
                raise SnapshotError(error)
            if block.endswith("=") and not block.endswith("==") and alphabet.index(block[-2]) & 3:
                raise SnapshotError(error)
            encoded = block.encode("ascii")
            digest.update(encoded)
            if decoded is not None:
                decoded.extend(base64.b64decode(encoded, validate=True))
            buffer = buffer[end:]
            if final:
                return bytes(decoded) if decoded is not None else None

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
            prefix = ':{"content":"'
            token(prefix)
            digest.update(_canonical(name) + prefix.encode())
            decoded = content(digest, select(name))
            suffix = '","executable":'
            token(suffix)
            executable = value()
            if not isinstance(executable, bool):
                raise SnapshotError("Invalid snapshot executable bit")
            token("}")
            digest.update(suffix.encode() + _canonical(executable) + b"}")
            if decoded is not None:
                files[name] = FileState(decoded, executable)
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
