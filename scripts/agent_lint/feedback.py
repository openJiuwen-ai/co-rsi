"""Translate native edit and stop events into session-local diagnostics."""

import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def reply(event, message):
    if event["hook_event_name"] == "Stop":
        return {"decision": "block", "reason": message}
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}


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
    stop = event["hook_event_name"] == "Stop"
    if stop and event.get("stop_hook_active"):
        return {}
    from check import ROOT, changed

    rule_file = "scripts/ut_selection.json"
    if stop:
        paths = changed(ROOT, "*.md", "*.py", rule_file, "tests/system_tests/")
    else:
        args = event["tool_input"]
        names = (
            [args["file_path"]]
            if "file_path" in args
            else re.findall(
                r"^\*\*\* (?:Update File|Add File|Delete File|Move to): (.+)$", args.get("command", ""), re.M
            )
        )
        paths = {(Path(event.get("cwd", ROOT)) / name).resolve() for name in names}
    result = check_developer_files(event, paths)
    if stop:
        diagnostic = python_diagnostic(ROOT, paths)
        if diagnostic:
            result = reply(event, "\n".join(filter(None, (result.get("reason"), diagnostic))))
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
            message = f"本地验证变更的 ST，并说明运行结果或环境缺口：\n{command}"
            return reply(event, "\n".join(filter(None, (result.get("reason"), message))))
    return result


def check_developer_files(event, paths):
    from check import ROOT, diagnostics

    stop = event["hook_event_name"] == "Stop"
    if ROOT / "scripts/ut_selection.json" in paths:
        result = subprocess.run(
            [sys.executable, "scripts/select_ut.py", "--check-rules", "--light"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode:
            return reply(event, result.stderr.strip() or result.stdout.strip())
    paths = {p for p in paths if p.is_relative_to(ROOT) and p.suffix == ".md"}
    if not paths and not stop:
        return {}
    session = hashlib.sha256(f"{ROOT}:{event['session_id']}".encode()).hexdigest()
    cache = Path(tempfile.gettempdir()) / f"corsi-agent-lint-{os.getuid()}"
    cache.mkdir(mode=0o700, exist_ok=True)
    state = cache / session
    if not paths and not state.exists():
        return {}
    with (cache / (session + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old = json.loads(state.read_text()) if state.exists() else []
        # Recheck previously diagnosed sources, including when the fix touches another file.
        paths.update(ROOT / issue.split(":", 1)[0] for issue in old)
        if stop:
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
            issues = diagnostics(ROOT, paths, parsed)
            payload = json.dumps({"version": version, "entries": parsed})
            if previous_payload != payload:
                with tempfile.NamedTemporaryFile(mode="w", dir=cache, delete=False) as f:
                    f.write(payload)
                os.replace(f.name, parse_file)
        else:
            issues = diagnostics(ROOT, paths)
        if old == issues:
            return {}
        if issues:
            with tempfile.NamedTemporaryFile(mode="w", dir=cache, delete=False) as f:
                json.dump(issues, f)
            os.replace(f.name, state)
        else:
            state.unlink(missing_ok=True)
    new = [issue for issue in issues if issue not in old]
    if new:
        return reply(event, "开发文档 Lint\n" + "\n".join(new))
    if old and not issues and not stop:
        return reply(event, "此前的开发文档诊断已修复。")
    return {}


if __name__ == "__main__":
    event = json.load(sys.stdin)
    try:
        result = handle(event)
    except Exception as exc:
        result = reply(event, f"开发文档检查未完成：{exc}。在项目开发环境运行 python scripts/agent_lint/check.py")
    json.dump(result, sys.stdout, ensure_ascii=False)
