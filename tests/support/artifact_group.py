# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline task and native-session transport for the real group runtime integration."""

import json
import re
import time
from pathlib import Path

from corsi.adapters.workers.continuous_session.manager import read_json, write_json
from corsi.substrate.configuration import fields
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.fixtures.continuous_session_driver import OfflineSessionDriver


class Driver(OfflineSessionDriver):
    def normalize_config(self, config):
        value = fields(config, dict(env_names=["PYTHONPATH"]), ("trace",))
        return value

    def run_turn(self, turn, workspace, prompt_file, state_dir):
        config = self.normalize_config(turn["driver"])
        prompt = prompt_file.read_text()
        assert "TASK CONTEXT" in prompt
        index, role = re.search(r"attempt-(\d+)-agent-([abc])", turn["attempt_id"]).groups()
        path = Path(turn["directory"]) / "native.json"
        previous = (
            read_json(path)
            if path.exists()
            else {"history": [], "session": "group-session-" + role}
        )
        assert turn["previous_session_id"] == (previous["session"] if previous["history"] else None)
        before = {name: (workspace / f"agents/{name}.txt").read_text() for name in "abc"}
        # A real rendezvous proves all three managed calls are in flight together.
        ready = Path(config["trace"]).parent / "ready" / index
        ready.mkdir(parents=True, exist_ok=True)
        (ready / role).touch()
        until = time.monotonic() + 20
        while len(list(ready.iterdir())) < 3 and time.monotonic() < until:
            time.sleep(0.02)
        assert len(list(ready.iterdir())) == 3, "Group workers were serialized"
        target = workspace / f"agents/{role}.txt"
        target.write_text(
            str(int(before[role]) - 1)
            if role == "a"
            else str(int(before[role]) + 1)
            if role == "b"
            else "invalid"
        )
        entry = dict(
            role=role,
            round=int(index),
            before=before,
            sequence=turn["sequence"],
            session=previous["session"],
        )
        previous["history"].append(entry)
        write_json(path, previous)
        with open(config["trace"], "a") as log:
            log.write(json.dumps(entry) + "\n")
        receipt = {
            key: turn[key]
            for key in ("schema", "scope_id", "binding", "backend", "attempt_id", "sequence")
        }
        receipt.update(
            status="completed",
            dispatched=True,
            safe_to_resume=True,
            native_session_id=previous["session"],
            resumed=len(previous["history"]) > 1,
            history_evidence=dict(prior_turns=len(previous["history"]) - 1),
            lifecycle=dict(process_exited=True),
        )
        write_json(Path(turn["receipt_path"]), receipt)
        return dict(status="completed", native_session_id=previous["session"])


class Target:
    execution_timeout = 10
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def from_runtime(cls, config, runtime):
        value = cls()
        value.directory = Path(runtime["directory"])
        return value

    def execute(self, snapshot_id, task, *, timeout):
        store = SnapshotStore(self.directory, FileRules(lambda _: True, "group-test"), create=False)
        with store.materialize(store.load(snapshot_id)) as workspace:
            values = {name: (workspace / f"agents/{name}.txt").read_text() for name in "abc"}
        with (self.directory / "task-calls.jsonl").open("a") as log:
            log.write(
                json.dumps(
                    dict(
                        snapshot=snapshot_id,
                        values=values,
                        plan=task.public_input["optimization_group"],
                    )
                )
                + "\n"
            )
        if "invalid" in values.values():
            return dict(status="failed", output=None, elapsed=0.001)
        return dict(status="completed", output=values, elapsed=0.001)


class Benchmark:
    grading_timeout = 10
    retry_safe = True
    grader_id, runtime_id = "group-offline-grader", "group-offline-runtime"
    metrics = {
        name + ".rank": dict(
            unit="rank", direction="minimize", aggregation="mean", zero_is_failure=False
        )
        for name in "abc"
    }
    failure_scores = {name + ".rank": 999.0 for name in "abc"}

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def prepare(cls, config, context):
        return dict(
            schema_version=1,
            tasks=[
                dict(
                    task_id="arena-" + split,
                    content_id="arena-v1-" + split,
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
                metrics=cls.metrics,
                failure_scores=cls.failure_scores,
                execution={},
                grading={},
            ),
        )

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def grade(self, task, output, *, timeout):
        return {name + ".rank": float(output["output"][name]) for name in "abc"}

    def aggregate(self, scores):
        return {name: sum(row[name] for row in scores) / len(scores) for name in self.metrics}
