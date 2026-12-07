# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import base64
import sys
import time

import pytest

from corsi.kernel.execution.supervisor import ExecutionUncertain
from corsi.substrate.sandbox import SandboxError, execute


def request(code):
    return dict(
        run_id="run",
        execution_id="one",
        task_id="task",
        profile="process",
        deadline=time.time() + 10,
        argv=[sys.executable, "-c", code],
        files={},
        result_paths=[],
    )


def test_process_result_reused_and_payload_conflict_rejected(tmp_path):
    dispatches = tmp_path / "dispatches.txt"
    payload = request(
        "from pathlib import Path\n"
        f"with Path({str(dispatches)!r}).open('a', encoding='utf-8') as stream:\n"
        "    stream.write('run\\n')\n"
        "print('done')"
    )
    result = execute(payload, directory=tmp_path)
    assert result["status"] == "completed" and result["cleanup_confirmed"]
    assert base64.b64decode(result["result"]["stdout"]) == b"done\n"
    assert execute(payload, directory=tmp_path)["result"] == result["result"]
    with pytest.raises(ExecutionUncertain):
        execute(dict(payload, argv=[sys.executable, "-c", "print('other')"]), directory=tmp_path)
    assert dispatches.read_text(encoding="utf-8").splitlines() == ["run"]


def test_expired_process_never_starts(tmp_path):
    payload = dict(request("raise AssertionError('must not start')"), deadline=time.time() - 1)
    with pytest.raises(TimeoutError):
        execute(payload, directory=tmp_path)
    assert not list(tmp_path.glob("*-workspace"))


def test_restricted_cannot_silently_fallback(tmp_path):
    with pytest.raises(SandboxError, match="unavailable"):
        execute(dict(request("print(1)"), profile="restricted"), directory=tmp_path)
