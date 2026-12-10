# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline components for DGM system tests: staged Train eval, Val selection and resume."""

import json
from pathlib import Path
from types import SimpleNamespace

import yaml

from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.paths import PROJECT
from tests.support.recipe_components import Benchmark as BaseBenchmark
from tests.support.recipe_components import OfflineModel, Usage
from tests.support.recipe_components import Target as BaseTarget

PROMPT = "prompts/system.md"


def recipe(config, tmp_path, **options):
    overlay = yaml.safe_load((PROJECT / "library/algorithms/dgm/recipe.yaml").read_text())
    config["orchestrator"] = overlay["orchestrator"]
    config["orchestrator"]["config"].update(
        {
            "max_generation": 2,
            "selfimprove_size": 1,
            "selfimprove_workers": 1,
            "small_eval_size": 2,
            "medium_eval_size": 3,
            "test_more_threshold": 0.5,
            "full_eval_min_threshold": 0.75,
            "enable_meta_entries": False,
            "seed": 42,
            **options,
        }
    )
    config["loop"].update(max_attempts=6, max_retries=0, stage_timeout=180, total_timeout=900)
    seed = tmp_path / "seed" / PROMPT
    seed.parent.mkdir(parents=True)
    seed.write_text("Initial prompt\n", encoding="utf-8")
    config["target"]["include"] = [PROMPT]
    config["target"]["adapter"] = dict(module=__name__, name="Target")
    config["evaluation"]["benchmark"].update(module=__name__, name="StagedScoreBenchmark")
    config["worker"]["client"] = dict(module=__name__, name="Model")
    config["scope"] = dict(editable=[PROMPT], readonly=[], no_access=[])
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
        if "Applied Candidate Patch" in system:
            reply = json.dumps(dict(impact="Improved", improvements="Higher accuracy", regressions="None", score=2))
            return SimpleNamespace(content=f"```json\n{reply}\n```", usage_metadata=Usage(), response_model="offline")
        if "Candidate Implementation" in system:
            reply = json.dumps(
                dict(
                    log_summarization="Initial prompt fails medium/hard tasks.",
                    potential_improvements=["Upgrade prompt to v2"],
                    improvement_proposal="Upgrade prompt to improved strategy.",
                    implementation_suggestion="Write improved instructions into prompts/system.md.",
                    problem_description="Replace prompts/system.md with improved instructions.",
                )
            )
            return SimpleNamespace(content=f"```json\n{reply}\n```", usage_metadata=Usage(), response_model="offline")
        # Optimize call (direct_llm_patch)
        opt_count = sum(
            "Candidate Implementation" not in row[0]["content"] and "Applied Candidate Patch" not in row[0]["content"]
            for row in requests
        )
        marker = "IMPROVED_V1" if opt_count == 0 else "IMPROVED_V2"
        patch = json.dumps(
            dict(
                operations=[
                    dict(
                        op="write",
                        path=PROMPT,
                        content=f"Improved prompt {marker}\n",
                    )
                ]
            )
        )
        return SimpleNamespace(content=patch, usage_metadata=Usage(), response_model="offline")


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        store = SnapshotStore(directory, FileRules(lambda _: True, "dgm-test"))
        text = store.load(snapshot_id).files[PROMPT].content.decode()
        if "IMPROVED_V2" in text:
            score = 1.0
        elif "IMPROVED_V1" in text:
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
