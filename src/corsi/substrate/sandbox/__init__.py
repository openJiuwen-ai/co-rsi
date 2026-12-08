# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared execution entry; process is trusted execution, not a security boundary."""

import math

from .client import BrokerClient as BrokerClient
from .client import SandboxError
from .payload import decode_files, relative_path


def execute(request, *, directory=None, client=None, cancelled=lambda: False):
    """Dispatch one fixed-deadline execution without implicit profile fallback."""
    if request.get("profile") == "restricted":
        raise SandboxError("restricted is unavailable until platform isolation acceptance passes")
    if request.get("profile") == "container":
        if client is None:
            from .client import client_from_environment

            client = client_from_environment()
        return client.execute(request, cancelled=cancelled)
    if request.get("profile") != "process" or directory is None:
        raise ValueError("Process sandbox requires an explicit evidence directory")
    if any(not isinstance(request.get(key), str) or not request[key] for key in ("run_id", "task_id")):
        raise ValueError("Sandbox run and task identities are required")
    error = "Invalid process sandbox request"
    execution_id = request.get("execution_id")
    if not isinstance(execution_id, str) or not execution_id:
        raise ValueError(error)
    deadline = request.get("deadline")
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError(error)
    argv = request.get("argv")
    if not isinstance(argv, list) or not argv:
        raise ValueError(error)
    if any(not isinstance(value, str) or "\x00" in value for value in argv):
        raise ValueError(error)
    decode_files(request["files"])
    if not isinstance(request["result_paths"], list):
        raise ValueError("Invalid sandbox result paths")
    for path in request["result_paths"]:
        relative_path(path)
    from .process import execute as process_execute

    return process_execute(request, directory, cancelled)
