# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline mixed recipes preserve RRSI evidence, feedback and round decisions."""

import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.execution.supervisor import decode
from corsi.kernel.recipe import normalize_recipe
from corsi.orchestration.runtime import OrchestrationRuntime
from corsi.substrate.metering.llm_meter import UsageRecorder
from tests.support.rrsi import recipe


def mixed_recipe(tmp_path, **worker_options):
    value = recipe(tmp_path, require_findings=True, **worker_options)
    value["orchestrator"]["operators"].update(
        select=dict(use="pareto_selector", config=dict(cost_metric="tokens")),
        rollout=dict(
            use="cached_failure_sampler",
            config=dict(sample_size=1, exploration_fraction=0.25, success_threshold=0.9),
        ),
        diagnose=dict(
            use="structured_rca_diagnoser",
            config=dict(components={"prompt": ["prompts/system.md"]}),
        ),
    )
    return value


def payloads(tmp_path):
    return [
        json.loads(json.loads(line)[1]["content"])
        for line in (tmp_path / "worker.jsonl").read_text().splitlines()
    ]


@pytest.mark.parametrize("interrupt", [False, True])
def test_mixed_rrsi_uses_findings_and_resumes_without_repeating_calls(tmp_path, interrupt):
    resolved = normalize_recipe(mixed_recipe(tmp_path), base_dir=tmp_path)
    directory = tmp_path / "run"

    class Interrupted(BaseException):
        pass

    def stop(point):
        if point == "diagnose:saved":
            raise Interrupted()

    with create_run(resolved, run_dir=directory) as run:
        if interrupt:
            run._kernel.checkpoint = stop
            with pytest.raises(Interrupted):
                run.run()
            assert len(payloads(tmp_path)) == 1
        else:
            result = run.run()
    with resume_run(directory) as run:
        result = run.run()
        assert result["search"]["trajectory"] == [0.5, 0.8, 0.795]
        assert result["search"]["incumbent_measurement"]["cost"] == 70
        assert len(run._kernel.archive.query(kind="attempt_finished", status="promoted")) == 2
        assert not run._kernel.archive.query(kind="attempt_finished", status="failed")
        for t in range(2):
            decision = run._kernel.journal.get(f"rrsi:round-{t}:decision")
            assert {e["result"]["parent"] for e in decision["outcomes"]} == {decision["parent_id"]}
        for index in range(4):
            response = OrchestrationRuntime(run._kernel).artifact(
                f"attempt-{index}:diagnose", "diagnosis-response"
            )
            assert response["agent_usage"]["complete"] is True
        workers = [
            f
            for f in UsageRecorder(run._kernel.archive).facts()
            if f["context"]["purpose"] == "worker_usage"
        ]
        assert len(workers) == 12
        assert {f["context"]["stage"] for f in workers} == {"diagnose", "optimize", "filter"}
        assert sum(f["usage"]["input_tokens"] + f["usage"]["output_tokens"] for f in workers) == 60
    calls = payloads(tmp_path)
    assert len(calls) == 12  # four diagnoses, four proposals and four critics
    proposals = [p for p in calls if "evolution" in p]
    assert len(proposals) == 4
    assert all(
        p["findings"][0]["insufficient_evidence"] == "No causal execution trace" for p in proposals
    )
    assert len(proposals[-1]["evolution"]["recent_edits"]) == 2
    assert all(
        "private/answer" not in json.dumps(p) and '"split": "test"' not in json.dumps(p)
        for p in calls
    )
    assert result["usage"]["incomplete_usage"] == 7  # unmetered deterministic grades
    # Cache reuse means only one Train execution for each frozen round parent.
    target_calls = [
        json.loads(line) for line in (directory / "target-calls.jsonl").read_text().splitlines()
    ]
    assert len([c for c in target_calls if c["task"] == "train"]) == 2
    assert len(target_calls) == 7  # baseline, two Train parents, four candidate Gates
    with resume_run(directory) as run:
        assert run.run() == result
    assert len(payloads(tmp_path)) == 12
    assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 7


def test_advanced_gate_and_kernel_rrsi_rules_both_apply(tmp_path):
    value = mixed_recipe(tmp_path)
    value["orchestrator"]["operators"]["gate"] = dict(
        use="retention_cost_gate",
        config=dict(
            cost_metric="tokens", success_threshold=0.75, min_retention=1, min_gain=0, max_cost=1000
        ),
    )
    value["orchestrator"]["config"].update(beta0=0, beta1=0)
    with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
        assert result["search"]["trajectory"] == [0.5, 0.8, 0.8]
        first = run._kernel.archive.get("attempt-0:terminal")["event"]
        assert first["status"] == "rejected_gate"
        assert json.loads(first["reason"])["reason"] == "cost_rule"
        # The configured Gate accepts this gain, but the Kernel cost rule rejects it.
        saved_gate = run._kernel.journal.get("attempt-0:gate")
        assert decode(saved_gate["value"]).accepted is True
        for attempt in ("attempt-2", "attempt-3"):
            event = run._kernel.archive.get(attempt + ":terminal")["event"]
            assert event["status"] == "rejected_gate"
            assert decode(run._kernel.journal.get(attempt + ":gate")["value"]).accepted is False
        # The cheaper candidate satisfies RRSI but is still blocked by domain min_gain.
        assert "gain=" in run._kernel.archive.get("attempt-2:terminal")["event"]["reason"]
        assert result["usage"]["incomplete_usage"] == 7  # unmetered deterministic grades


def test_rrsi_gate_domain_limits_remain_binding_with_advanced_diagnosis(tmp_path):
    value = mixed_recipe(tmp_path)
    value["orchestrator"]["operators"]["gate"]["config"] = dict(
        max_cost=110, min_retention=1, success_threshold=0.75
    )
    with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
        first = run._kernel.archive.get("attempt-0:terminal")["event"]
        assert json.loads(first["reason"])["reason"] == "domain_guard"
        assert result["search"]["trajectory"] == [0.5, 0.8, 0.795]


@pytest.mark.parametrize("fault", ["task", "path", "component", "error", "incomplete"])
def test_invalid_native_diagnosis_never_reaches_mutation_or_gate(tmp_path, fault):
    value = mixed_recipe(tmp_path, diagnosis_fault=fault)
    value["loop"]["max_attempts"] = 2
    with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
        assert result["selected_version"] == run.root_id
        assert not run._kernel.archive.evaluation("attempt-0:candidate-val")
        terminals = run._kernel.archive.query(kind="attempt_finished")
        assert terminals and all(e["event"]["status"] == "failed" for e in terminals)
        assert all(e["event"]["stage"] == "diagnose" for e in terminals)
    calls = payloads(tmp_path)
    assert calls and all("rollout" in p for p in calls)
    if fault == "incomplete":
        assert len(calls) == 2
        assert result["reason"] == "attempt_limit"
        assert result["usage"]["incomplete_usage"] > 0


@pytest.mark.parametrize(
    "stage,binding,protocol",
    [
        (
            "optimize",
            dict(
                use="targeted_component_mutator",
                config=dict(objective="fixture", components={"prompt": ["prompts/system.md"]}),
            ),
            "proposal",
        ),
        (
            "filter",
            dict(
                use="novelty_and_minibatch_guard",
                config=dict(similarity_threshold=1, sample_size=1, min_gain=0, syntax_check=True),
            ),
            "screen",
        ),
    ],
)
def test_incompatible_advanced_replacement_fails_before_worker_calls(
    tmp_path, stage, binding, protocol
):
    value = mixed_recipe(tmp_path)
    value["orchestrator"]["operators"][stage] = binding
    with pytest.raises(ValueError, match="declaring corsi.rrsi." + protocol):
        with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=tmp_path / "run"):
            pytest.fail("RRSI evidence protocol was bypassed")
    assert not (tmp_path / "worker.jsonl").exists()
