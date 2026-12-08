# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Bounded regular-file transport shared by sandbox clients and the Broker."""

import base64
import io
import tarfile
from pathlib import PurePosixPath

TRANSPORT = "corsi-stream-settlement-v1"
MAX_BYTES = 16 * 1024 * 1024
MAX_FILES = 4096
ARTIFACT_CHUNK = 1024 * 1024
ARTIFACT_LIMIT = 64 * ARTIFACT_CHUNK
ARTIFACT_LIMIT_CAPABILITY = "artifact_size_limit_v1"
ARTIFACT_RETENTION = 24 * 60 * 60
HISTORY_REQUEST_BYTES = 16 * 1024
HISTORY_RESPONSE_BYTES = 128 * 1024


def artifact_options(value):
    if not isinstance(value, dict) or len(value) > 8:
        raise ValueError("execution_artifacts accepts up to eight paths")
    for path, required in value.items():
        relative_path(path)
        if path == "@logs" or len(path) > 512 or not isinstance(required, bool):
            raise ValueError("Execution artifact paths map to required booleans")
    return dict(value)


def relative_path(value):
    error = "Sandbox paths must be canonical relative paths"
    if not isinstance(value, str) or not value:
        raise ValueError(error)
    if any(char in value for char in ("\\", ":", "\x00")):
        raise ValueError(error)
    if any(part in ("", ".", "..") for part in value.split("/")) or PurePosixPath(value).is_absolute():
        raise ValueError(error)
    return value


def decode_files(files):
    if not isinstance(files, dict) or len(files) > MAX_FILES:
        raise ValueError("Invalid sandbox file manifest")
    result, total = {}, 0
    for name, encoded in files.items():
        relative_path(name)
        if not isinstance(encoded, str) or len(encoded) > MAX_BYTES * 2:
            raise ValueError("Invalid sandbox file encoding")
        data = base64.b64decode(encoded, validate=True)
        total += len(data)
        if total > MAX_BYTES:
            raise ValueError("Sandbox file payload exceeds limit")
        result[name] = data
    return result


def pack_files(files, *, directory_name="task"):
    contents = decode_files(files)
    if "/" in relative_path(directory_name):
        raise ValueError("Sandbox archive root must be one directory")
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        directory = tarfile.TarInfo(directory_name)
        directory.type, directory.mode = tarfile.DIRTYPE, 0o700
        archive.addfile(directory)
        for name, data in contents.items():
            info = tarfile.TarInfo(directory_name + "/" + name)
            info.size, info.mode = len(data), 0o600
            archive.addfile(info, io.BytesIO(data))
    return stream.getvalue()


def unpack_files(raw, prefix):
    """Read without extracting to the host; reject links, devices and duplicates."""
    if len(raw) > MAX_BYTES * 2:
        raise ValueError("Sandbox result archive exceeds limit")
    result, total = {}, 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for index, member in enumerate(archive):
            if index >= MAX_FILES:
                raise ValueError("Too many sandbox archive entries")
            name = relative_path(member.name.rstrip("/"))
            if name != prefix and not name.startswith(prefix + "/"):
                raise ValueError("Sandbox archive escaped its result path")
            if member.isdir():
                continue
            if not member.isfile() or member.size < 0:
                raise ValueError("Sandbox results must be regular files")
            if name in result:
                raise ValueError("Duplicate sandbox result path")
            total += member.size
            if total > MAX_BYTES:
                raise ValueError("Sandbox results exceed limit")
            stream = archive.extractfile(member)
            data = stream.read(member.size + 1)
            if len(data) != member.size:
                raise ValueError("Incomplete sandbox result file")
            result[name] = base64.b64encode(data).decode("ascii")
    return result


def stdout_bytes(raw):
    """Decode bounded Docker non-TTY frames without trusting frame lengths."""
    import struct

    if len(raw) > MAX_BYTES * 2:
        raise ValueError("Sandbox logs exceed limit")
    output, offset = bytearray(), 0
    while offset < len(raw):
        header_end = offset + 8
        if header_end > len(raw):
            raise ValueError("Incomplete Docker log frame")
        channel, size = struct.unpack_from(">B3xI", raw, offset)
        payload_end = header_end + size
        if payload_end > len(raw):
            raise ValueError("Incomplete Docker log payload")
        if channel == 1:
            output.extend(raw[header_end:payload_end])
        offset = payload_end
    return bytes(output)


def audit_from_logs(raw, *, require_latest=False):
    import json

    latest = None
    lines = stdout_bytes(raw).splitlines()
    for line in lines[-1:] if require_latest else lines:
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and isinstance(value.get("corsi_gateway_audit"), dict):
            latest = value["corsi_gateway_audit"]
    if latest is None:
        raise ValueError("Gateway audit is unavailable")
    return {"corsi-gateway-audit.json": base64.b64encode(json.dumps(latest).encode()).decode()}


class TaskCallBudgetError(ValueError):
    """The selected Task requests a call budget the Broker cannot grant."""


def validate_call_budget(max_turns, max_calls, cap):
    """Validate the task's logical and physical limits against the service limit."""
    for field, requested in (("max_turns", max_turns), ("max_calls", max_calls)):
        if field == "max_turns" and requested is None:
            continue  # Codex exposes a physical limit only.
        if type(requested) is not int or not 0 < requested <= cap:
            raise TaskCallBudgetError(f"Task {field} requested {requested}; Broker allows 1 through {cap}")
