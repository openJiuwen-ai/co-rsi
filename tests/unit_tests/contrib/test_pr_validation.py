import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / ".agents/skills/corsi-contribute/scripts/gitcode.py"


def _load_gitcode_module():
    spec = importlib.util.spec_from_file_location("corsi_contribute_gitcode", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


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


@pytest.mark.parametrize("use_relative_gitdir", [False, True])
def test_load_token_precedence_and_worktree_fallback(tmp_path, monkeypatch, use_relative_gitdir):
    mod = _load_gitcode_module()
    monkeypatch.delenv("GITCODE_TOKEN", raising=False)

    main_repo = tmp_path / "main-repo"
    wt_gitdir = main_repo / ".git/worktrees/wt1"
    wt_gitdir.mkdir(parents=True)
    (wt_gitdir / "commondir").write_text("../..\n", encoding="utf-8")

    main_skill = main_repo / ".agents/skills/corsi-contribute"
    main_skill.mkdir(parents=True)
    (main_skill / ".env").write_text("GITCODE_TOKEN=main-token\n", encoding="utf-8")

    worktree = tmp_path / "elsewhere-wt"
    wt_skill = worktree / ".agents/skills/corsi-contribute"
    wt_skill.mkdir(parents=True)
    gitdir_target = (
        os.path.relpath(wt_gitdir, worktree) if use_relative_gitdir else str(wt_gitdir)
    )
    (worktree / ".git").write_text(f"gitdir: {gitdir_target}\n", encoding="utf-8")

    monkeypatch.setattr(mod, "SKILL_DIR", wt_skill)
    assert mod.load_token() == "main-token"

    (wt_skill / ".env").write_text("GITCODE_TOKEN=wt-token\n", encoding="utf-8")
    assert mod.load_token() == "wt-token"

    monkeypatch.setenv("GITCODE_TOKEN", "env-token")
    assert mod.load_token() == "env-token"

    monkeypatch.delenv("GITCODE_TOKEN", raising=False)
    (wt_skill / ".env").unlink()
    (main_skill / ".env").unlink()
    with pytest.raises(ValueError, match="缺少 GITCODE_TOKEN"):
        mod.load_token()


def test_load_token_skips_submodule_and_bare_commondir(tmp_path, monkeypatch):
    mod = _load_gitcode_module()
    monkeypatch.delenv("GITCODE_TOKEN", raising=False)

    repo = tmp_path / "repo"
    skill = repo / ".agents/skills/corsi-contribute"
    skill.mkdir(parents=True)
    sub_gitdir = tmp_path / "parent/.git/modules/sub"
    sub_gitdir.mkdir(parents=True)
    (repo / ".git").write_text(f"gitdir: {sub_gitdir}\n", encoding="utf-8")

    monkeypatch.setattr(mod, "SKILL_DIR", skill)
    with pytest.raises(ValueError, match="缺少 GITCODE_TOKEN"):
        mod.load_token()

    bare_repo = tmp_path / "bare.git"
    wt_gitdir = bare_repo / "worktrees/wt1"
    wt_gitdir.mkdir(parents=True)
    (wt_gitdir / "commondir").write_text("../..\n", encoding="utf-8")
    (bare_repo / ".agents/skills/corsi-contribute").mkdir(parents=True)
    (bare_repo / ".agents/skills/corsi-contribute/.env").write_text("GITCODE_TOKEN=bare-token\n", encoding="utf-8")
    (repo / ".git").write_text(f"gitdir: {wt_gitdir}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="缺少 GITCODE_TOKEN"):
        mod.load_token()


def _publish_args(sha):
    return SimpleNamespace(
        repo="upstream/repo",
        source="fork/repo",
        base="develop",
        head="feat-branch",
        sha=sha,
        title="fix: test",
        issue=["75"],
        close=False,
    )


def _publish_payload():
    return {
        "title": "fix: test",
        "body": "body",
        "base": "develop",
        "head": "fork:feat-branch",
        "squash": True,
        "squash_commit_message": "fix: test\n\nRefs: #75",
        "inner_issue_nums": "75",
        "close_related_issue": False,
    }


def test_publish_accepts_commit_id_without_sha(monkeypatch):
    mod = _load_gitcode_module()
    sha = "a" * 40
    payload = _publish_payload()

    def fake_api(method, path, data=None):
        if method == "GET" and path == "repos/upstream/repo/issues/75":
            return {"number": 75}
        if method == "GET" and path == "repos/fork/repo/branches/feat-branch":
            return {"commit": {"id": sha}}
        if method == "GET" and path.startswith("repos/upstream/repo/pulls?state=open"):
            return []
        if method == "POST" and path == "repos/upstream/repo/pulls":
            return {"number": 44}
        if method == "GET" and path.startswith("repos/upstream/repo/pulls/44/issues"):
            return [{"number": 75}]
        if method == "GET" and path == "repos/upstream/repo/pulls/44":
            return {
                "title": payload["title"],
                "body": payload["body"],
                "close_related_issue": False,
                "squash_commit_message": payload["squash_commit_message"],
                "squash_merge": True,
                "head": {"id": sha},
                "base": {"ref": "develop"},
            }
        raise AssertionError(f"Unexpected API call: {method} {path}")

    monkeypatch.setattr(mod, "api", fake_api)
    mod.publish(_publish_args(sha), payload)


def test_publish_rejects_mismatched_commit_id(monkeypatch):
    mod = _load_gitcode_module()

    def fake_api(method, path, data=None):
        if method == "GET" and path == "repos/upstream/repo/issues/75":
            return {"number": 75}
        if method == "GET" and path == "repos/fork/repo/branches/feat-branch":
            return {"commit": {"id": "b" * 40}}
        raise AssertionError(f"Unexpected API call: {method} {path}")

    monkeypatch.setattr(mod, "api", fake_api)
    with pytest.raises(ValueError, match="源分支已变化"):
        mod.publish(_publish_args("a" * 40), _publish_payload())
