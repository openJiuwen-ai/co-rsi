import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / ".agents/skills/corsi-contribute/scripts/gitcode.py"


def run_pr(tmp_path, template, command, section, message):
    filenames = {"default": "", "en": ".en", "zh-CN": ".zh-CN"}
    original = ROOT / f".gitcode/PULL_REQUEST_TEMPLATE{filenames[template]}.md"
    body = tmp_path / "body.md"
    body.write_text(original.read_text().replace("\nFixes #\n", f"\n{section}\n"))
    commit = tmp_path / "message"
    commit.write_text(message + "\n\nRefs: #60")
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "pr",
            command,
            "--template",
            template,
            "--repo",
            "example/repo",
            "--source",
            "example/repo",
            "--base",
            "develop",
            "--head",
            "topic",
            "--sha",
            "a" * 40,
            "--title",
            "PR",
            "--issue",
            "60",
            "--body-file",
            str(body),
            "--message-file",
            str(commit),
        ],
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("template", ["default", "en", "zh-CN"])
def test_templates_accept_issue_line(tmp_path, template):
    result = run_pr(tmp_path, template, "preview", "Fixes #60", "fix: prepare local splits")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("section", "message", "error"),
    [
        ("关联 #60。本次修复首次准备失败。", "fix: prepare splits", "Issue 栏"),
        ("Fixes #61", "fix: prepare splits", "--issue"),
        ("Fixes #60", "fix: 修复首次准备", "请使用英文"),
        ("Fixes #60", "fix: prepare splits\n\n修复首次准备。", "请使用英文"),
    ],
)
def test_publish_rejects_invalid_material_before_api(tmp_path, section, message, error):
    result = run_pr(tmp_path, "zh-CN", "publish", section, message)
    assert result.returncode != 0
    assert error in result.stderr
