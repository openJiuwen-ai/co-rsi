"""Collect repository diagnostics at Stop."""

import fcntl
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def is_antigravity(event):
    return "hookEventName" in event


def stop_reply(event, reason):
    return {"decision": "continue" if is_antigravity(event) else "block", "reason": reason}


def python_diagnostic(root, paths):
    files = sorted(p.relative_to(root) for p in paths if p.suffix == ".py" and p.is_file() and not p.is_symlink())
    if not files:
        return ""
    executable = Path(sys.executable).with_name("ruff")
    ruff = str(executable) if executable.is_file() else shutil.which("ruff")
    if not ruff:
        return "找不到 Ruff，请安装项目的开发依赖。"
    result = subprocess.run(
        [ruff, "check", "--no-fix", "--output-format=concise", "--", *files], cwd=root, capture_output=True, text=True,
    )
    return (result.stdout + result.stderr).strip() if result.returncode else ""


def handle(event):
    if event.get("stop_hook_active") or event.get("continuationActive"):
        return {}
    reason = event.get("terminationReason")
    if reason and reason != "NO_TOOL_CALL":
        return {}
    from check import ROOT, changed

    rule_file = "scripts/ut_selection.json"
    paths = changed(ROOT, "*.md", "*.py", rule_file, "tests/system_tests/")
    messages = []
    if ROOT / rule_file in paths:
        result = subprocess.run(
            [sys.executable, "scripts/select_ut.py", "--check-rules", "--light"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            messages.append(result.stderr.strip() or result.stdout.strip() or "UT 选例规则校验失败。")
    session = event.get("conversationId") or event["session_id"]
    messages.extend(document_and_example_diagnostics(session, {p for p in paths if p.suffix == ".md"}))
    diagnostic = python_diagnostic(ROOT, paths)
    if diagnostic:
        messages.append(diagnostic)
    tests = []
    for path in paths:
        if not path.is_relative_to(ROOT / "tests/system_tests"):
            continue
        if not (path.match("test_*.py") or path.match("*_test.py")):
            continue
        if path.is_file() and path.resolve() == path:
            tests.append(str(path.relative_to(ROOT)))
    if tests:
        command = shlex.join(["uv", "run", "--all-extras", "pytest", "--", *sorted(tests)])
        messages.append(f"本地验证变更的 ST，并说明运行结果或环境缺口：\n{command}")
    return stop_reply(event, "\n".join(messages)) if messages else {}


def document_and_example_diagnostics(session_id, paths):
    from check import ROOT, diagnostics, example_diagnostics, instruction_diagnostics, reference_diagnostics

    session = hashlib.sha256(f"{ROOT}:{session_id}".encode()).hexdigest()
    cache = Path(tempfile.gettempdir()) / f"corsi-agent-lint-{os.getuid()}"
    cache.mkdir(mode=0o700, exist_ok=True)
    state = cache / session
    with (cache / (session + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old = json.loads(state.read_text()) if state.exists() else []
        # Recheck previously diagnosed sources, including when the fix touches another file.
        paths.update(ROOT / issue.split(":", 1)[0] for issue in old)
        # A checker update invalidates entries across working-tree revisions.
        from check import __file__ as checker

        version = hashlib.sha256(Path(checker).read_bytes()).hexdigest()
        parse_file = cache / (session + ".parse")
        try:
            previous_payload = parse_file.read_text()
            saved = json.loads(previous_payload)
        except (FileNotFoundError, ValueError):
            previous_payload = ""
            saved = {}
        parsed = saved.get("entries", {}) if saved.get("version") == version else {}
        issues = diagnostics(ROOT, paths, parsed) if paths else []
        issues.extend(reference_diagnostics(ROOT, paths or None))
        issues.extend(instruction_diagnostics(ROOT))
        issues.extend(example_diagnostics(ROOT))
        payload = json.dumps({"version": version, "entries": parsed})
        if previous_payload != payload:
            with tempfile.NamedTemporaryFile(mode="w", dir=cache, delete=False) as f:
                f.write(payload)
            os.replace(f.name, parse_file)
        if old == issues:
            return []
        if issues:
            with tempfile.NamedTemporaryFile(mode="w", dir=cache, delete=False) as f:
                json.dump(issues, f)
            os.replace(f.name, state)
        else:
            state.unlink(missing_ok=True)
    return [issue for issue in issues if issue not in old]


if __name__ == "__main__":
    event = json.load(sys.stdin)
    try:
        result = handle(event)
    except Exception as exc:
        result = stop_reply(event, f"Stop 检查未完成：{exc}")
    json.dump(result, sys.stdout, ensure_ascii=False)
