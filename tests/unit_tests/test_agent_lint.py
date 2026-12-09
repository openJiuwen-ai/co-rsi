"""Exercise both Stop hook configurations against a real worktree."""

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


def notify(project, event, config=".codex/hooks.json"):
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


@pytest.mark.parametrize("config", [".codex/hooks.json", ".claude/settings.json"])
def test_lint_runs_only_at_stop(project, config):
    hooks = json.loads((project / config).read_text())["hooks"]
    assert all(
        "agent_lint" not in hook["command"]
        for group in hooks.get("PostToolUse", [])
        for hook in group["hooks"]
    )
    (project / "AGENTS.md").write_text("## 新章节\n")
    stop = {"hook_event_name": "Stop"}
    assert ".agents/skills/example/reference.md:1 DOC_LINK" in notify(project, stop, config)["reason"]
    assert notify(project, stop, config) == {}


def test_stop_finds_shell_deletion_and_cannot_loop(project):
    (project / "AGENTS.md").unlink()
    stop = dict(hook_event_name="Stop", stop_hook_active=False)
    assert notify(project, stop)["decision"] == "block"
    assert notify(project, {**stop, "stop_hook_active": True}) == {}


def test_fix_in_referring_document_clears_original_diagnostic(project):
    (project / "AGENTS.md").write_text("## New title\n")
    event = {"hook_event_name": "Stop"}
    assert "DOC_LINK" in notify(project, event)["reason"]
    doc = project / ".agents/skills/example/reference.md"
    doc.write_text("[说明](../../../AGENTS.md#new-title)\n")
    assert notify(project, event) == {}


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


def test_example_lint_reports_broken_entries(project):
    case = project / "examples/demo"
    case.mkdir(parents=True)
    (case / "recipe.yaml").write_text("runner: unknown\n")
    (case.parent / "README.md").write_text("[demo](demo/README.md)\n")
    catalog = project / "config/official_cases.json"
    catalog.parent.mkdir()
    catalog.write_text(json.dumps({
        "configurations": {"demo": "examples/demo/missing.yaml"},
        "artifacts": {"demo": "examples/demo/recipe.yaml"},
    }))
    runner = Path("apps/rsi_lab/tools/rsi_lab_cannbench.py")
    (project / runner.parent).mkdir(parents=True)
    shutil.copyfile(ROOT / runner, project / runner)
    subprocess.run([git_executable(), "-C", project, "add", "examples"], check=True)
    command = [sys.executable, project / "scripts/agent_lint/check.py"]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 1
    for diagnostic in ("EXAMPLE_README", "EXAMPLE_INDEX", "configurations.demo", "未知 runner"):
        assert diagnostic in result.stdout
    catalog.write_text('{"configurations":{"demo":"a.yaml","demo":"b.yaml"},"artifacts":{}}')
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 1 and "重复的登记名：demo" in result.stdout
    shutil.copyfile(ROOT / "scripts/select_ut.py", project / "scripts/select_ut.py")
    (project / "scripts/ut_selection.json").write_text("invalid")
    (project / "AGENTS.md").unlink()
    message = notify(project, {"hook_event_name": "Stop"})["reason"]
    for expected in ("ut_selection.json", "DOC_LINK", "重复的登记名"):
        assert expected in message
    catalog.write_text("{}")
    assert "configurations 需要" in notify(project, {"hook_event_name": "Stop"})["reason"]


def test_stop_rechecks_edited_yaml_and_deleted_recipe(project):
    case = project / "examples/demo"
    case.mkdir(parents=True)
    (case / "README.md").write_text("# Demo")
    (case.parent / "README.md").write_text("[demo](demo/README.md#demo)")
    (case / "manifest.yaml").write_text("recipe: run.yaml")
    recipe = case / "run.yaml"
    recipe.write_text("name: demo")
    catalog = project / "config/official_cases.json"
    catalog.parent.mkdir()
    catalog.write_text(json.dumps({
        "configurations": {"demo": "examples/demo/run.yaml"},
        "artifacts": {"demo": "examples/demo/manifest.yaml"},
    }))
    subprocess.run([git_executable(), "-C", project, "add", "examples"], check=True)
    stop = {"hook_event_name": "Stop"}
    assert notify(project, stop) == {}
    recipe.write_text("name: [")
    assert "configurations.demo" in notify(project, stop)["reason"]
    recipe.write_text("name: demo")
    assert notify(project, stop) == {}
    recipe.unlink()
    assert "artifacts.demo" in notify(project, stop)["reason"]
