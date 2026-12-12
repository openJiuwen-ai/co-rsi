"""Exercise Codex, Claude, and Antigravity Stop hook configurations against a real worktree."""

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from tests.support.paths import git_executable

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def project(tmp_path):
    shutil.copytree(
        ROOT / "scripts/agent_lint",
        tmp_path / "scripts/agent_lint",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for config in (".codex/hooks.json", ".claude/settings.json", ".agents/hooks.json"):
        dest = tmp_path / config
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / config, dest)
    subprocess.run([git_executable(), "init", "-q", tmp_path], check=True)
    shutil.copyfile(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    target = tmp_path / "AGENTS.md"
    target.write_text("## 当前章节\n")
    skill = tmp_path / ".agents/skills/example"
    skill.mkdir(parents=True)
    (skill / "reference.md").write_text("[说明](../../../AGENTS.md#当前章节)\n")
    subprocess.run([git_executable(), "-C", tmp_path, "add", "."], check=True)
    subprocess.run(
        [
            git_executable(),
            "-C",
            tmp_path,
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.org",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "fixture",
        ],
        check=True,
    )
    return tmp_path


@dataclass(frozen=True)
class Harness:
    name: str
    config: str
    stop_decision: str
    load_hooks: Callable[[Path, str], dict]
    stop_command: Callable[[dict], str]
    make_stop: Callable[[bool], dict]
    session_key: str = "session_id"
    run_subdir: str = ""

    def notify(self, project: Path, event: dict) -> dict:
        payload = {**event, "cwd": str(project), self.session_key: project.name}
        command = self.stop_command(self.load_hooks(project, self.config))
        result = subprocess.run(
            command,
            cwd=project / self.run_subdir,
            shell=True,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env={**os.environ, "VIRTUAL_ENV": sys.prefix, "TMPDIR": str(project)},
            check=True,
        )
        return json.loads(result.stdout)


CODEX = Harness(
    name="codex",
    config=".codex/hooks.json",
    stop_decision="block",
    load_hooks=lambda project, config: json.loads((project / config).read_text())["hooks"],
    stop_command=lambda hooks: hooks["Stop"][0]["hooks"][0]["command"],
    make_stop=lambda active: {"hook_event_name": "Stop", "stop_hook_active": active},
)

CLAUDE = Harness(
    name="claude",
    config=".claude/settings.json",
    stop_decision="block",
    load_hooks=lambda project, config: json.loads((project / config).read_text())["hooks"],
    stop_command=lambda hooks: hooks["Stop"][0]["hooks"][0]["command"],
    make_stop=lambda active: {"hook_event_name": "Stop", "stop_hook_active": active},
)

ANTIGRAVITY = Harness(
    name="antigravity",
    config=".agents/hooks.json",
    stop_decision="continue",
    load_hooks=lambda project, config: json.loads((project / config).read_text())["agent-lint"],
    stop_command=lambda hooks: hooks["Stop"][0]["command"],
    make_stop=lambda active: {
        "hookEventName": "Stop",
        "terminationReason": "NO_TOOL_CALL",
        "continuationActive": active,
    },
    session_key="conversationId",
    run_subdir=".agents",
)

ALL_HARNESSES = pytest.mark.parametrize("harness", [CODEX, CLAUDE, ANTIGRAVITY], ids=lambda h: h.name)


@ALL_HARNESSES
def test_lint_runs_only_at_stop(project, harness):
    hooks = harness.load_hooks(project, harness.config)
    assert all(
        "agent_lint" not in hook["command"]
        for group in hooks.get("PostToolUse", [])
        for hook in group["hooks"]
    )
    (project / "AGENTS.md").write_text("## 新章节\n")
    stop = harness.make_stop(False)
    reply = harness.notify(project, stop)
    assert reply["decision"] == harness.stop_decision
    assert ".agents/skills/example/reference.md:1 DOC_LINK" in reply["reason"]
    assert harness.notify(project, stop) == {}


@ALL_HARNESSES
def test_stop_finds_shell_deletion_and_cannot_loop(project, harness):
    (project / "AGENTS.md").unlink()
    reply = harness.notify(project, harness.make_stop(False))
    assert reply["decision"] == harness.stop_decision
    assert "DOC_LINK" in reply["reason"]
    assert harness.notify(project, harness.make_stop(True)) == {}


def test_fix_in_referring_document_clears_original_diagnostic(project):
    harness = CODEX
    (project / "AGENTS.md").write_text("## New title\n")
    stop = harness.make_stop(False)
    assert "DOC_LINK" in harness.notify(project, stop)["reason"]
    doc = project / ".agents/skills/example/reference.md"
    doc.write_text("[说明](../../../AGENTS.md#new-title)\n")
    assert harness.notify(project, stop) == {}


def test_html_anchor_and_duplicate_headings(project):
    (project / "AGENTS.md").write_text('<a id="legacy"></a>\n\n## Title\n\n## Title\n')
    doc = project / ".agents/skills/example/reference.md"
    doc.write_text("[old](../../../AGENTS.md#legacy) and [new](../../../AGENTS.md#title-1)\n")
    result = subprocess.run([sys.executable, project / "scripts/agent_lint/check.py"], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


def test_cached_stop_detects_second_edit_and_new_referrer(project):
    harness = CLAUDE
    stop = harness.make_stop(False)
    target = project / "AGENTS.md"
    assert harness.notify(project, stop) == {}
    target.write_text("## 新的章节\n")
    assert "reference.md" in harness.notify(project, stop)["reason"]
    assert harness.notify(project, stop) == {}
    target.write_text("## 当前章节\n")
    assert harness.notify(project, stop) == {}
    new = project / ".agents/skills/example/new.md"
    new.write_text("[new](../../../AGENTS.md#absent)\n")
    assert "new.md" in harness.notify(project, stop)["reason"]


def test_stop_lists_local_st_and_preserves_document_diagnostics(project):
    from shlex import split

    harness = ANTIGRAVITY
    directory = project / "tests/system_tests"
    directory.mkdir(parents=True)
    selected = directory / "test_with space.py"
    selected.touch()
    (directory / "helper.py").touch()
    (project / "AGENTS.md").unlink()
    message = harness.notify(project, harness.make_stop(False))["reason"]
    assert "DOC_LINK" in message
    assert split(message.splitlines()[-1]) == [
        "uv",
        "run",
        "--all-extras",
        "pytest",
        "--",
        str(selected.relative_to(project)),
    ]
    assert harness.notify(project, harness.make_stop(True)) == {}


def test_stop_reports_python_line_length_and_accepts_fix(project):
    harness = CODEX
    target = project / "example.py"
    target.write_text("# " + "word " * 25 + "end\n")
    stop = harness.make_stop(False)
    result = harness.notify(project, stop)
    assert result["decision"] == harness.stop_decision
    assert "example.py:1:121" in result["reason"]
    target.write_text("# short comment\n")
    assert harness.notify(project, stop) == {}


def test_example_lint_reports_broken_entries(project):
    harness = CLAUDE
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
    stop = harness.make_stop(False)
    message = harness.notify(project, stop)["reason"]
    for expected in ("ut_selection.json", "DOC_LINK", "重复的登记名"):
        assert expected in message
    catalog.write_text("{}")
    assert "configurations 需要" in harness.notify(project, stop)["reason"]


def test_stop_rechecks_edited_yaml_and_deleted_recipe(project):
    harness = ANTIGRAVITY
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
    stop = harness.make_stop(False)
    assert harness.notify(project, stop) == {}
    recipe.write_text("name: [")
    assert "configurations.demo" in harness.notify(project, stop)["reason"]
    recipe.write_text("name: demo")
    assert harness.notify(project, stop) == {}
    recipe.unlink()
    assert "artifacts.demo" in harness.notify(project, stop)["reason"]


def test_antigravity_stop_ignores_non_normal_termination_reasons(project):
    (project / "AGENTS.md").unlink()
    base = ANTIGRAVITY.make_stop(False)
    for reason in ("USER_CANCELED", "TERMINAL_STEP_TYPE"):
        assert ANTIGRAVITY.notify(project, {**base, "terminationReason": reason}) == {}


def test_fragmentless_link_doc_ref_claude_import_and_skill_meta(project):
    stop = CLAUDE.make_stop(False)
    (project / "AGENTS.md").write_text(
        "[missing](missing.py)\n\n"
        "`S_12_unified-cli.md` `config/profiles/_base/liteagent.yaml` "
        "`corsi.adapters.targets.agent_target:AgentTarget`\n"
    )
    (project / "CLAUDE.md").write_text("@OTHER.md\n")
    skill = project / ".agents/skills/example/SKILL.md"
    skill.write_text("---\nname: wrong\ndescription: ''\n---\n")
    subprocess.run([git_executable(), "-C", project, "add", ".agents/skills/example/SKILL.md"], check=True)
    reason = CLAUDE.notify(project, stop)["reason"]
    for expected in (
        "DOC_LINK 本地引用不存在：missing.py",
        "DOC_REF 引用路径不存在：S_12_unified-cli.md",
        "DOC_REF 引用路径不存在：config/profiles/_base/liteagent.yaml",
        "DOC_REF 模块引用不存在：corsi.adapters.targets.agent_target:AgentTarget",
        "CLAUDE_IMPORT",
        "SKILL_META",
    ):
        assert expected in reason


def test_layer_diagnostics_blocks_upward_imports(project):
    bad = project / "src/corsi/substrate/bad_upward.py"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text("from corsi.kernel import runtime\n", encoding="utf-8")
    result = subprocess.run([sys.executable, project / "scripts/agent_lint/check.py"], capture_output=True, text=True)
    assert result.returncode == 1
    assert "LAYER_BOUNDARY substrate 层禁止反向引用 corsi.kernel" in result.stdout
    bad.write_text("from corsi.contracts import models\n", encoding="utf-8")
    clean = subprocess.run([sys.executable, project / "scripts/agent_lint/check.py"], capture_output=True, text=True)
    assert clean.returncode == 0
