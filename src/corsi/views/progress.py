# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Allowlisted failure diagnostics for experiment summaries."""

import json
import re
from datetime import datetime
from pathlib import Path

def http_failure(value):
    match = re.search(r"Model HTTP (\d{3})\b", str(value))
    if not match:
        return None
    code = match.group(1)
    label = (
        "模型服务拒绝请求，请核对模型名及调用权限" if code in ("401", "403") else "模型服务请求失败"
    )
    return f"{label}（HTTP {code}）"


def failure_reason(root, *, evaluation_ids=None, task_ids=None):
    """Only disclose allowlisted diagnostics, never provider bodies or task content."""
    path = Path(root) / "run/logs/runtime.log"
    since = None
    try:
        command = json.loads((Path(root) / "logs/last-command.json").read_bytes())
        if command.get("at"):
            since = datetime.fromisoformat(command["at"]).timestamp()
    except (OSError, ValueError, TypeError, KeyError):
        pass
    try:
        if path.is_symlink():
            return None
        with path.open("rb") as stream:
            stream.seek(max(0, path.stat().st_size - 512 * 1024))
            lines = stream.read().decode("utf-8", errors="replace").splitlines()
        seen = set()
        for line in reversed(lines):
            try:
                from corsi.compatibility import record as canonical

                event = canonical(json.loads(line))
            except ValueError:
                continue
            if not isinstance(event, dict) or event.get("source") != "corsi":
                continue
            if since is not None:
                try:
                    if datetime.fromisoformat(event["time"]).timestamp() < since:
                        continue
                except (KeyError, ValueError, TypeError):
                    continue
            if event.get("event") not in ("evaluation_call_completed", "run_error"):
                continue
            if evaluation_ids is not None and event.get("evaluation_id") not in evaluation_ids:
                continue
            if task_ids is not None and event.get("task_id") not in task_ids:
                continue
            identity = (event.get("evaluation_id"), event.get("task_id"))
            if not event.get("error") and event.get("event") != "run_error":
                continue
            if identity in seen:
                continue
            seen.add(identity)
            reason = http_failure(event.get("error") or event.get("message", ""))
            if reason:
                return reason
    except (OSError, ValueError):
        pass
    return None

