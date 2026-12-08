# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest

from corsi.views.swebench_reference import _freeze_reference_events
from corsi.views.swebench_trace import tool_actions
from library.domains.swebench.operators.diagnose.trace_comparison import trace_excerpt


def _bash_call(call_id, command):
    return dict(
        type="runtime_event",
        record=dict(
            type="tool/call",
            data=dict(callId=call_id, name="bash", arguments=dict(command=command)),
        ),
    )


def _bash_result(call_id, text, *, protocol_error=False):
    return dict(
        type="runtime_event",
        record=dict(
            type="tool/result",
            data=dict(
                message=dict(
                    toolCallId=call_id,
                    isError=protocol_error,
                    content=[dict(type="text", text=text)],
                )
            ),
        ),
    )


@pytest.mark.parametrize(
    ("command", "action"),
    [
        ("pytest tests/test_one.py", "check"),
        ("cd 'a project' && PYTHONPATH=. timeout 30s .venv/bin/python3.12 -m unittest", "check"),
        ("python tests/runtests.py queries", "check"),
        ("tox -e py312", "check"),
        ("grep 'pytest tests/test_one.py' README.md", "bash"),
        ("python -c 'import pytest; pytest.main()'", "bash"),
        ("cat <<'EOF'\npytest tests/test_one.py\nEOF", "bash"),
        ('python "unterminated', "bash"),
    ],
)
def test_dsh_verification_requires_an_explicit_runner(command, action):
    event = tool_actions([{}, _bash_call("sample", command)], "dsh")[0]
    assert event == dict(
        trace_index=1,
        phase="call",
        tool="bash",
        action=action,
        call_id="sample",
        command=command,
    )


@pytest.mark.parametrize(
    ("command", "result_text", "protocol_error", "outcome"),
    [
        (
            "pytest tests/test_one.py",
            "Output\n[Command finished with exit code 1]",
            False,
            dict(tool_ok=True, shell_exit_code=1, ok=False),
        ),
        (
            "cd /work && pytest --quiet 2>&1",
            "[Command finished with exit code 0]",
            False,
            dict(tool_ok=True, shell_exit_code=0, ok=True),
        ),
        ("pytest | tail -10", "[Command finished with exit code 0]", False, dict(tool_ok=True, shell_exit_code=0)),
        ("pytest; ls", "[Command finished with exit code 0]", False, dict(tool_ok=True, shell_exit_code=0)),
        ("pytest", "[Command finished with exit code 0]\nadditional output", False, dict(tool_ok=True)),
        ("pytest", "Tool unavailable", True, dict(tool_ok=False)),
        (
            "grep 'match' | head",
            "Your command timed out after 300 seconds or experienced an OOM error. Below is partial output:\npartial",
            False,
            dict(tool_ok=True, ok=False, shell_stop="timeout_or_oom", shell_timeout_seconds=300),
        ),
    ],
)
def test_dsh_bash_outcome_distinguishes_tool_ack_and_shell_status(command, result_text, protocol_error, outcome):
    _, result = tool_actions(
        [_bash_call("run", command), _bash_result("run", result_text, protocol_error=protocol_error)],
        "dsh",
    )
    action = "bash" if command.startswith("grep") else "check"
    assert result == dict(trace_index=1, phase="result", tool="bash", action=action, call_id="run", **outcome)


def test_dsh_verification_survives_reference_freeze_and_ahe_excerpt():
    ordinary = [_bash_call(str(i), f"cat {'long_' * 50}.{i}") for i in range(24)]
    runner = "cd /sandbox/work && python3 -m pytest tests/test_example.py"
    check = _bash_call("run", runner)
    result = _bash_result("run", "Output\n[Command finished with exit code 1]")
    projected = tool_actions([*ordinary, check, result, *ordinary], "dsh")
    frozen = _freeze_reference_events(projected)
    assert len(frozen) == 33
    assert frozen[0] == dict(omitted_events=len(projected) - 32)
    assert [i["trace_index"] for i in frozen[1:]] == sorted(i["trace_index"] for i in frozen[1:])

    budget = 60000 // (24 * 2)
    encoded = trace_excerpt(frozen, budget)
    assert len(encoded) <= budget
    verification = [event for event in json.loads(encoded)["events"] if event["action"] == "check"]
    assert verification == [
        dict(trace_index=24, phase="call", tool="bash", action="check", call_id="run", command=runner),
        dict(trace_index=25, phase="result", tool="bash", action="check", call_id="run", ok=False),
    ]
