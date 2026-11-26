# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned legacy Tetris evaluation and learning-delivery requirements."""

import asyncio
import hashlib
import json
import math
import os
import shutil
import time
from pathlib import Path

from corsi.substrate.configuration import fields
from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from examples.artifact_optimization.tasks.tetris_legacy_six.context.tools.tetris_arena.league import (
    LANES,
    RULES,
    standings,
)

METRICS = {
    name + "." + key: dict(unit=key, direction=direction, aggregation="mean", zero_is_failure=False)
    for name in LANES
    for key, direction in [("rank", "minimize"), ("survival_ticks", "maximize")]
}
FAILURE = {key: 7.0 if key.endswith(".rank") else 0.0 for key in METRICS}


def learning_evidence(root, role):
    """Require a completed training checkpoint/export and matching actual probe."""
    if role not in ("distillation", "self-play"):
        return dict(required=False, passed=True)
    reports = []
    for path in Path(root).rglob("report.json"):
        try:
            reports.append((path, json.loads(path.read_bytes())))
        except (ValueError, OSError):
            continue
    for path, report in reports:
        losses = report.get("losses") or report.get("loss_history") or []
        checkpoint, policy = path.parent / "model.pt", path.parent / "policy.mjs"
        if (
            report.get("mode") == "probe"
            or report.get("complete") is not True
            or not losses
            or not isinstance(losses, list)
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in losses)
            or not checkpoint.is_file()
            or not checkpoint.stat().st_size
            or not policy.is_file()
        ):
            continue
        if role == "distillation" and not report.get("examples"):
            continue
        if role == "self-play" and not report.get("episodes"):
            continue
        digest = hashlib.sha256(policy.read_bytes()).hexdigest()
        for probe, value in reports:
            if (
                value.get("mode") == "probe"
                and value.get("complete") is True
                and value.get("episodes")
                and value.get("policy_sha256") == digest
            ):
                return dict(
                    required=True,
                    passed=True,
                    training=str(path),
                    probe=str(probe),
                    checkpoint=str(checkpoint),
                    export=str(policy),
                    export_sha256=digest,
                    losses=losses,
                    examples=report.get("examples"),
                    episodes=report.get("episodes"),
                )
    return dict(
        required=True,
        passed=False,
        reason="Missing completed training/checkpoint/export and matching probe",
    )


class Target:
    retry_safe = True
    execution_timeout = 180

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def from_runtime(cls, config, runtime):
        value = cls()
        value.directory = Path(runtime["directory"])
        return value

    def execute(self, snapshot_id, task, *, timeout):
        started = time.monotonic()
        plan = task.public_input["optimization_group"]
        order = plan["order"]
        if len(order) != 6 or set(order) != set(LANES):
            raise ValueError("This legacy Tetris task requires the six original players")
        store = SnapshotStore(
            self.directory, FileRules(lambda _: True, "tetris-task"), create=False
        )
        key = hashlib.sha256((snapshot_id + task.content_id).encode()).hexdigest()
        evidence = self.directory / "task-evidence" / key
        evidence.mkdir(parents=True, exist_ok=True)
        with store.materialize(store.load(snapshot_id)) as workspace:
            tools = workspace / "context/tools"
            for source, name in [
                (tools / "tetris_arena/arena.mjs", "arena.mjs"),
                (tools / "tetris_battle/policy-host.mjs", "policy-host.mjs"),
                (workspace / "context/game/engine.js", "engine.mjs"),
            ]:
                shutil.copyfile(source, evidence / name)
            payload = dict(
                seed=plan["seed"],
                roster=[
                    dict(id=name, source=(workspace / f"agents/{name}/policy.mjs").read_text())
                    for name in order
                ],
                **RULES,
            )
        run = ProcessRun()
        stdout, stderr = asyncio.run(
            run.execute(
                ["node", str(evidence / "arena.mjs")],
                json.dumps(payload).encode(),
                cwd=evidence,
                env=dict(os.environ),
                timeout=min(timeout, 180),
                output_limit=32 * 1024 * 1024,
                fail_on_output_limit=True,
            )
        )
        (evidence / "stderr.txt").write_bytes(stderr)
        if run.process.returncode or not run.state.get("scope_closed"):
            raise RuntimeError("Arena process failed or shutdown is unverified")
        game = json.loads(stdout)
        (evidence / "replay.json").write_bytes(stdout)
        record = game["record"]
        end = record["durationTicks"]
        if set(game["eliminations"]) != set(order):
            raise ValueError("Arena returned a different roster")
        if not game["invalid"] and not record["result"]["finished"] and end != RULES["maxTicks"]:
            raise ValueError("Arena stopped before terminal state or safety cap")
        scores = (
            None
            if game["invalid"]
            else standings(end, game["eliminations"], record["result"]["winnerId"])
        )
        (evidence / "summary.json").write_text(
            json.dumps(
                dict(
                    plan=plan,
                    snapshot=snapshot_id,
                    standings=scores,
                    invalid=game["invalid"],
                    lifecycle=run.state,
                )
            )
        )
        return dict(
            status="failed" if game["invalid"] else "completed",
            output=dict(
                standings=scores, invalid=game["invalid"], replay=str(evidence / "replay.json")
            ),
            elapsed=time.monotonic() - started,
        )


class Benchmark:
    retry_safe = True
    grading_timeout = 10
    grader_id, runtime_id = "legacy-tetris-rank-survival-v1", "legacy-tetris-18000ticks-100ms-v1"
    metrics, failure_scores = METRICS, FAILURE

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def prepare(cls, config, context):
        return dict(
            schema_version=1,
            tasks=[
                dict(
                    task_id="tetris-" + split,
                    content_id="tetris-legacy-v1-" + split,
                    split=split,
                    public_input={},
                )
                for split in ("train", "val")
            ],
            public_artifacts=[],
            private_artifacts=[],
            conditions=dict(
                grader_id=cls.grader_id,
                runtime_id=cls.runtime_id,
                metrics=METRICS,
                failure_scores=FAILURE,
                execution=dict(rules=RULES),
                grading={},
            ),
        )

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def grade(self, task, output, *, timeout):
        return {
            name + "." + key: float(row[key])
            for name, row in output["output"]["standings"].items()
            for key in ("rank", "survival_ticks")
        }

    def aggregate(self, scores):
        return {name: sum(row[name] for row in scores) / len(scores) for name in METRICS}
