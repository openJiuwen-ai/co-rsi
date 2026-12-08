# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Project observed JiuwenSwarm and DSH tool calls for comparison."""

import json
import re
import shlex
from hashlib import sha256

_NATIVE_ACTIONS = {"list_files": "locate", "read_file": "inspect", "write_file": "edit"}
_CD_PREFIX = re.compile(r"""\A\s*cd[ \t]+(?:[^\s'"\\;&|<>]+|'[^'\r\n]+'|"[^"\r\n]+")[ \t]*&&[ \t]*""")
_SHELL_ASSIGNMENT = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]*=")
_PYTHON_EXECUTABLE = re.compile(r"python(?:[23](?:\.\d+)?)?")
_COMPOUND_SHELL = re.compile(r"[|;\r\n]|(?<![<>])&")
_DSH_EXIT_FOOTER = re.compile(r"\[Command finished with exit code (-?\d+)\]")
_DSH_INTERRUPTION_HEADER = re.compile(
    r"Your command timed out after (\d+) seconds or experienced an OOM error\. "
    r"Below is partial output:"
)


def _object(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def _snapshot(record, backend):
    if backend == "jiuwenswarm":
        kind = record.get("event_type", record.get("type"))
        payload = _object(record.get("payload"))
        call = _object(payload.get("tool_call"))
        function = _object(call.get("function"))
        arguments = _object(function.get("arguments", call.get("arguments", payload.get("arguments"))))
        return (
            {"chat.tool_call": "call", "chat.tool_result": "result"}.get(kind),
            call.get("tool_call_id", call.get("id", payload.get("tool_call_id"))),
            function.get("name", call.get("name", payload.get("tool_name"))),
            arguments,
            payload.get("success"),
        )
    kind = record.get("type", record.get("event_type"))
    data = _object(record.get("data"))
    message = _object(data.get("message"))
    error = message.get("isError")
    return (
        {"tool/call": "call", "tool/result": "result"}.get(kind),
        data.get("callId", message.get("toolCallId")),
        data.get("name"),
        _object(data.get("arguments", data.get("input"))),
        not error if isinstance(error, bool) else None,
    )


def _dsh_verification(command):
    """Recognize an explicit test runner at the start of a Bash command."""
    if not isinstance(command, str):
        return False
    words = shlex.shlex(_CD_PREFIX.sub("", command, count=1), posix=True, punctuation_chars=True)
    words.whitespace_split = True
    try:
        executable = next(words, "")
        while _SHELL_ASSIGNMENT.match(executable):
            executable = next(words, "")
        if executable == "timeout" and re.fullmatch(r"\d+(?:\.\d+)?[smhd]?", next(words, "")):
            executable = next(words, "")
        program = executable.rsplit("/", 1)[-1]
        if program in ("pytest", "tox"):
            return True
        if _PYTHON_EXECUTABLE.fullmatch(program):
            argument = next(words, "")
            if argument == "-m":
                return next(words, "") in ("pytest", "unittest", "tox")
            return argument.rsplit("/", 1)[-1] == "runtests.py"
    except ValueError:
        pass
    return False


def _dsh_bash_outcome(record, direct):
    """Interpret DSH Bash's result framing without reading arbitrary stdout as status."""
    data = _object(record.get("data"))
    content = _object(data.get("message")).get("content")
    if not isinstance(content, list) or len(content) != 1:
        return {}
    block = _object(content[0])
    text = block.get("text")
    if block.get("type") != "text" or not isinstance(text, str) or not text.strip():
        return {}
    lines = text.rstrip().splitlines()
    interruption = _DSH_INTERRUPTION_HEADER.fullmatch(lines[0])
    if interruption:
        return dict(ok=False, shell_stop="timeout_or_oom", shell_timeout_seconds=int(interruption[1]))
    footer = _DSH_EXIT_FOOTER.fullmatch(lines[-1])
    if not footer:
        return {}
    code = int(footer[1])
    outcome = dict(shell_exit_code=code)
    # A zero status for a pipeline or command list can come from its last command.
    if code != 0 or direct:
        outcome["ok"] = code == 0
    return outcome


def tool_actions(trace, backend):
    """Return observed actions with a stable offset into the original trace."""
    event_type = {"jiuwenswarm": "upstream_record", "dsh": "runtime_event"}[backend]
    calls = {}
    events = []
    for offset, step in enumerate(trace):
        if not isinstance(step, dict) or step.get("type") != event_type:
            continue
        record = _object(step.get("record"))
        phase, call_id, tool, arguments, success = _snapshot(record, backend)
        if phase is None:
            continue
        event = dict(trace_index=offset, phase=phase)
        action = _NATIVE_ACTIONS.get(tool, tool) if isinstance(tool, str) else None
        direct = False
        if backend == "dsh" and phase == "call" and tool == "bash":
            command = arguments.get("command")
            if _dsh_verification(command):
                action = "check"
            if isinstance(command, str):
                direct = not _COMPOUND_SHELL.search(_CD_PREFIX.sub("", command, count=1).strip())
        if isinstance(call_id, str):
            event["call_id"] = call_id
            if phase == "call" and isinstance(tool, str):
                calls[call_id] = (tool, action, direct)
            if phase == "result":
                tool, action, direct = calls.get(call_id, (tool, action, direct))
        if isinstance(tool, str):
            event.update(tool=tool, action=action)
        if backend == "dsh" and phase == "result" and tool == "bash":
            if isinstance(success, bool):
                event["tool_ok"] = success
            event.update(_dsh_bash_outcome(record, direct))
        elif isinstance(success, bool):
            event["ok"] = success
        for key in ("path", "file_path", "command"):
            if isinstance(arguments.get(key), str):
                event[key] = arguments[key][:350]
        events.append(event)
    return events


def _successful_result(call):
    result = call.get("result")
    if not call.get("error") and isinstance(result, dict):
        return result
    return None


def scored_execution(item):
    """Select the Target and score that completed, ignoring retry artifacts."""
    if item.get("status") != "graded" or item.get("score_source") != "graded":
        return None, None
    calls = item.get("calls", ())
    grade_calls = [index for index, call in enumerate(calls) if call.get("stage") == "grade"]
    grade = None
    if grade_calls:
        grade_index = grade_calls[-1]
        grade = _successful_result(calls[grade_index])
        if grade is None:
            return None, None
        calls = calls[:grade_index]
    for call in reversed(calls):
        if call.get("stage") != "execute":
            continue
        result = _successful_result(call)
        if (
            result is not None
            and result.get("status", "completed") == "completed"
            and isinstance(result.get("output"), dict)
        ):
            return result, grade
    return None, grade


def _artifact_refs(result, prefix):
    return [ref for ref in result.get("artifacts", ()) if ref["path"].startswith(prefix)]


def git_patch_reference(execution):
    """Select the named patch while allowing archived inline evidence."""
    from corsi.substrate.preparation import execution_artifact_references

    return execution_artifact_references(execution).get("git_patch")


def _is_grade_artifact(path):
    # Older archives recorded grades directly, while BenchmarkContext
    # namespaces them by the managed grading call.
    managed_grade = path.startswith("grading-evidence/") and "/swebench-grades/" in path
    return path.startswith("swebench-grades/") or managed_grade


def workspace_stop_reasons(trace):
    """Read workspace stop reasons from current and historical traces."""
    for step in trace:
        reason = step.get("reason")
        if step.get("type") in ("workspace_stop", "swebench_stop") and isinstance(reason, str):
            yield reason


def scored_trace(item, *, backend, content_id, private_grade=False):
    """Read one scored task's output and distinguish missing evidence from 0."""
    execution, grade = scored_execution(item)
    if execution is None:
        return None
    output = execution["output"]
    if (
        output.get("task_id") != item["task_id"]
        or output.get("content_id") != content_id
        or any(output.get(key) != item[key] for key in ("repetition", "snapshot_id"))
    ):
        raise ValueError("Scored trace and task identity differ")
    patch = output.get("model_patch")
    score = item.get("scores", {}).get("resolved")
    if not isinstance(patch, str) or type(score) not in (float, int) or score not in (0, 1):
        return None
    patch_ref = git_patch_reference(execution)
    traces = [ref for ref in _artifact_refs(execution, "agent-outputs/") if ref != patch_ref]
    grades = [ref for ref in (grade or {}).get("artifacts", ()) if _is_grade_artifact(ref["path"])]
    if len(traces) != 1 or (private_grade and len(grades) != 1):
        return None
    steps = output.get("trace") or ()
    events = tool_actions(steps, backend)
    stops = list(workspace_stop_reasons(steps))
    return dict(
        snapshot_id=item["snapshot_id"],
        resolved=score,
        trace=traces[0],
        grade=grades[0] if private_grade else None,
        events=events,
        patch_empty=not patch.strip(),
        patch_sha256=patch_ref["sha256"] if patch_ref else sha256(patch.encode("utf-8")).hexdigest(),
        termination=stops[-1] if stops else "completed",
    )
