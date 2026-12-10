# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline components for HyperAgents (DGM-H) system tests."""

import json
from pathlib import Path
from types import SimpleNamespace

import yaml

from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.paths import PROJECT
from tests.support.recipe_components import Benchmark as BaseBenchmark
from tests.support.recipe_components import OfflineModel, Usage
from tests.support.recipe_components import Target as BaseTarget

TASK_PROMPT = "prompts/system.md"
META_PROMPT = "prompts/meta_agent.md"


def recipe(config, tmp_path, **options):
    overlay = yaml.safe_load((PROJECT / "library/algorithms/hyperagents/recipe.yaml").read_text())
    config["orchestrator"] = overlay["orchestrator"]
    config["orchestrator"]["config"].update(
        {
            "max_generation": 2,
            "parent_selection": "best",
            "staged_eval_samples": 2,
            "staged_eval_threshold": 0.4,
            "staged_eval_strict_gt": True,
            "meta_agent_paths": [META_PROMPT],
            "seed": 42,
            **options,
        }
    )
    config["loop"].update(max_attempts=6, max_retries=0, stage_timeout=180, total_timeout=900)
    task_seed = tmp_path / "seed" / TASK_PROMPT
    meta_seed = tmp_path / "seed" / META_PROMPT
    task_seed.parent.mkdir(parents=True, exist_ok=True)
    task_seed.write_text("Initial task agent prompt\n", encoding="utf-8")
    meta_seed.write_text("INITIAL_META_STRATEGY: inspect train failures.\n", encoding="utf-8")
    config["target"]["include"] = [TASK_PROMPT, META_PROMPT]
    config["target"]["adapter"] = dict(module=__name__, name="Target")
    config["evaluation"]["benchmark"].update(module=__name__, name="StagedScoreBenchmark")
    config["worker"]["client"] = dict(module=__name__, name="Model")
    config["scope"] = dict(editable=[TASK_PROMPT, META_PROMPT], readonly=[], no_access=[])
    return config


class FourTrainBenchmark(BaseBenchmark):
    @classmethod
    def prepare(cls, config, context):
        prepared = super().prepare(config, context)
        train = next(task for task in prepared["tasks"] if task["split"] == "train")
        for idx in range(2, 5):
            prepared["tasks"].append(dict(train, task_id=f"train-{idx}", content_id=f"content-train-{idx}"))
        return prepared


class Model(OfflineModel):
    async def invoke(self, *, messages):
        requests = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        with self.log.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(messages) + "\n")
        system = messages[0]["content"]
        if "Active Meta Agent Strategy (Self-Referential)" in system:
            reply = json.dumps(
                dict(
                    analysis="Observed low accuracy on initial prompt.",
                    task_agent_plan="Upgrade task prompt.",
                    meta_agent_plan="Upgrade meta strategy with persistent memory.",
                    implementation_plan="Edit prompts/system.md and prompts/meta_agent.md.",
                )
            )
            return SimpleNamespace(content=f"```json\n{reply}\n```", usage_metadata=Usage(), response_model="offline")

        # Optimize call (direct_llm_patch)
        opt_count = sum(
            "Active Meta Agent Strategy (Self-Referential)" not in row[0]["content"] for row in requests
        )
        if opt_count == 0:
            ops = [
                dict(op="write", path=TASK_PROMPT, content="Improved task prompt V1\n"),
                dict(op="write", path=META_PROMPT, content="EVOLVED_META_STRATEGY_V1: memory enabled.\n"),
            ]
        else:
            ops = [
                dict(op="write", path=TASK_PROMPT, content="Improved task prompt V2\n"),
                dict(op="write", path=META_PROMPT, content="EVOLVED_META_STRATEGY_V2: deeper synthesis.\n"),
            ]
        return SimpleNamespace(
            content=json.dumps(dict(operations=ops)),
            usage_metadata=Usage(),
            response_model="offline",
        )


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        store = SnapshotStore(directory, FileRules(lambda _: True, "hyperagents-test"))
        text = store.load(snapshot_id).files[TASK_PROMPT].content.decode()
        if "V2" in text:
            score = 1.0
        elif "V1" in text:
            score = 0.6
        else:
            score = 0.2
        with (directory / "target-calls.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(dict(snapshot=snapshot_id, split=task.split, task_id=task.task_id)) + "\n")
        return dict(status="completed", output=dict(answer=f"ans:{score}", score=score), elapsed=0.01)


class StagedScoreBenchmark(FourTrainBenchmark):
    def grade(self, task, output, *, timeout):
        payload = output["payload"]
        score = float(payload["score"]) if isinstance(payload, dict) else float(payload)
        return dict(scores={"score": score}, artifacts=[])
