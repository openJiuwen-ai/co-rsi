# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public Experiment CLI over user-owned QA records and a local model substitute."""

import json

import pytest
import yaml

from tests.support.experiment_fixture_builder import portable_experiment
from corsi.run.experiment import load_legacy_experiment
from tests.integration.experiments.test_experiment_output import cli
from tests.support.miniagent_http import provider
from tests.support.paths import PROJECT


def _config(tmp_path, name, scoring, splits, *, ensure_ascii=True):
    base = PROJECT / "tests/fixtures/legacy-config/searchqa-smoke.yaml"
    path = tmp_path / "experiment.yaml"
    config = portable_experiment(load_legacy_experiment(base), path)
    config.update(
        orchestrator=dict(use="evaluation", config={}, operators={}),
        training=None,
    )
    config["loop"]["max_attempts"] = 0
    config["loop"]["concurrency"] = dict(max_operator_calls=1, max_active_workers=1)
    config["benchmark"] = dict(
        name=name, source="local", scoring=scoring,
        options=dict(splits={split: f"{split}.jsonl" for split in splits}),
    )
    for split, rows in splits.items():
        (tmp_path / f"{split}.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=ensure_ascii) + "\n" for row in rows),
            encoding="utf-8",
        )
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def _configure_provider(monkeypatch, model, tmp_path):
    env = tmp_path / "model.env"
    env.touch()
    monkeypatch.setenv("CORSI_MODEL_ENV_FILE", str(env))
    for key, value in (
        ("OPENAI_API_KEY", model["api_key"]),
        ("OPENAI_BASE_URL", model["base_url"]),
        ("MODEL_NAME", model["model_name"]),
        ("WORKER_MODEL_NAME", model["model_name"]),
    ):
        monkeypatch.setenv(key, value)


@pytest.mark.parametrize("ensure_ascii", (False, True), ids=("literal", "escaped"))
def test_musique_test_uses_user_order_and_private_aliases(tmp_path, monkeypatch, ensure_ascii):
    contexts = {
        "z-last": "Context for z-last. A\u2028B",
        "a-first": "Context for a-first.",
    }
    rows = [
        dict(
            id=task_id, question=f"Which number is requested by {task_id}?",
            answer="PRIVATE_ANSWER", answer_aliases=["42"], answerable=True,
            paragraphs=[dict(title="Places", paragraph_text=contexts[task_id])],
            question_decomposition=[dict(question="PRIVATE_DECOMPOSITION")],
        )
        for task_id in ("z-last", "a-first")
    ]
    config = _config(
        tmp_path, "musique", "musique_answer_em_f1", dict(test=rows), ensure_ascii=ensure_ascii,
    )
    output = tmp_path / "output"
    # The HTTP fixture always answers 42. The first alias is deliberately different.
    with provider() as (model, calls):
        _configure_provider(monkeypatch, model, tmp_path)
        cli("prepare", "--config", config, "--output", output, "--offline")
        assert not calls
        (tmp_path / "test.jsonl").unlink()
        result = cli("evaluate", "--resume", "--output", output, "--offline")
        assert result["final_complete"]
        prompts = [
            "\n".join(message["content"] for message in call["messages"] if message["role"] == "user")
            for call in calls
        ]
        assert len(prompts) == 2
        assert contexts["z-last"] in prompts[0]
        assert contexts["a-first"] in prompts[1]
        assert all("PRIVATE_" not in prompt for prompt in prompts)
        cli("evaluate", "--resume", "--output", output, "--offline")
        assert len(calls) == 2

    dataset = output / "input/dataset"
    assert "A\u2028B".encode("utf-8") in (dataset / "test.jsonl").read_bytes()
    manifest = json.loads((dataset / "manifest.json").read_text())
    assert manifest["members"] == {"test": ["z-last", "a-first"]}
    assert manifest["scoring"] == "musique_answer_em_f1"
    assert not (dataset / "train.jsonl").exists()
    report = json.loads((output / "reports/report.json").read_text())
    [evaluation] = report["evaluations"]
    assert evaluation["metrics"]["exact_match"] == 1
    assert evaluation["metrics"]["f1"] == 1
    assert "PRIVATE_ANSWER" not in (output / "README.md").read_text()
    [private] = list((output / "run").rglob("harness-answers.json"))
    assert "PRIVATE_ANSWER" in private.read_text()


def test_searchqa_train_executes_with_skillopt_scoring(tmp_path, monkeypatch):
    prompt_prefix = (
        "Answer the question using the supplied context. Return only the short answer.\n"
        "\nContext:\n"
    )
    rows = {
        split: [dict(
            id=f"{split}-id", input=prompt_prefix + f"{split} context.\n\nQuestion:\nWhat is {split}?",
            answers=["PRIVATE_" + split, "42"],
        )]
        for split in ("train", "val", "test")
    }
    config = _config(tmp_path, "searchqa", "skillopt_hard_f1", rows)
    output = tmp_path / "output"
    with provider() as (model, calls):
        _configure_provider(monkeypatch, model, tmp_path)
        cli("prepare", "--config", config, "--output", output, "--offline")
        result = cli("evaluate", "--resume", "--output", output, "--offline")
        assert result["final_complete"]
        report = json.loads((output / "reports/report.json").read_text())
        cli(
            "evaluate", "--output", output / "run", "--snapshot", report["selected_version"],
            "--split", "train", "--evaluation-id", "train-check",
        )
    assert len(calls) == 2
    assert "test context." in str(calls[0]["messages"])
    assert "train context." in str(calls[1]["messages"])
    assert all("PRIVATE_" not in str(call["messages"]) for call in calls)
    report = cli("report", "--output", output / "run")
    train = next(item for item in report["evaluations"] if item["split"] == "train")
    assert train["metrics"]["hard"] == 1
    assert train["metrics"]["f1"] == 1
    assert "PRIVATE_" not in json.dumps(train)


@pytest.mark.parametrize("source", ("flashrsi_fixed_v1", "flashrsi_prepared_v1"))
def test_retired_experiment_reports_migration_before_creating_output(tmp_path, source):
    config = _config(tmp_path, "musique", "musique_answer_em_f1", {})
    value = yaml.safe_load(config.read_text())
    value["benchmark"].update(source=source, overlapping_families="exclude")
    config.write_text(yaml.safe_dump(value))
    output = tmp_path / "output"
    result = cli("prepare", "--config", config, "--output", output, "--offline", code=2)
    assert any("Historical QA data source retired" in check["reason"] for check in result["checks"])
    assert not output.exists()


def test_duplicate_members_and_replaced_inputs_are_rejected(tmp_path, monkeypatch):
    from hashlib import sha256

    from corsi.run import experiment
    from corsi.run import experiment_run

    row = dict(qid="first", question="An MRQA question?", context="Some context", answers=["42"])
    config = _config(tmp_path, "nq", "text_em_f1", dict(test=[row, row]))
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="Duplicate QA"):
        experiment.plan_experiment(config, output / "input")

    source = tmp_path / "test.jsonl"
    source.write_text(json.dumps(row) + "\n")
    _configure_provider(monkeypatch, dict(api_key="fixture", base_url="https://example.invalid/v1",
                                         model_name="offline"), tmp_path)
    plan = experiment.validate_experiment(config, output / "input", offline=True)
    assert plan["data_plan"]["inputs"]["test"]["sha256"] == sha256(source.read_bytes()).hexdigest()
    experiment_run._initialize(output, config, plan=plan, evaluate_only=True)
    source.write_text(json.dumps(dict(row, answers=["changed"])) + "\n")
    with pytest.raises(ValueError, match="changed since the experiment was initialized"):
        experiment_run.execute(output, resume=True, prepare_only=True, offline=True)
    assert not (output / "input").exists()


@pytest.mark.parametrize("module", (
    "corsi.adapters.benchmarks.context_qa.nq",
    "corsi.adapters.benchmarks.nq",
))
def test_retired_grader_reports_restoration_version_when_wrapped(tmp_path, module):
    from corsi.kernel.recipe import ComponentCheck

    binding = dict(
        module="corsi.adapters.benchmarks.ace_reflection", name="ACEReflectionBenchmark",
        config=dict(benchmark=dict(
            module=module, name="NaturalQuestions",
            config={"manifest": "dataset/manifest.json"},
        )),
    )
    result = ComponentCheck().check(binding, "benchmark", tmp_path)
    assert "Resume with the CO-RSI version that created the run" in result["error"]["reason"]
