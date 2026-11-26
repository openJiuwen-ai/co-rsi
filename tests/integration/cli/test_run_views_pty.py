# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resume eight real evaluation items through the CLI and RSI Lab router."""

import errno
import json
import os
import pty
import select
import subprocess
import sys
import time

import pytest
import yaml

from tests.plugins.rsi_lab.test_rsi_lab import PLUGIN, load
from tests.support.paths import PROJECT
from tests.support.recipe import make_config


def _run_in_terminal(command, *, interrupt_at=None):
    master, slave = pty.openpty()
    try:
        process = subprocess.Popen(command, cwd=PROJECT, stdout=subprocess.PIPE, stderr=slave)
    finally:
        os.close(slave)
    terminal = bytearray()
    until = time.monotonic() + 90
    try:
        while time.monotonic() < until:
            readable, _, _ = select.select([master], [], [], 0.1)
            if not readable:
                continue
            try:
                block = os.read(master, 65536)
            except OSError as exc:
                if exc.errno != errno.EIO:
                    raise
                break
            if not block:
                break
            terminal.extend(block)
            if interrupt_at is not None and interrupt_at in terminal:
                process.kill()
                break
        else:
            raise AssertionError(bytes(terminal).decode(errors="replace"))
        out, _ = process.communicate(timeout=5)
        return process.returncode, out, bytes(terminal)
    finally:
        os.close(master)
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=5)


@pytest.mark.parametrize("repetitions", [1, 3])
def test_live_run_views_resume_counts(tmp_path, monkeypatch, repetitions):
    root = tmp_path / "platform"
    for part in ("src/corsi", "examples", "library"):
        (root / part).mkdir(parents=True)
    run = root / "local_runs/slow/run"
    config = make_config(root)
    config["loop"]["max_attempts"] = 0
    config["evaluation"]["benchmark"]["name"] = "MixedSlowGrader" if repetitions == 3 else "SlowGrader"
    config["evaluation"]["repetitions"] = repetitions
    recipe = root / "recipe.yaml"
    recipe.write_text(yaml.safe_dump(config))
    args = [sys.executable, "-m", "corsi", "run", "--output", str(run), "--format", "json"]
    api = load("lab_api_slow", PLUGIN / "tools/rsi_lab_api.py")
    core = api.load_core()
    monkeypatch.setattr(core, "_container_index", lambda _: {})
    monkeypatch.setattr(core, "_docker_bin", lambda: None)

    def archive():
        return {path.relative_to(run): path.read_bytes() for path in run.rglob("*") if path.is_file()}

    def detail(*, evidence=None):
        result = api.dispatch("GET", "/api/run", dict(root=str(root), name="slow"))
        assert result["success"], result
        if evidence:
            (tmp_path / evidence).write_text(json.dumps(result, ensure_ascii=False))
        return result["evaluation_progress"][0]

    expected = (2, 9, 1) if repetitions == 3 else (3, 3, 0)
    interrupted_at = b"9/24" if repetitions == 3 else b"3/8"
    code, out, terminal = _run_in_terminal(args + ["--recipe", str(recipe)], interrupt_at=interrupted_at)
    (tmp_path / "interrupted.stderr").write_bytes(terminal)
    assert code == -9 and not out, terminal
    assert b"\r\x1b[2K" in terminal and b"0/8" in terminal
    for segment in (run / "observability").glob("events-*.jsonl"):
        segment.unlink()
    fields = ("evaluated_questions", "valid_samples", "failed_samples")
    partial = detail(evidence="partial-detail.json")
    assert tuple(partial[key] for key in fields) == expected

    code, out, terminal = _run_in_terminal(args + ["--resume"])
    (tmp_path / "resumed.stderr").write_bytes(terminal)
    assert code == 0, terminal
    assert json.loads(out)["reason"] == "attempt_limit"
    end = b"7/8" if repetitions == 3 else b"8/8"
    assert terminal.index(interrupted_at) < terminal.index(end) < terminal.index("编排结束".encode())
    assert b"0/8" not in terminal and b"unmetered" not in terminal
    final = (7, 23, 1) if repetitions == 3 else (8, 8, 0)
    if repetitions == 3:
        assert terminal.count("已评 7/8 题 · 有效采样 23/24 · 失败 1".encode()) == 2
        items = [json.loads(path.read_bytes()) for path in (run / "evaluations").glob("*/*.json")]
        assert any(fact["kind"] == "item" and fact["item"]["status"] == "graded"
                   and fact["item"]["scores"]["score"] == 0 for fact in items)
    before = archive()
    stored = detail(evidence="final-detail.json")
    assert stored["question_count"] == 8 and stored["reported"]
    assert tuple(stored[key] for key in fields) == final
    report = subprocess.run(
        [sys.executable, "-m", "corsi", "report", "--output", str(run), "--format", "json"],
        cwd=PROJECT,
        capture_output=True,
        check=True,
        timeout=10,
    )
    assert json.loads(report.stdout)["evaluations"][0]["valid"] == final[1]
    assert archive() == before



def test_cli_links_parent_and_candidate_evaluations_to_gate(tmp_path):
    recipe = tmp_path / "recipe.yaml"
    recipe.write_text(yaml.safe_dump(make_config(tmp_path)))
    run = tmp_path / "run"
    result = subprocess.run(
        [sys.executable, "-m", "corsi", "run", "--recipe", str(recipe), "--output", str(run),
         "--audit-final", "--format", "json"],
        cwd=PROJECT, capture_output=True, text=True, check=True, timeout=60,
    )
    (tmp_path / "pipeline.stderr").write_text(result.stderr)
    assert "\x1b" not in result.stderr
    report = json.loads(result.stdout)
    terminal = report["attempts"][0]["terminal"]["event"]
    parent = terminal["parent"]["snapshot_id"][:12]
    candidate = terminal["candidate"]["snapshot_id"][:12]
    lines = result.stderr.splitlines()
    assert any("[版本选择] 完成" in line and f"父本 {parent}" in line for line in lines)
    for title, version in (("父本验证", parent), ("候选验证", candidate)):
        assert any(f"[{title}]" in line and f"轮次 attempt-0 · 版本 {version} · 划分 val"
                   in line and "成绩 score=1" in line for line in lines)
    gate = next(line for line in lines if "[准入] 通过" in line)
    assert f"父本 {parent} · 候选 {candidate}" in gate
    assert "父本成绩 score=1 · 候选成绩 score=1" in gate
    assert terminal["reason"] in gate
    assert report["final_audit"]["complete"]
