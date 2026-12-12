# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for RSI operator structured action primitives and schema validation."""

from __future__ import annotations

import pytest

from corsi.contracts.actions import ActionPrimitive, validate_action_schema

pytestmark = pytest.mark.unit


def test_validate_action_schema_accepts_primitives_and_rejects_raw_shell() -> None:
    valid_actions: list[dict[str, object]] = [
        {"action": ActionPrimitive.READ_FILE, "path": "src/app.py", "start_line": 1, "end_line": 20},
        {"action": ActionPrimitive.PATCH_FILE, "path": "src/app.py", "diff": "@@ -1 +1 @@\n-a\n+b\n"},
        {"action": ActionPrimitive.RUN_PUBLIC_TESTS, "test_paths": ["tests/public/test_a.py"], "timeout_sec": 30},
        {"action": ActionPrimitive.QUERY_HISTORY, "query": "best score", "limit": 5},
        {"action": ActionPrimitive.SUBMIT_CANDIDATE, "summary": "fixed bug", "changed_files": ["src/app.py"]},
    ]
    for action in valid_actions:
        validate_action_schema(action)

    with pytest.raises(ValueError, match="Forbidden or unknown action"):
        validate_action_schema({"action": "run_shell", "command": "rm -rf /"})

    with pytest.raises(ValueError, match="Unknown fields"):
        validate_action_schema({"action": "read_file", "path": "a.py", "shell": "sh"})

    with pytest.raises(ValueError, match="Missing required fields"):
        validate_action_schema({"action": "read_file"})

    with pytest.raises(ValueError, match="requires string 'diff' or 'content'"):
        validate_action_schema({"action": "patch_file", "path": "a.py"})
