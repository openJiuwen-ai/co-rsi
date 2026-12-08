# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Human diagnostics remain optional and cannot become execution decisions."""

import io
import json
import os
import sys

from corsi.reports.progress import Progress, failure_reason
from corsi.run.experiment_run import _Log, stage


def plan(root, repetitions=1):
    import hashlib
    from datetime import UTC, datetime

    run = root / "run"
    identity = ("run-id", "final")
    token = hashlib.sha256(repr(identity).encode()).hexdigest()
    folder = run / "evaluations" / token
    folder.mkdir(parents=True)
    event = dict(run_id=identity[0], record_id="first", kind="attempt_started")
    (run / "archive.jsonl").write_text(json.dumps(dict(sequence=1, event=event)) + "\n")
    (folder / "0.json").write_text(
        json.dumps(
            dict(
                kind="plan",
                run_id=identity[0],
                evaluation_id=identity[1],
                split="test",
                started_at=datetime.now(UTC).timestamp(),
                conditions=dict(tasks=[["PRIVATE_TASK_1"], ["PRIVATE_TASK_2"]], repetitions=repetitions),
            )
        )
    )
    return folder


def item(folder, sequence, task, repetition=0, status="graded"):
    (folder / f"{sequence}.json").write_text(
        json.dumps(
            dict(
                kind="item",
                run_id="run-id",
                evaluation_id="final",
                item=dict(task_id=task, repetition=repetition, status=status, output="PRIVATE_ANSWER"),
            )
        )
    )


def test_progress_uses_durable_counts_without_exposing_tasks(tmp_path):
    console, log = io.StringIO(), io.StringIO()
    progress = Progress(tmp_path, "run", console, log)
    folder = plan(tmp_path)
    progress.poll()
    item(folder, 1, "PRIVATE_TASK_1")
    progress.poll()
    stamp = folder.stat()
    item(folder, 2, "PRIVATE_TASK_2", status="error")
    # Consecutive appends can share a directory timestamp on CI filesystems.
    os.utime(folder, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    progress.poll()
    progress.poll()
    text = console.getvalue()
    assert "已评 0/2 题" in text and "已评 1/2 题" in text
    assert "已评 1/2 题 · 失败 1" in text
    assert "PRIVATE" not in text and text == log.getvalue()


def test_tty_and_resume_count_independent_repetitions(tmp_path):
    class Terminal(io.StringIO):
        def isatty(self):
            return True

    folder = plan(tmp_path, repetitions=2)
    item(folder, 1, "PRIVATE_TASK_1")
    output = Terminal()
    progress = Progress(tmp_path, "run", output)
    progress.poll()
    item(folder, 2, "PRIVATE_TASK_1", repetition=1)
    progress.poll()
    assert output.getvalue() == (
        "\r\x1b[2K[最终评测] · 划分 test · 已评 0/2 题 · 有效采样 1/4"
        "\r\x1b[2K[最终评测] · 划分 test · 已评 1/2 题 · 有效采样 2/4"
    )


def test_grade_logs_cannot_advance_progress(tmp_path):
    console = io.StringIO()
    progress = Progress(tmp_path, "run", console)
    plan(tmp_path)
    path = tmp_path / "run/logs/runtime.log"
    path.parent.mkdir()
    path.write_text(
        json.dumps(
            dict(
                source="corsi",
                event="evaluation_call_completed",
                evaluation_id="final",
                stage="grade",
                task_id="PRIVATE_TASK_1",
                error=None,
            )
        )
        + "\n"
    )
    progress.poll()
    assert console.getvalue() == "[最终评测] · 划分 test · 已评 0/2 题\n"


def test_only_allowlisted_failure_reason_is_disclosed(tmp_path):
    path = tmp_path / "run/logs/runtime.log"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            dict(
                source="corsi",
                event="evaluation_call_completed",
                error="AdapterError: TrustedModelGateway: Model HTTP 403 PRIVATE_PROVIDER_BODY sk-secret",
            )
        )
        + "\n"
    )
    reason = failure_reason(tmp_path)
    assert "HTTP 403" in reason and "调用权限" in reason
    assert "PRIVATE" not in reason and "sk-secret" not in reason
    path.write_text("untrusted Model HTTP 401\n")
    assert failure_reason(tmp_path) is None


def test_progress_sink_failure_never_stops_work(tmp_path, monkeypatch):
    class Broken:
        @staticmethod
        def write(_):
            raise OSError("broken diagnostic sink")

        @staticmethod
        def flush():
            raise OSError("broken diagnostic sink")

    def unavailable(_):
        raise RuntimeError("cannot create diagnostic thread")

    monkeypatch.setattr("threading.Thread.start", unavailable)
    done = []
    with Progress(tmp_path, "run", Broken(), Broken()):
        done.append(True)
    assert done == [True]


def test_progress_does_not_split_streaming_secret_redaction(monkeypatch):
    monkeypatch.setenv("DIAGNOSTIC_API_KEY", "abcdef-test-secret")
    stream = io.StringIO()
    log = _Log(stream)
    log.write("abc")
    log.progress("[运行] 评分进度 1/2\n")
    log.write("def-test-secret")
    log.finish()
    assert "abcdef-test-secret" not in stream.getvalue()
    assert "abc" not in stream.getvalue()


def test_stage_progress_reaches_stderr_and_existing_log(tmp_path, capsys):
    with stage(tmp_path, "prepare"):
        sys.stdout.write("private SDK output stays in log\n")  # noqa: TID251 -- exercise stdout capture
    err = capsys.readouterr().err
    assert "[数据准备] 开始" in err and "[数据准备] 结束" in err
    assert "private SDK" not in err
    logged = (tmp_path / "logs/prepare.log").read_text()
    # Progress may appear between redactor-buffered SDK chunks.
    for line in err.splitlines(keepends=True):
        logged = logged.replace(line, "")
    assert "private SDK output stays in log" in logged


def test_failure_diagnostics_ignore_previous_commands_and_unrelated_tasks(tmp_path):
    path = tmp_path / "run/logs/runtime.log"
    path.parent.mkdir(parents=True)
    command = tmp_path / "logs/last-command.json"
    command.parent.mkdir()
    command.write_text(json.dumps(dict(at="2026-11-12T10:00:00+00:00")))
    old = dict(
        source="corsi",
        event="evaluation_call_completed",
        evaluation_id="final",
        task_id="task",
        error="Model HTTP 403 PRIVATE",
        time="2026-11-12T09:00:00+00:00",
    )
    unrelated = dict(old, task_id="other", time="2026-11-12T11:00:00+00:00")
    path.write_text("\n".join(map(json.dumps, [old, unrelated])) + "\n")
    assert failure_reason(tmp_path, evaluation_ids={"final"}, task_ids={"task"}) is None
    current = dict(old, time="2026-11-12T11:00:00+00:00")
    with path.open("a") as stream:
        stream.write(json.dumps(current) + "\n")
    assert "HTTP 403" in failure_reason(tmp_path, evaluation_ids={"final"}, task_ids={"task"})
    with path.open("a") as stream:
        stream.write(json.dumps(dict(current, error="Different execution failure")) + "\n")
    assert failure_reason(tmp_path, evaluation_ids={"final"}, task_ids={"task"}) is None


def test_candidate_reason_labels_keep_details_in_machine_exports():
    from corsi.reports.reading import decision_reason

    assert decision_reason("No actual diff") == "没有产生实际文件修改"
    assert decision_reason("quality_ok=False; retention=0.6; token_ratio_ok=True") == "未满足候选验收条件"
    assert (
        decision_reason("quality_ok=True; retention=1.0; token_ratio_ok=True; mode=m_to_h_pareto_tie")
        == "满足候选验收条件"
    )
    assert "&lt;private&gt;" == decision_reason("<private>")


def test_committed_report_recovers_counts_when_a_mirrored_item_is_missing(tmp_path):
    import hashlib

    from corsi.views.records import evaluation_progress

    folder = plan(tmp_path)
    item(folder, 1, "PRIVATE_TASK_1")
    report = json.loads((folder / "0.json").read_bytes())
    report.update(planned=2, valid=2, errors=0, cancelled=0, not_started=0)
    final = folder / "3.json"
    data = json.dumps(dict(kind="report", report=report)).encode()
    final.write_bytes(data)
    run = tmp_path / "run"
    reference = dict(path=str(final.relative_to(run)), sha256=hashlib.sha256(data).hexdigest())
    active = evaluation_progress(run)
    finished = evaluation_progress(run, references={"final": [reference]})
    assert (active[0]["completed"], active[0]["reported"]) == (1, False)
    assert (finished[0]["completed"], finished[0]["reported"]) == (2, True)
    final.write_bytes(data + b" ")
    unverifiable = evaluation_progress(run, references={"final": [reference]})
    assert (unverifiable[0]["completed"], unverifiable[0]["reported"]) == (1, False)


def test_evaluation_role_uses_reserved_kernel_identity():
    from corsi.views.records import evaluation_role

    assert evaluation_role("val", "baseline", None) == "initial_validation"
    assert evaluation_role("val", "attempt-2-group:baseline", None) == "parent_validation"
    assert evaluation_role("val", "attempt-2:candidate-val", "attempt-2") == "candidate_validation"
    assert evaluation_role("val", "user:candidate-val", None) == "val"
    assert evaluation_role("val", "user:baseline", None) == "val"


def test_stage_view_preserves_formal_verdict_over_artifact(tmp_path):
    import hashlib

    from corsi.views.records import RunContext

    data = json.dumps(dict(value=dict(accepted=False, reason="old artifact"))).encode()
    (tmp_path / "gate.json").write_bytes(data)
    reference = dict(path="gate.json", sha256=hashlib.sha256(data).hexdigest())
    view = RunContext(tmp_path)
    event = dict(
        kind="stage_result",
        stage="gate",
        attempt_id="attempt-0",
        status="accepted",
        reason="committed verdict",
        artifacts=[reference],
    )
    assert view.project(event)["status"] == "accepted"
    assert view.project(event)["reason"] == "committed verdict"
    legacy = view.project(dict(event, status="completed", reason=None))
    assert (legacy["status"], legacy["reason"]) == ("rejected", "old artifact")


def test_failed_stage_and_attempt_keep_raw_diagnostics_off_terminal(tmp_path):
    output = io.StringIO()
    progress = Progress(tmp_path, "run", output)
    fields = dict(attempt_id="attempt-1", status="failed", failure_kind="operator", reason="private provider output")
    progress._formal(dict(kind="stage_result", stage="gate", **fields))
    progress._formal(dict(kind="attempt_finished", **fields))
    assert "private provider output" not in output.getvalue()
    assert "[准入] 失败" in output.getvalue() and "[演进] 尝试结束" in output.getvalue()
