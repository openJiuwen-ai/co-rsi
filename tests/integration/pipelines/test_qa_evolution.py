# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real public QA assembly with a local HTTP model and frozen Prompt transfer.

Local split fixtures give the source and transfer target independent task sets.
"""

import hashlib
import json

import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import load_recipe
from tests.support.experiment_fixture_builder import write_fixture
from corsi.run.experiment import prepare_experiment
from corsi.substrate.reporting import read_report
from tests.support.miniagent_http import provider
from tests.support.paths import PROJECT


def test_private_qa_worker_and_frozen_transfer(tmp_path, monkeypatch):
    source_config = tmp_path / "source.yaml"
    write_fixture(PROJECT / "tests/fixtures/legacy-config/hotpotqa.yaml", source_config)
    requests = []

    def transform(response):
        messages = requests[-1]["messages"]
        tools = requests[-1].get("tools", [])
        can_edit = any(t["function"]["name"] == "write_file" for t in tools)
        choice = response["choices"][0]
        if can_edit and not any(m["role"] == "tool" for m in messages):
            choice.update(
                finish_reason="tool_calls",
                message=dict(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        dict(
                            id="edit",
                            type="function",
                            function=dict(
                                name="write_file",
                                arguments=json.dumps(
                                    dict(
                                        path="prompts/system.md",
                                        content="Use the supplied context and return a concise answer.",
                                    )
                                ),
                            ),
                        )
                    ],
                ),
            )
        else:
            choice["message"]["content"] = (
                "Use the supplied context."
                if "Analyze Train feedback" in str(messages)
                else "42"
            )

    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        source = prepare_experiment(source_config, tmp_path / "source-input", offline=True)
        with create_run(load_recipe(source), run_dir=tmp_path / "source-run") as run:
            result = run.run()
            audit = run.audit(result["selected_version"])
            assert result["reason"] == "attempt_limit" and audit["complete"]
        workers = [
            r
            for r in requests
            if "Analyze Train feedback" in str(r["messages"])
            or any(t["function"]["name"] == "write_file" for t in r.get("tools", []))
        ]
        assert workers
        for split in ("val", "test"):
            rows = [
                json.loads(line)
                for line in (source.parent / f"dataset/{split}.jsonl").read_text().splitlines()
            ]
            assert all(
                row["task_id"] not in str(workers) and row["prompt"] not in str(workers)
                for row in rows
            )
        legacy = tmp_path / "legacy.yaml"
        legacy.write_text(
            yaml.safe_dump(
                dict(
                    extends=str((PROJECT / "tests") / "fixtures/legacy-config/musique.yaml"),
                    transfer_from=str(tmp_path / "source-run"),
                    loop=dict(max_attempts=0),
                )
            )
        )
        config = tmp_path / "transfer.yaml"
        write_fixture(legacy, config)
        target = prepare_experiment(config, tmp_path / "target-input", offline=True)
        provenance = json.loads((target.parent / "transfer-provenance.json").read_text())
        assert provenance["selected_version"] == result["selected_version"]
        assert (
            provenance["prompt_sha256"]
            == hashlib.sha256((target.parent / "source/prompts/system.md").read_bytes()).hexdigest()
        )
        before = len(requests)
        with create_run(load_recipe(target), run_dir=tmp_path / "target-run") as run:
            target_result = run.run()
            target_audit = run.audit(target_result["selected_version"])
            assert target_result["attempts"] == [] and target_audit["complete"]
        assert all(not r.get("tools") for r in requests[before:])
        usage = read_report(tmp_path / "target-run")["usage"]
        assert usage["known_calls"] == len(requests) - before
        before = len(requests)
        with resume_run(tmp_path / "target-run") as run:
            assert run.run() == target_result
            assert run.audit(target_result["selected_version"]) == target_audit
        assert len(requests) == before
