# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Five method/source wiring runs with real Jiuwen Tasks and native Workers.

Only source dataset/feedback is synthetic, so this is algorithm integration
evidence. Six real release datasets and graders are verified independently by
test_jiuwenswarm_experiment.py. No LocalTarget or model client is substituted.
"""

import json
import os
import re
import shutil

import pytest
import yaml

from tests.support.jiuwenswarm_methods import PRIVATE, run_method_source
from tests.support.benchmark_sources import searchqa_source as searchqa_source

pytestmark = pytest.mark.skipif(
    not os.environ.get("CORSI_JIUWEN_TASK_IMAGE"),
    reason="Select an explicit native Jiuwen Task image and mount Docker socket",
)


def test_jiuwen_one_question_searchqa_baseline_uses_original_scorer(
    tmp_path, monkeypatch, searchqa_source
):
    from corsi.adapters.benchmarks.searchqa import data
    from corsi.run.experiment_run import execute
    from tests.support.jiuwenswarm_broker import jiuwenswarm_broker
    from tests.support.miniagent_http import provider
    from tests.support.paths import PROJECT

    image = os.environ["CORSI_JIUWEN_TASK_IMAGE"]
    definition = data.definition()
    cache = tmp_path / "cache"
    shutil.copytree(searchqa_source, cache / definition["cache_key"])
    fixture = tmp_path / "fixtures"
    fixture.mkdir()
    (fixture / "sitecustomize.py").write_text(
        "from corsi.adapters.benchmarks.searchqa import data\n"
        f"data.definition = lambda: {definition!r}\n"
    )
    monkeypatch.syspath_prepend(str(fixture))
    source = PROJECT / "experiments/harness-method-comparison/jiuwenswarm-searchqa-baseline.yaml"
    config = yaml.safe_load(source.read_bytes())
    config["benchmark"]["counts"] = dict(train=1, val=1, test=1)
    config["agent"]["target"].update(container_image=image, max_turns=1, max_calls=10, timeout=120)
    path = tmp_path / "baseline.yaml"
    path.write_text(yaml.safe_dump(config))
    model_calls = []

    def answer(response):
        match = re.search(r"test question (\d+)\?", str(model_calls[-1]["messages"]))
        assert match
        response["choices"][0]["message"]["content"] = "alias " + match[1]

    with provider(host="0.0.0.0", transform=answer) as (llm, model_calls):
        with jiuwenswarm_broker(tmp_path, monkeypatch, llm, image=image, timeout=120):
            monkeypatch.setenv("MODEL_NAME", llm["model_name"])
            result, code = execute(
                tmp_path / "run", config=path, offline=True, evaluate_only=True, dataset_cache=cache
            )
        assert len(model_calls) == 1
    assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1


@pytest.mark.parametrize(
    "benchmark,method",
    [
        ("searchqa", "gepa"),
        ("searchqa", "ace"),
        ("searchqa", "opro"),
        ("searchqa", "ahe"),
        ("hotpotqa", "component_rca"),
    ],
)
def test_public_method_uses_real_task_worker_prompt_selection_and_resume(
    tmp_path, benchmark, method
):
    source = run_method_source(tmp_path / "source", benchmark, method)
    report, result = source.report, source.result
    assert result["final_complete"] and result["metrics"]["correct"] == 1
    assert report["selected_version"] != report["root_id"]
    terminals = [attempt["terminal"]["event"] for attempt in report["attempts"]]
    retained_status = {"gepa": "admitted", "ace": "updated", "ahe": "updated"}.get(
        method, "promoted"
    )
    assert terminals and any(row["status"] == retained_status for row in terminals)
    assert all(isinstance(row["reason"], str) and row["reason"] for row in terminals)
    test = [evaluation for evaluation in report["evaluations"] if evaluation["split"] == "test"]
    assert len(test) == 1 and test[0]["snapshot_id"] == report["selected_version"]
    assert all(evaluation["complete"] for evaluation in report["evaluations"])
    assert source.marker.encode() in source.selected_prompt
    recipe = yaml.safe_load((source.root / "input/recipe.yaml").read_text())
    assert recipe["target"]["adapter"]["config"]["backend"] == "jiuwenswarm"
    assert recipe["target"]["adapter"]["name"] == "AgentTarget"
    editable = {
        "ahe": ["agent.yaml", "prompts/**", "skills/**"],
        "component_rca": ["agent.yaml", "prompts/system.md", "skills/strict_output/SKILL.md"],
    }
    assert recipe["scope"]["editable"] == editable.get(method, ["prompts/system.md"])
    assert recipe["scope"]["readonly"] == []
    assert recipe["scope"]["no_access"] == ["config/**", "components.yaml"]
    worker = recipe["worker"]["client"]
    assert (worker["module"], worker["name"]) == (
        "corsi.adapters.workers.client", "AgentClient"
    )
    assert worker["config"]["backend"] == ("miniagent" if method == "ahe" else "jiuwenswarm")
    assert source.workers and all(
        not any(canary in json.dumps(request["messages"]) for canary in PRIVATE)
        for request in source.workers
    )
    assert any("TRAIN_QUESTION_" in json.dumps(request["messages"]) for request in source.workers)
    if method == "ahe":
        assert not any(
            key in worker["config"] for key in ("source_dir", "python_executable", "environment")
        )
        assert any(
            "[AHE: debug task]" in json.dumps(request["messages"]) and not request.get("tools")
            for request in source.workers
        )
        edit_calls = [
            request
            for request in source.workers
            if request.get("tools")
            or any(message["role"] == "tool" for message in request["messages"])
        ]
        assert len(edit_calls) == 4
        messages = edit_calls[-1]["messages"]
        names = [
            call["function"]["name"]
            for message in messages
            for call in message.get("tool_calls", [])
        ]
        assert names == ["read_file", "write_file", "read_file"]
        assert len([message for message in messages if message["role"] == "tool"]) == 3
    else:
        assert all(not request.get("tools") for request in source.workers)
    targets = [request for request in source.calls if request["model"] == "jiuwen-method-target"]
    assert any(source.marker not in json.dumps(request["messages"]) for request in targets)
    assert any(source.marker in json.dumps(request["messages"]) for request in targets)
    outputs = []
    for path in (source.root / "run/evaluations").rglob("*.json"):
        fact = json.loads(path.read_bytes())
        if fact.get("kind") != "report":
            continue
        for item in fact["report"]["items"]:
            outputs += [
                call["result"]["output"]
                for call in item["calls"]
                if call["stage"] == "execute" and not call.get("error")
            ]
    assert outputs
    for output in outputs:
        trace = output["trace"]
        assert any(
            row.get("type") == "upstream_record"
            and row["record"].get("type") == "result"
            and row["record"]["status"] == "completed"
            for row in trace
        )
        task = next(row for row in trace if row.get("type") == "task_container")
        assert task["removed"] and task["model_only_network"] and task["mounts"] == 0
    # This test-only feedback grader is deliberately outside the production
    # deterministic whitelist. Keep its none facts/warnings; no model call may
    # add another incomplete record or unknown call count.
    assert result["usage"]["incomplete_usage"] == result["usage"]["unmetered"]
    assert result["usage"]["unknown_call_counts"] == result["usage"]["unmetered"]
    assert result["usage"]["known_calls"] == len(source.calls)
    changes = json.loads((source.root / "reports/evolution.json").read_bytes())["selected_changes"]
    assert changes == [dict(path="prompts/system.md", component="prompt", kind="modified")]
    assert (source.root / "changes.md").is_file()
