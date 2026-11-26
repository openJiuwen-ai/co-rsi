# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real CLI entry points, persistent operations and read-only reports."""

import io
import json
import os
import re
import signal
import subprocess
import sys
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.reporting import read_report
from corsi.substrate.storage.archive import ArchiveError
from tests.support.paths import PROJECT

pytestmark = pytest.mark.usefixtures("local_component_checks")


def command(*args, entry="inprocess"):
    argv = list(map(str, args))
    if entry == "inprocess":
        from corsi.cli import main

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return subprocess.CompletedProcess(argv, code, out.getvalue(), err.getvalue())
    prefix = (
        [sys.executable, "-m", "corsi"]
        if entry == "module"
        else [str(Path(sys.executable).parent / "corsi")]
    )
    return subprocess.run(prefix + argv, cwd=PROJECT, capture_output=True, text=True, timeout=30)


def checked(*args, code=0, **kwargs):
    result = command(*args, **kwargs)
    assert result.returncode == code, result.stdout + result.stderr
    return json.loads(result.stdout) if result.stdout.strip() else None


@pytest.fixture
def recipe_file(recipe_config, tmp_path):
    recipe_config["loop"]["max_attempts"] = 0
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(recipe_config))
    return path


def contents(directory):
    return {
        str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob("*") if p.is_file()
    }


def test_cli_prepare_run_evaluate_report_and_entrypoint_parity(recipe_file, tmp_path):
    directory = tmp_path / "run"
    initial = checked(
        "prepare",
        "--recipe",
        recipe_file,
        "--output",
        directory,
        "--format",
        "json",
        entry="console",
    )
    assert initial["status"] == "prepared"
    assert read_report(directory)["evaluations"] == []
    checked(
        "evaluate",
        "--output",
        directory,
        "--snapshot",
        initial["root_id"],
        "--split",
        "test",
        "--evaluation-id",
        "early",
        code=1,
    )
    first = checked("run", "--resume", "--output", directory, "--format", "json", entry="module")
    assert first["reason"] == "attempt_limit"
    assert checked("run", "--resume", "--output", directory, "--format", "json") == first
    for split in ("train", "val", "test"):
        args = (
            "evaluate",
            "--output",
            directory,
            "--snapshot",
            initial["root_id"],
            "--split",
            split,
            "--evaluation-id",
            "check-" + split,
            "--format",
            "json",
        )
        report = checked(*args, entry="module" if split == "train" else "inprocess")
        assert report["complete"] and report["metrics"]["score"] == 1
        before = contents(directory)
        assert checked(*args) == report
        after = contents(directory)
        previous_log = before.pop("logs/runtime.log")
        current_log = after.pop("logs/runtime.log")
        for path in list(after):
            relative = Path(path)
            if relative.parent == Path("observability") and relative.name.startswith("events-"):
                previous = before.pop(path, b"")
                current = after.pop(path)
                assert current.startswith(previous)
                assert all(json.loads(line)["record_id"] for line in current.splitlines())
        assert after == before
        assert current_log.startswith(previous_log) and len(current_log) > len(previous_log)
        assert b'"event": "evaluation_reused"' in current_log[len(previous_log) :]
    checked(
        "evaluate",
        "--output",
        directory,
        "--snapshot",
        initial["root_id"],
        "--split",
        "train",
        "--evaluation-id",
        "check-val",
        code=1,
    )
    before = contents(directory)
    result = checked("report", "--output", directory, "--format", "json", entry="module")
    assert checked("report", "--output", directory, "--format", "json", entry="console") == result
    assert result["complete_read"] and len(result["evaluations"]) == 4
    assert len([e for e in result["evaluations"] if e["invocation"] == "manual"]) == 3
    assert contents(directory) == before
    assert not (tmp_path / "model.jsonl").exists()


def test_manual_evaluation_is_separate_from_optimizer_history(recipe_config, tmp_path):
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        history = run._kernel.archive.operator_history()
        manual = run.evaluate(run.root_id, "val", evaluation_id="before-run")
        assert manual["complete"]
        run._kernel.events.flush()
        calls = [
            event
            for event in run._kernel.events.query_events()
            if event["kind"] == "evaluation_call_completed"
            and event["evaluation_id"] == "before-run"
        ]
        assert {event["stage"] for event in calls} == {"execute", "grade"}
        assert all("attempt_id" not in event for event in calls)
        assert run._kernel.archive.operator_history() == history
        with pytest.raises(ValueError, match="formal primary metric"):
            run._kernel._versions([run.root_id])
        with pytest.raises(ValueError, match="reserved"):
            run.evaluate(run.root_id, "val", evaluation_id="baseline")
        result = run.run()
        assert len(result["versions"]) == 2
        before = run._kernel._versions(result["versions"])
        run.evaluate(run.root_id, "val", evaluation_id="after-run")
        assert run._kernel._versions(result["versions"]) == before
        assert all(
            r["event"].get("evaluation_id") not in ("before-run", "after-run")
            for r in run._kernel.archive.operator_history()
        )
    assert read_report(tmp_path / "run")["usage"]["known_tokens"] == 30


def test_report_prefix_and_no_component_loading(recipe_file, tmp_path, monkeypatch):
    directory = tmp_path / "run"
    checked("prepare", "--recipe", recipe_file, "--output", directory, "--format", "json")
    import importlib

    monkeypatch.setattr(
        importlib, "import_module", lambda *a, **kw: pytest.fail("Report imported a component")
    )
    path = directory / "archive.jsonl"
    with path.open("ab") as stream:
        stream.write(b'{"sequence":')
    before = contents(directory)
    result = read_report(directory)
    assert not result["complete_read"] and "tail" in result["warning"]
    assert contents(directory) == before
    with path.open("ab") as stream:
        stream.write(b"\n{}\n")
    with pytest.raises(ArchiveError):
        read_report(directory)


def test_cli_input_errors_conflicts_and_missing_directory(recipe_file, tmp_path):
    assert command("prepare", "--output", tmp_path / "empty").returncode == 2
    assert command("run", "--resume", "--output", tmp_path / "missing").returncode == 1
    assert command("report", "--output", tmp_path / "missing").returncode == 1
    assert not (tmp_path / "missing").exists()
    directory = tmp_path / "run"
    checked("prepare", "--recipe", recipe_file, "--output", directory, "--format", "json")
    before = contents(directory)
    assert command("prepare", "--recipe", recipe_file, "--output", directory).returncode == 1
    assert contents(directory) == before
    with resume_run(directory):
        assert command("run", "--resume", "--output", directory).returncode == 1
    recipe_file.write_text("bad: [")
    assert command("prepare", "--recipe", recipe_file, "--output", tmp_path / "bad").returncode == 2
    assert not (tmp_path / "bad").exists()


def test_prepare_resumes_before_recipe_identity_is_published(recipe_file, tmp_path, monkeypatch):
    from corsi.kernel import assembly

    directory = tmp_path / "run"
    identity = directory / assembly._identity_path()
    publish = assembly.durable_publish

    def interrupt_before_identity(path, *args, **kwargs):
        if path == identity:
            os.kill(os.getpid(), signal.SIGINT)
            raise InterruptedError("Interrupted before Recipe identity publication")
        return publish(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(assembly, "durable_publish", interrupt_before_identity)
        assert command("prepare", "--recipe", recipe_file, "--output", directory).returncode == 130
    assert directory.is_dir()
    assert not identity.exists()
    assert command("prepare", "--resume", "--output", directory).returncode == 1
    result = checked(
        "prepare", "--recipe", recipe_file, "--resume", "--output", directory, "--format", "json"
    )
    assert result["status"] == "prepared"
    assert identity.is_file()
    assert not read_report(directory)["evaluations"]

    different = tmp_path / "different.yaml"
    config = yaml.safe_load(recipe_file.read_text())
    config["loop"]["run_seed"] = config["loop"].get("run_seed", 0) + 1
    different.write_text(yaml.safe_dump(config))
    before = identity.read_bytes()
    mismatch = command("prepare", "--recipe", different, "--resume", "--output", directory)
    assert mismatch.returncode == 1
    assert "Run identity changed" in mismatch.stderr
    assert identity.read_bytes() == before


def test_resume_rejects_frozen_identity_before_preparing_broker(recipe_file, tmp_path, monkeypatch):
    from corsi.kernel import assembly
    from corsi.run import broker_environment

    directory = tmp_path / "run"
    checked("prepare", "--recipe", recipe_file, "--output", directory, "--format", "json")
    identity_path = directory / assembly._identity_path()
    identity = json.loads(identity_path.read_text())
    target = identity["implementations"]["target.adapter"]
    target["retry_safe"] = not target["retry_safe"]
    identity_path.write_text(json.dumps(identity))

    def unexpected_connection(*args, **kwargs):
        pytest.fail("Broker preparation must follow frozen identity validation")

    monkeypatch.setattr(broker_environment, "connection", unexpected_connection)
    result = command("run", "--resume", "--output", directory)
    assert result.returncode == 1
    assert "Run identity changed" in result.stderr


@pytest.mark.parametrize(
    ("path", "phrases"),
    [
        (
            (),
            (
                "corsi COMMAND --help",
                "Prepare inputs",
                "Start or resume",
                "Evaluate a baseline",
                "Read, compare",
                "selected diagnostics",
                "inspect an experiment plan",
            ),
        ),
        (
            ("agent",),
            (
                "corsi agent ACTION --help",
                "Check local backend",
                "Expand an Experiment",
                "Prepare a managed environment",
            ),
        ),
        (("agent", "check"), ("ready: true means local checks passed", "No model is called")),
        (("agent", "plan"), ("resolved Experiment configuration", "builtin:<case>/<config>.yaml")),
        (
            ("agent", "setup"),
            ("Destination for the backend environment", "cached sources and dependencies"),
        ),
        (("prepare",), ("prepare --resume --recipe recipe.yaml", "before saving the run identity")),
        (
            ("run",),
            ("exact original --output path", "reuse a complete Test audit", "final_audit.complete"),
        ),
        (
            ("evaluate",),
            (
                "--snapshot SNAPSHOT_ID --split val --evaluation-id check-1",
                "new ID for an independent repeat",
                "final eligible snapshot",
            ),
        ),
        (
            ("report",),
            (
                "report --output run-dir --format json",
                "parent directory",
                "committed results",
                "Exit 0 means the requested report operation succeeded",
            ),
        ),
        (
            ("doctor",),
            ("local image required by --deep", "Requires --probe-model", "May incur charges"),
        ),
    ],
)
def test_cli_help_describes_available_operations(path, phrases):
    result = command(*path, "--help", entry="console")
    assert result.returncode == 0
    assert result.stderr == ""
    help_text = " ".join(result.stdout.split())
    for phrase in phrases:
        assert phrase in help_text


def test_retired_cli_entries_are_absent_from_help_and_rejected(tmp_path):
    help_text = command("--help").stdout
    choices = re.search(r"\{([^}]+)\}", help_text)
    assert choices is not None
    assert set(choices[1].split(",")) == {
        "prepare",
        "run",
        "evaluate",
        "report",
        "doctor",
        "agent",
        "checkpoint",
    }
    for name in ("init", "eval", "experiment", "migrate-experiment"):
        assert command(name, "--help").returncode == 2
    for name in ("run", "report"):
        assert command(name, "--run-dir", tmp_path).returncode == 2
    assert (
        command("prepare", "--config", "demo.yaml", "--resume", "--output", tmp_path).returncode
        == 2
    )


def test_sigint_stops_preparation_and_can_resume(recipe_config, tmp_path):
    recipe_config["evaluation"]["benchmark"]["config"]["delay"] = 60
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(recipe_config))
    directory = tmp_path / "run"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "corsi",
            "prepare",
            "--recipe",
            str(path),
            "--output",
            str(directory),
        ],
        cwd=PROJECT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        until = time.monotonic() + 15
        while not (tmp_path / "prepare.log").exists():
            assert process.poll() is None
            assert time.monotonic() < until
            time.sleep(0.02)
        process.send_signal(signal.SIGINT)
        out, err = process.communicate(timeout=15)
        assert process.returncode == 130, out + err
        from corsi.kernel.execution.supervisor import ProcessExecutor

        ProcessExecutor(directory / "executions").reconcile()
        result = checked("prepare", "--resume", "--output", directory, "--format", "json")
        assert result["status"] == "prepared"
        assert len((tmp_path / "prepare.log").read_text().splitlines()) == 2
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=10)


def test_completed_evaluation_survives_exhausted_deadline(recipe_file, tmp_path, monkeypatch):
    from corsi.kernel.recipe import load_recipe

    with create_run(load_recipe(recipe_file), run_dir=tmp_path / "run") as run:
        report = run.evaluate(run.root_id, "val", evaluation_id="once")
        monkeypatch.setattr("corsi.kernel.runtime.time.time", lambda: run._identity["deadline"] + 1)
        assert run.evaluate(run.root_id, "val", evaluation_id="once") == report
        assert run.evaluate(run.root_id, "val", evaluation_id="twice")["reason"] == "deadline"


def test_failed_scoring_is_successful_command_with_warning(recipe_config, tmp_path):
    recipe_config["loop"]["max_attempts"] = 0
    recipe_config["evaluation"]["benchmark"] = dict(
        module="tests.support.cli", name="FailingBenchmark", config=dict(log="prepare.log")
    )
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(recipe_config))
    directory = tmp_path / "run"
    initial = checked("prepare", "--recipe", path, "--output", directory, "--format", "json")
    report = checked(
        "evaluate",
        "--output",
        directory,
        "--snapshot",
        initial["root_id"],
        "--split",
        "gate",
        "--evaluation-id",
        "failure",
        "--format",
        "json",
    )
    assert report["metrics"]["score"] == 0 and report["failure_scored"] == 1
    assert report["warning"] and report["complete"]
    summary = checked("report", "--output", directory, "--format", "json")
    assert summary["evaluations"][0]["failure_scored"] == 1


def test_manual_evaluation_after_run_updates_cumulative_usage(recipe_config, tmp_path):
    recipe_config["loop"]["max_attempts"] = 0
    recipe_config["target"]["adapter"] = dict(module="tests.support.cli", name="MeteredTarget")
    directory = tmp_path / "run"
    with create_run(normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=directory) as run:
        final = run.run()
        before = read_report(directory)["usage"]["known_tokens"]
        assert before == 6
        run.evaluate(run.root_id, "val", evaluation_id="new-cost")
        assert run.run() == final
        assert read_report(directory)["usage"]["known_tokens"] == 12
        run.evaluate(run.root_id, "val", evaluation_id="new-cost")
        assert read_report(directory)["usage"]["known_tokens"] == 12


def test_manual_evaluation_restores_output_after_index_interruption(
    recipe_config, tmp_path, monkeypatch
):
    from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

    recipe_config["loop"]["max_attempts"] = 0
    directory = tmp_path / "run"
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    with create_run(recipe, run_dir=directory) as run:
        root = run.root_id
        original = EvaluationRecorder.__call__

        def interrupt(self, fact):
            original(self, fact)
            if fact["kind"] == "call" and fact["call"]["stage"] == "execute":
                raise SystemExit(79)

        with monkeypatch.context() as patch:
            patch.setattr(EvaluationRecorder, "__call__", interrupt)
            with pytest.raises(SystemExit):
                run.evaluate(root, "val", evaluation_id="resume-eval")
    with resume_run(directory) as run:
        result = run.evaluate(root, "val", evaluation_id="resume-eval")
        assert result["complete"]
        recorder = EvaluationRecorder(run._kernel.archive, invocation="manual")
        facts = recorder.load("resume-eval")
        assert sum(f["kind"] == "call" and f["call"]["stage"] == "execute" for f in facts) == 1
        assert (
            run._kernel.archive.evaluation("resume-eval")["event"]["metadata"]["invocation"]
            == "manual"
        )


def test_readonly_archive_rejects_mutations(recipe_file, tmp_path):
    from corsi.substrate.storage.archive import Archive

    directory = tmp_path / "run"
    initial = checked("prepare", "--recipe", recipe_file, "--output", directory, "--format", "json")
    archive = Archive(directory, initial["run_id"], read_only=True)
    before = contents(directory)
    for action in (
        lambda: archive.write_artifact("new.txt", b"x"),
        lambda: archive.append({}),
        archive.repair_tail,
    ):
        with pytest.raises(ArchiveError, match="read-only"):
            action()
    assert contents(directory) == before


def test_budget_stop_and_redacted_argument_errors(recipe_config, tmp_path, monkeypatch):
    recipe_config["loop"]["budget"]["token_limit"] = 0
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(recipe_config))
    directory = tmp_path / "run"
    initial = checked("prepare", "--recipe", path, "--output", directory, "--format", "json")
    result = checked(
        "evaluate",
        "--output",
        directory,
        "--snapshot",
        initial["root_id"],
        "--split",
        "gate",
        "--evaluation-id",
        "budget",
        "--format",
        "json",
        code=1,
    )
    assert result["status"] == "not_started" and result["reason"] == "budget_exhausted"
    pending = read_report(directory)["evaluations"]
    assert pending[0]["evaluation_id"] == "budget" and pending[0]["status"] == "pending"
    monkeypatch.setenv("CORSI_MODEL_API_KEY", "private-cli-test-key")
    error = command("run", "--resume", "--output", directory, "--unknown", "private-cli-test-key")
    assert error.returncode == 2 and "private-cli-test-key" not in error.stderr
    assert "[redacted]" in error.stderr
    assert (
        command(
            "prepare", "--recipe", tmp_path / "missing.yaml", "--output", tmp_path / "missing-run"
        ).returncode
        == 2
    )
    assert not (tmp_path / "missing-run").exists()
