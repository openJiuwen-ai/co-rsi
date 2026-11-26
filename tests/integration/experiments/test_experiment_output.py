# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public CLI output generation using real Runner/native processes and HTTP stub."""

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
import yaml

from corsi.cli import main
from corsi.run import experiment_run as workflow
from corsi.run.experiment import load_experiment
from tests.support.harness import prepare
from tests.support.miniagent_http import provider


def cli(*args, code=0):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(list(map(str, args)) + ["--format", "json"])
    assert status == code, out.getvalue() + err.getvalue()
    return json.loads(out.getvalue()) if out.getvalue().strip() else None


@pytest.fixture
def synthetic_config(tmp_path, monkeypatch):
    model_env = tmp_path / "model.env"
    model_env.touch()
    monkeypatch.setenv("CORSI_MODEL_ENV_FILE", str(model_env))
    config = tmp_path / "experiment.yaml"
    template = load_experiment("builtin:searchqa/evolution.yaml")["config"]
    template.update(
        name="readable-native-test",
        training=None,
        orchestrator=dict(use="evaluation", config={}, operators={}),
    )
    template["loop"]["max_attempts"] = 0
    template["benchmark"]["counts"] = dict(train=2, val=2, test=1)
    config.write_text(yaml.safe_dump(template))

    # Replace only data preparation with the repository's existing synthetic
    # scene. Parsing, public orchestration, supervision, native HTTP calls,
    # grading, Archive, final audit and recovery remain real.
    def synthetic(plan, destination, **kwargs):
        frozen = plan["resolved"]["config"]
        path = prepare(destination)
        recipe = yaml.safe_load(path.read_text())
        recipe["loop"].update(frozen["loop"])
        test = path.parent / "tasks/test.jsonl"
        test.write_text(
            json.dumps(
                dict(
                    task_id="test-example",
                    group="test-family",
                    prompt="Reply 42.",
                    expected="42",
                    grading="exact",
                )
            )
            + "\n"
        )
        recipe["evaluation"]["benchmark"]["config"]["test"] = "tasks/test.jsonl"
        path.write_text(yaml.safe_dump(recipe))
        return path

    monkeypatch.setattr(workflow, "prepare_validated_experiment", synthetic)
    # The synthetic preparation has no downloaded sources. Keep its resource
    # plan truthful while retaining real configuration/component/environment checks.
    from corsi.run import experiment

    original_plan = experiment.plan_experiment

    def synthetic_plan(*args, **kwargs):
        plan = original_plan(*args, **kwargs)
        fixture_path = synthetic(plan, tmp_path / ("fixture-" + __import__("uuid").uuid4().hex))
        plan["recipe"] = yaml.safe_load(fixture_path.read_text())
        plan["data_plan"] = dict(benchmark="synthetic", cache_key="synthetic", files={})
        plan["generated_resources"] = [plan["generated_resources"][0]] + [
            dict(
                field="evaluation.benchmark.config." + split,
                path=str(Path(plan["base_dir"]) / "tasks" / (split + ".jsonl")),
                kind="file",
            )
            for split in ("train", "val", "test")
        ]
        return plan

    monkeypatch.setattr(experiment, "plan_experiment", synthetic_plan)
    return config


def tree(directory):
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file()
    }


@pytest.mark.parametrize("fail_publish", [False, True])
def test_command_completion_waits_for_final_reports(
    tmp_path, synthetic_config, monkeypatch, fail_publish
):
    root = tmp_path / "publication-order"
    original = workflow.summarize
    observed = []

    def summarize(directory):
        result = original(directory)
        if result["final_complete"]:
            command = json.loads((root / "logs/last-command.json").read_text())
            observed.append(command["outcome"])
            # Consumers may begin pair verification as soon as this changes.
            if command["outcome"] != "failed":
                assert command["outcome"] == "started"
                if fail_publish:
                    raise OSError("simulated final publication failure")
        return result

    monkeypatch.setattr(workflow, "summarize", summarize)
    with provider() as (llm, requests):
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        result = cli(
            "evaluate",
            "--config",
            synthetic_config,
            "--output",
            root,
            "--offline",
            code=1 if fail_publish else 0,
        )
        assert requests and observed
        command = json.loads((root / "logs/last-command.json").read_text())
        assert command["outcome"] == ("failed" if fail_publish else "completed")
        if not fail_publish:
            assert result["final_complete"]
            report = json.loads((root / "reports/report.json").read_text())
            groups = json.loads((root / "reports/evolution.json").read_text())["cost_groups"]
            for key in ("known_tokens", "known_calls"):
                assert sum(g[key] for g in groups.values()) == report["usage"][key]


def test_generated_experiment_public_cli_run_audit_refresh_and_resume(
    tmp_path, synthetic_config, monkeypatch
):
    from corsi.kernel.execution import preflight

    original_check = preflight.scope_self_check
    checks = []

    def counted_check(**kwargs):
        checks.append(True)
        return original_check(**kwargs)

    monkeypatch.setattr(preflight, "scope_self_check", counted_check)
    root = tmp_path / "new-experiment"

    def visible_before_request(response):
        assert (root / "README.md").is_file()
        assert "运行中" in (root / "README.md").read_text()
        assert json.loads((root / "logs/last-command.json").read_text())["outcome"] == "started"

    with provider(transform=visible_before_request) as (llm, requests):
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        prepared = cli("prepare", "--config", synthetic_config, "--output", root, "--offline")
        assert len(checks) == 1
        assert prepared["model_calls"] == 0 and not requests
        assert (root / "README.md").is_file() and (root / "input/recipe.yaml").is_file()
        assert not (root / "run").exists() and not (root / "_debug").exists()
        result = cli("run", "--output", root, "--resume", "--audit-final")
        assert len(checks) == 2
        assert result["final_complete"] and result["metrics"]["correct"] == 1
        assert len(requests) == 3
        # Deterministic graders declare none; only their three boundaries are
        # unmetered. Native model requests still provide complete token usage.
        assert result["usage"]["incomplete_usage"] == result["usage"]["unmetered"] == 3
        assert result["usage"]["known_calls"] == 3 and result["usage"]["known_tokens"] > 0
        assert set(p.name for p in root.iterdir() if not p.name.startswith(".")) == {
            "README.md",
            "input",
            "run",
            "reports",
            "logs",
        }
        for key in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "MODEL_NAME"):
            monkeypatch.delenv(key)
        before = tree(root / "run")
        refreshed = cli("report", "--refresh", "--output", root)
        assert refreshed["model_calls"] == 0 and refreshed["metrics"] == result["metrics"]
        assert tree(root / "run") == before and len(requests) == 3
        # Startup now requires fresh environment checks; report-only use above
        # remains possible without credentials and does not optimize run facts.
        cli("run", "--output", root, "--resume", "--audit-final", code=1)
        assert tree(root / "run") == before and len(requests) == 3
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        restored = cli("run", "--output", root, "--resume", "--audit-final")
        assert restored["metrics"] == result["metrics"] and len(requests) == 3
        cli("run", "--output", root, "--resume", "--config", synthetic_config, code=2)
        assert len(requests) == 3
        assert all(
            "local-test-key" not in p.read_text()
            for folder in (root / "reports", root / "logs")
            for p in folder.iterdir()
            if p.is_file()
        )


def test_run_without_explicit_audit_does_not_open_test(tmp_path, synthetic_config, monkeypatch):
    root = tmp_path / "no-audit"
    with provider() as (llm, requests):
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        result = cli("run", "--config", synthetic_config, "--output", root, "--offline")
        assert result["reason"] == "attempt_limit" and not result["final_complete"]
        assert result["metrics"] is None and len(requests) == 2
        assert "暂无完整最终成绩" in (root / "README.md").read_text()


def test_managed_resume_rejects_frozen_identity_before_preparing_broker(
    tmp_path, synthetic_config, monkeypatch,
):
    from corsi.kernel import recipe
    from corsi.run import broker_environment

    root = tmp_path / "managed-resume"
    with provider() as (llm, requests):
        monkeypatch.setenv("OPENAI_API_KEY", llm["api_key"])
        monkeypatch.setenv("OPENAI_BASE_URL", llm["base_url"])
        monkeypatch.setenv("MODEL_NAME", llm["model_name"])
        cli("run", "--config", synthetic_config, "--output", root, "--offline")
        load_recipe = recipe.load_recipe

        def load_changed_implementation(path, **kwargs):
            resolved = load_recipe(path, **kwargs)
            implementations = resolved.implementations
            target = implementations["target.adapter"]
            target["retry_safe"] = not target["retry_safe"]
            return recipe.ResolvedRecipe(
                resolved.config, implementations, base_dir=resolved.base_dir,
                input_resources=resolved.input_resources,
            )

        monkeypatch.setattr(recipe, "load_recipe", load_changed_implementation)

        def unexpected_connection(*args, **kwargs):
            pytest.fail("Broker preparation must follow frozen identity validation")

        monkeypatch.setattr(broker_environment, "connection", unexpected_connection)
        before = len(requests)
        result = cli("run", "--resume", "--output", root, "--offline", code=2)
        assert len(requests) == before
        assert any("Run identity changed" in check["reason"] for check in result["checks"])


@pytest.mark.parametrize("prepared_first", (False, True))
def test_independent_evaluate_only_calls_test(
    tmp_path, synthetic_config, monkeypatch, prepared_first
):
    root = tmp_path / "evaluate-only"
    with provider() as (llm, requests):
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        if prepared_first:
            cli("prepare", "--config", synthetic_config, "--output", root, "--offline")
            assert not requests
        inputs = ("--resume",) if prepared_first else ("--config", synthetic_config)
        result = cli("evaluate", *inputs, "--output", root, "--offline")
        assert result["final_complete"] and result["reason"] == "evaluation_only"
        assert len(requests) == 1
        report = json.loads((root / "reports/report.json").read_text())
        assert report["attempts"] == [] and [e["split"] for e in report["evaluations"]] == ["test"]
        for key in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "MODEL_NAME"):
            monkeypatch.delenv(key)
        before = tree(root)
        cli("evaluate", "--output", root, "--resume", code=1)
        assert tree(root) == before and len(requests) == 1
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        restored = cli("run", "--output", root, "--resume")
        assert restored["metrics"] == result["metrics"] and len(requests) == 1


def test_runtime_failure_still_generates_readable_entry_and_logs(
    tmp_path, synthetic_config, monkeypatch
):
    root = tmp_path / "failed"
    with provider(failures=100) as (llm, requests):
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        cli(
            "run",
            "--config",
            synthetic_config,
            "--output",
            root,
            "--offline",
            "--audit-final",
            code=1,
        )
        assert (
            requests and (root / "README.md").is_file() and (root / "run/archive.jsonl").is_file()
        )
        summary = (root / "README.md").read_text()
        assert "暂无完整最终成绩" in summary and "本次执行失败" in summary
        assert json.loads((root / "logs/last-command.json").read_text())["outcome"] == "failed"


def test_text_cli_shows_final_card_and_progress_without_json_noise(
    tmp_path, synthetic_config, monkeypatch
):
    root = tmp_path / "text-cli"
    with provider() as (llm, requests):
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(
                ["evaluate", "--config", str(synthetic_config), "--output", str(root), "--offline"]
            )
        assert code == 0 and len(requests) == 1
        assert "最终成绩：Hard=100.00%" in out.getvalue()
        assert "正常完成 1/1" in out.getvalue() and "报告：" in out.getvalue()
        assert "directory:" not in out.getvalue() and "summary:" not in out.getvalue()
        assert "[运行] 开始" in err.getvalue() and "[运行] 结束" in err.getvalue()
        assert all(
            "local-test-key" not in p.read_text()
            for folder in (root / "reports", root / "logs")
            for p in folder.iterdir()
            if p.is_file()
        )


def test_resume_after_prepare_checks_inputs_before_initializing_run(
    tmp_path, synthetic_config, monkeypatch
):
    root = tmp_path / "prepared-missing-input"
    for key, value in [
        ("OPENAI_API_KEY", "offline-fixture"),
        ("OPENAI_BASE_URL", "https://example.invalid/v1"),
        ("MODEL_NAME", "offline"),
    ]:
        monkeypatch.setenv(key, value)
    cli("prepare", "--config", synthetic_config, "--output", root, "--offline")
    (root / "input/tasks/val.jsonl").unlink()
    before = tree(root)
    result = cli("run", "--output", root, "--resume", code=1)
    assert any(
        c["id"] == "input.resources"
        and c["status"] == "fail"
        and c["evidence"]["failures"][0]["field"] == "evaluation.benchmark.config.val"
        for c in result["checks"]
    )
    assert tree(root) == before
    assert not (root / "run").exists()
