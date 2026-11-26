# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Actual native miniagent client, with every model response served on localhost."""

import json

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.orchestration.runtime import OrchestrationRuntime
from tests.support.miniagent_http import provider
from tests.support.rrsi import recipe


def test_native_client_structured_diagnosis_and_rrsi_proposal(tmp_path, monkeypatch):
    requests, payloads = [], []
    finding = dict(
        observation="Train score is below the fixture target",
        hypothesis="Add a reusable verification step",
        task_ids=["train"],
        paths=["prompts/system.md"],
        components=["prompt"],
        insufficient_evidence="No causal execution trace",
    )

    def transform(response):
        payload = None
        for message in requests[-1]["messages"]:
            for line in str(message.get("content", "")).splitlines():
                try:
                    candidate = json.loads(line)
                except ValueError:
                    continue
                if isinstance(candidate, dict) and any(
                    k in candidate for k in ("rollout", "evolution", "edits")
                ):
                    payload = candidate
        assert payload is not None, requests[-1]["messages"]
        payloads.append(payload)
        if "rollout" in payload:
            answer = dict(summary="Inspect the observed Train failure", findings=[finding])
        elif "evolution" in payload:
            # No proposal can be generated unless the full diagnostic evidence arrived.
            assert payload["findings"] == [finding]
            slot = payload["evolution"]["candidate_slot"]
            old = next(f["content"] for f in payload["files"] if f["path"] == "prompts/system.md")
            answer = dict(
                edits=[
                    dict(
                        component="prompt",
                        hypothesis=finding["hypothesis"],
                        operation=dict(
                            op="replace",
                            path="prompts/system.md",
                            old_text=old,
                            new_text=f"S={0.7 + 0.1 * slot:.1f};C=100;native-slot={slot}",
                        ),
                    )
                ]
            )
        else:
            answer = dict(
                accept=True, reason="one reusable fixture mechanism", components=["prompt"]
            )
        response["choices"][0]["message"]["content"] = json.dumps(answer)

    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        for name, key in (
            ("CORSI_TEST_API_KEY", "api_key"),
            ("CORSI_TEST_BASE_URL", "base_url"),
            ("CORSI_TEST_MODEL", "model_name"),
        ):
            monkeypatch.setenv(name, llm[key])
        value = recipe(tmp_path, attempts=2)
        (tmp_path / "seed/components.yaml").write_text("prompt:\n- prompts/**\n", encoding="utf-8")
        value["worker"]["client"] = dict(
            module="corsi.adapters.workers.client",
            name="AgentClient",
            config=dict(
                backend="miniagent",
                api_key_env="CORSI_TEST_API_KEY",
                base_url_env="CORSI_TEST_BASE_URL",
                model_env="CORSI_TEST_MODEL",
                model_api="chat_completions",
                max_turns=1,
                max_tokens=2048,
                timeout=30,
            ),
        )
        value["orchestrator"]["operators"]["diagnose"] = dict(
            use="structured_rca_diagnoser",
            config=dict(components={"prompt": ["prompts/system.md"]}),
        )
        value["orchestrator"]["operators"]["rollout"] = dict(
            use="cached_failure_sampler",
            config=dict(sample_size=1, exploration_fraction=0.25, success_threshold=0.9),
        )
        value["loop"].update(stage_timeout=60, total_timeout=240)
        directory = tmp_path / "run"
        with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=directory) as run:
            result = run.run()
            assert result["search"]["trajectory"] == [0.5, 0.8]
            assert result["usage"]["incomplete_usage"] == 4  # unmetered deterministic grades
            assert (
                OrchestrationRuntime(run._kernel).artifact(
                    "attempt-0:diagnose", "diagnosis-response"
                )["agent_usage"]["complete"]
                is True
            )
        assert len(requests) == 6  # diagnosis/proposal/critic for each candidate
        assert len([p for p in payloads if "evolution" in p]) == 2
        assert all("private/answer" not in json.dumps(p) for p in payloads)
        with resume_run(directory) as run:
            assert run.run() == result
        assert len(requests) == 6
        from corsi.reports.evolution_details import details
        from corsi.reports.reading import GROUPS
        from corsi.substrate.reporting import read_report

        report = read_report(directory)
        groups = details(directory, report)["cost_groups"]
        assert groups["worker_filter"]["known_calls"] == 2
        assert groups["worker_diagnose"]["known_calls"] == 2
        assert groups["worker_optimize"]["known_calls"] == 2
        assert groups["unclassified"]["known_calls"] == 0
        for field in ("known_calls", "known_tokens"):
            assert sum(group[field] for group in groups.values()) == report["usage"][field]
        assert GROUPS["worker_filter"] == "候选审查"
