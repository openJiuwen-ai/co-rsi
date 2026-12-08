"""Exercise both edit protocols and the shell-edit fallback against a real worktree."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.paths import git_executable

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def project(tmp_path):
    for directory in ("scripts/agent_lint", ".codex", ".claude"):
        shutil.copytree(ROOT / directory, tmp_path / directory)
    subprocess.run([git_executable(), "init", "-q", tmp_path], check=True)
    shutil.copyfile(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    target = tmp_path / "AGENTS.md"
    target.write_text("## 当前章节\n")
    skill = tmp_path / ".agents/skills/example"
    skill.mkdir(parents=True)
    (skill / "reference.md").write_text("[说明](../../../AGENTS.md#当前章节)\n")
    subprocess.run([git_executable(), "-C", tmp_path, "add", "."], check=True)
    subprocess.run(
        [git_executable(), "-C", tmp_path, "-c", "user.name=test", "-c", "user.email=test@example.org",
         "-c", "commit.gpgsign=false", "commit", "-qm", "fixture"], check=True,
    )
    return tmp_path


def notify(project, event, config=None):
    config = config or (".claude/settings.json" if event.get("tool_name") == "Edit" else ".codex/hooks.json")
    hooks = json.loads((project / config).read_text())["hooks"]
    command = hooks[event["hook_event_name"]][0]["hooks"][0]["command"]
    event.update(cwd=str(project), session_id=project.name)
    result = subprocess.run(
        command,
        cwd=project,
        shell=True,
        input=json.dumps(event),
        text=True,
        capture_output=True,
        env={**os.environ, "VIRTUAL_ENV": sys.prefix, "TMPDIR": str(project)},
        check=True,
    )
    return json.loads(result.stdout or "{}")


@pytest.mark.parametrize(
    "tool,args",
    [
        ("apply_patch", {"command": "*** Begin Patch\n*** Update File: AGENTS.md\n*** End Patch"}),
        ("Edit", {"file_path": "AGENTS.md"}),
    ],
)
def test_edit_reports_reverse_link_once_then_recovery(project, tool, args):
    target = project / "AGENTS.md"
    target.write_text("## 新章节\n")
    event = dict(hook_event_name="PostToolUse", tool_name=tool, tool_input=args)
    message = notify(project, event)["hookSpecificOutput"]["additionalContext"]
    assert ".agents/skills/example/reference.md:1 DOC_LINK" in message
    assert notify(project, event) == {}
    target.write_text("## 当前章节\n")
    assert "已修复" in notify(project, event)["hookSpecificOutput"]["additionalContext"]


def test_stop_finds_shell_deletion_and_cannot_loop(project):
    (project / "AGENTS.md").unlink()
    stop = dict(hook_event_name="Stop", stop_hook_active=False)
    assert notify(project, stop)["decision"] == "block"
    assert notify(project, {**stop, "stop_hook_active": True}) == {}


def test_fix_in_referring_document_clears_original_diagnostic(project):
    (project / "AGENTS.md").write_text("## New title\n")
    event = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": "AGENTS.md"}}
    assert "DOC_LINK" in notify(project, event)["hookSpecificOutput"]["additionalContext"]
    doc = project / ".agents/skills/example/reference.md"
    doc.write_text("[说明](../../../AGENTS.md#new-title)\n")
    event["tool_input"]["file_path"] = str(doc)
    assert "已修复" in notify(project, event)["hookSpecificOutput"]["additionalContext"]


def test_html_anchor_and_duplicate_headings(project):
    (project / "AGENTS.md").write_text('<a id="legacy"></a>\n\n## Title\n\n## Title\n')
    doc = project / ".agents/skills/example/reference.md"
    doc.write_text("[old](../../../AGENTS.md#legacy) and [new](../../../AGENTS.md#title-1)\n")
    result = subprocess.run([sys.executable, project / "scripts/agent_lint/check.py"], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


def test_cached_stop_detects_second_edit_and_new_referrer(project):
    stop = {"hook_event_name": "Stop"}
    target = project / "AGENTS.md"
    assert notify(project, stop) == {}
    target.write_text("## 新的章节\n")
    assert "reference.md" in notify(project, stop)["reason"]
    assert notify(project, stop) == {}
    target.write_text("## 当前章节\n")
    assert notify(project, stop) == {}
    new = project / ".agents/skills/example/new.md"
    new.write_text("[new](../../../AGENTS.md#absent)\n")
    assert "new.md" in notify(project, stop)["reason"]


def test_stop_lists_local_st_and_preserves_document_diagnostics(project):
    from shlex import split

    directory = project / "tests/system_tests"
    directory.mkdir(parents=True)
    selected = directory / "test_with space.py"
    selected.touch()
    (directory / "helper.py").touch()
    (project / "AGENTS.md").unlink()
    stop = {"hook_event_name": "Stop"}
    message = notify(project, stop)["reason"]
    assert "DOC_LINK" in message
    assert split(message.splitlines()[-1]) == [
        "uv",
        "run",
        "--all-extras",
        "pytest",
        "--",
        str(selected.relative_to(project)),
    ]
    assert notify(project, {**stop, "stop_hook_active": True}) == {}


@pytest.mark.parametrize("config", [".codex/hooks.json", ".claude/settings.json"])
def test_stop_reports_python_line_length_and_accepts_fix(project, config):
    target = project / "example.py"
    target.write_text("# " + "word " * 25 + "end\n")
    event = {"hook_event_name": "Stop"}
    result = notify(project, event, config)
    assert result["decision"] == "block"
    assert "example.py:1:121" in result["reason"]
    target.write_text("# short comment\n")
    assert notify(project, event, config) == {}
