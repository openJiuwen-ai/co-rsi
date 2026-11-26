# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Three frozen Jiuwen routes: synthetic source search, real release target graders.

This proves orchestration/resource transfer with deterministic local HTTP, not
algorithm benefit. Source search helpers run real Jiuwen Task/Worker processes;
NQ/TriviaQA/MuSiQue retain their registered release preparation and scoring.
"""

import hashlib
import json
import os
from pathlib import Path

import pytest
import yaml

from corsi.adapters.benchmarks.registry import BENCHMARKS
from corsi.run.experiment_run import execute
from corsi.run.resource_transfer import selected_resources
from corsi.substrate.reporting import read_report
from tests.support.experiment_configs import configuration, write_single_config
from tests.support.jiuwenswarm_broker import assert_removed, jiuwenswarm_broker
from tests.support.jiuwenswarm_methods import run_method_source
from tests.support.miniagent_http import provider
from tools.verify_experiment_pair import verify

pytestmark = pytest.mark.skipif(
    not os.environ.get("CORSI_JIUWEN_TASK_IMAGE"),
    reason="Select an existing Jiuwen Task image and mount Docker socket",
)
TARGET_MODEL, WORKER_MODEL = "jiuwen-method-target", "jiuwen-method-worker"


@pytest.fixture
def release_cache():
    selected = os.environ.get("CORSI_DATASET_CACHE")
    if not selected:
        pytest.skip("Select the verified six-benchmark release-cache root")
    root = Path(selected)
    assert root.is_dir(), "The explicitly selected release cache must exist"
    return root


def rows(root, split):
    return [
        json.loads(line)
        for line in (root / "input/dataset" / f"{split}.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line
    ]


def assert_frozen_report(root):
    report = read_report(root / "run")
    assert report["complete_read"] and report["reason"] == "evaluation_only"
    assert report["attempts"] == [] and report["selected_version"] == report["root_id"]
    assert [item["split"] for item in report["evaluations"]] == ["test"]
    (evaluation,) = report["evaluations"]
    assert evaluation["complete"] and evaluation["planned"] == evaluation["valid"] == 1
    assert evaluation["denominator"] == 1 and evaluation["failure_scored"] == 0
    assert not evaluation["failures"]
    assert (root / "README.md").is_file()
    assert "jiuwenswarm" in (root / "README.md").read_text(encoding="utf-8")
    return report


@pytest.mark.parametrize(
    "source_name,method,target_name",
    [
        ("searchqa", "opro", "nq"),
        ("searchqa", "opro", "triviaqa"),
        ("hotpotqa", "component_rca", "musique"),
    ],
)
def test_frozen_route_uses_selected_prompt_real_target_sealed_and_idempotent_resume(
    source_name, method, target_name, release_cache, tmp_path, monkeypatch
):
    image = os.environ["CORSI_JIUWEN_TASK_IMAGE"]
    environment = os.environ.get("CORSI_JIUWEN_ENVIRONMENT", "/opt/corsi-backends/jiuwenswarm")
    cache = release_cache / target_name
    assert cache.is_dir(), "The selected target release cache must exist"
    source = run_method_source(
        tmp_path / "source", source_name, method, image=image, environment=environment
    )
    source_run = source.root / "run"
    source_report = read_report(source_run)
    assert source_report["selected_version"] != source_report["root_id"]
    provenance, resources, initial = selected_resources(source_run, ["prompt"])
    assert set(resources) == {"prompts/system.md"}
    prompt = resources["prompts/system.md"].content
    assert source.marker.encode() in prompt and prompt != initial["prompts/system.md"].content
    assert provenance["selected_version"] == source_report["selected_version"]

    options = dict(
        benchmark=dict(counts=dict(train=1, gate=1, sealed=1)),
        agent=dict(environment=environment, target=source.task_options),
        evaluation=dict(execution_timeout=150, recovery=dict(max_retries=0)),
    )
    baseline_config = tmp_path / "target-baseline.yaml"
    baseline_config.write_text(
        yaml.safe_dump(
            configuration(
                benchmark=target_name,
                method="component" if method == "component_rca" else method,
                mode="baseline",
                harness="jiuwenswarm",
                dataset="sampled",
                overrides=dict(**options),
            )
        ),
        encoding="utf-8",
    )
    write_single_config(baseline_config, yaml.safe_load(baseline_config.read_text()))
    transfer_config = tmp_path / "frozen-target.yaml"
    transfer_config.write_text(
        yaml.safe_dump(
            configuration(
                benchmark=target_name,
                method="component" if method == "component_rca" else method,
                mode="baseline",
                harness="jiuwenswarm",
                dataset="sampled",
                overrides=dict(
                    transfer_from=str(source_run), transfer_resources=["prompt"], **options
                ),
            )
        ),
        encoding="utf-8",
    )
    write_single_config(transfer_config, yaml.safe_load(transfer_config.read_text()))
    baseline, frozen = tmp_path / "target-baseline", tmp_path / "frozen-target"

    calls, workers = [], []

    def reply(response):
        request = calls[-1]
        if request["model"] == WORKER_MODEL:
            workers.append(request)
            raise AssertionError("A frozen target must not call the resource Worker")
        assert request["model"] == TARGET_MODEL
        response["choices"][0]["message"]["content"] = (
            "42" if source.marker in json.dumps(request["messages"]) else "wrong"
        )

    with (
        provider(host="0.0.0.0", transform=reply) as (llm, recorded),
        jiuwenswarm_broker(
            tmp_path, monkeypatch, llm, image=image, model_name=TARGET_MODEL, timeout=120
        ) as scene,
    ):
        calls = recorded
        for key, value in dict(
            OPENAI_API_KEY=scene.llm["api_key"],
            OPENAI_BASE_URL=scene.llm["base_url"],
            MODEL_NAME=TARGET_MODEL,
            WORKER_MODEL_NAME=WORKER_MODEL,
        ).items():
            monkeypatch.setenv(key, value)
        base_result, code = execute(
            baseline, config=baseline_config, offline=True, dataset_cache=cache, evaluate_only=True
        )
        assert code == 0 and base_result["final_complete"]
        assert_frozen_report(baseline)
        assert not (baseline / "changes.md").exists()
        before_calls = len(calls)
        prepared, code = execute(
            frozen,
            config=transfer_config,
            offline=True,
            dataset_cache=cache,
            prepare_only=True,
            evaluate_only=True,
        )
        assert code == 0 and prepared["model_calls"] == 0 and len(calls) == before_calls
        assert (frozen / "input/source/prompts/system.md").read_bytes() == prompt
        for name, state in initial.items():
            if name != "prompts/system.md":
                fixed = frozen / "input/source" / name
                assert fixed.read_bytes() == state.content
                assert bool(fixed.stat().st_mode & 0o111) == state.executable
        recorded_provenance = json.loads((frozen / "input/transfer-provenance.json").read_bytes())
        for key in (
            "source_run_id",
            "root_id",
            "selected_version",
            "resources",
            "files",
            "removed",
        ):
            assert recorded_provenance[key] == provenance[key]
        assert recorded_provenance["resources"] == ["prompt"]
        assert (
            hashlib.sha256(prompt).hexdigest()
            == recorded_provenance["files"]["prompts/system.md"]["sha256"]
        )

        recipe = yaml.safe_load((frozen / "input/recipe.yaml").read_text(encoding="utf-8"))
        target_definition = BENCHMARKS[target_name]
        assert recipe["evaluation"]["benchmark"]["module"] == target_definition.module
        (test,) = rows(frozen, "test")
        assert (
            recipe["evaluation"]["benchmark"]["name"] == target_definition.graders[test["grading"]]
        )
        assert all(
            rows(frozen, split) == rows(baseline, split) for split in ("train", "val", "test")
        )

        result, code = execute(frozen, resume=True, offline=True, evaluate_only=True)
        assert code == 0 and result["final_complete"] and result["report_error"] is None
        report = assert_frozen_report(frozen)
        target_calls = calls[before_calls:]
        assert len(target_calls) == 1 and not workers
        assert source.marker in json.dumps(target_calls[0]["messages"])
        assert result["usage"]["known_calls"] == len(target_calls)
        assert (
            result["usage_context"]["incomplete_usage"]
            == result["usage_context"]["unknown_call_counts"]
            == 0
        )
        assert result["usage_context"]["deterministic_grading_records"] == 1
        assert (frozen / "changes.md").is_file()
        assert not list((frozen / "run").rglob("artifacts/resource-call-*.json"))
        proof = verify(baseline, frozen, source_run=source_run, require_complete=True)
        assert proof["passed"] and proof["model_calls"] == 0 and proof["mode"] == "frozen_transfer"
        assert proof["source_selected_version"] == source_report["selected_version"]
        assert proof["source_selected_initial"] is False
        assert proof["changed_input_files"] == ["prompts/system.md"]

        before_calls = len(calls)
        usage_files = {
            path.name: path.read_bytes() for path in (frozen / "run/usage").glob("*.json")
        }
        executions = sorted(path.name for path in scene.state.glob("*.json"))
        restored, code = execute(frozen, resume=True, offline=True, evaluate_only=True)
        assert (
            code == 0
            and restored["metrics"] == result["metrics"]
            and restored["usage"] == report["usage"]
        )
        assert len(calls) == before_calls and not workers
        assert {
            path.name: path.read_bytes() for path in (frozen / "run/usage").glob("*.json")
        } == usage_files
        assert sorted(path.name for path in scene.state.glob("*.json")) == executions
        for path in scene.state.glob("*.json"):
            state = json.loads(path.read_bytes())
            assert state["cleanup_confirmed"]
            assert_removed(state["resources"])
