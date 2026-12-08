# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Module contracts for tree selection and barriers; no model/target execution."""

import json
from types import SimpleNamespace

import pytest

from corsi.contracts.interfaces import OptimizeContext
from corsi.contracts.models import (
    Decision,
    DiagnosisReport,
    OperatorContext,
    ParentSelection,
    RolloutPlan,
    VersionSummary,
)
from corsi.contracts.validation import InvalidOperatorOutput, validate_selection
from library.common.operators.optimize.agentic_mutator import AgenticMutator
from library.common.operators.select.agent_tree_selector import AgentTreeSelector
from library.common.orchestrators.tree_exploration import Orchestrator, normalize_config, validate_loop
from tests.support.rollout_report import report


@pytest.mark.parametrize(
    "ids,pool,valid",
    [
        (("a",) * 4, ["a"], True),
        (("a", "b", "a", "b"), ["a", "b"], True),
        (("a", "b", "a", "a"), ["a", "b"], True),
        (("a", "a", "a", "a"), ["a", "b"], False),
        (("a", "b", "c", "d"), list("abcd"), True),
        (("a", "a", "b", "c"), list("abcd"), False),
        (("a", "b", "c", "z"), list("abcd"), False),
    ],
)
def test_frontier_eligibility_and_bootstrap(ids, pool, valid):
    value = ParentSelection(ids, ("potential",) * 4)
    versions = tuple(VersionSummary(p) for p in pool)
    if valid:
        assert validate_selection(value, versions, count=4) == value
    else:
        with pytest.raises(InvalidOperatorOutput):
            validate_selection(value, versions, count=4)


def test_selector_reads_tree_and_delivers_rationales(monkeypatch):
    records, seen = {}, {}

    def deliver(self, workspace, diagnosis, ctx):
        seen.update(json.loads(workspace.files["context/evolution-tree.json"]))
        assert workspace.access("context/evolution-tree.json") == "readonly"
        workspace.write_bytes(
            workspace.report_path,
            json.dumps({"parents": [{"snapshot_id": p, "reason": "under-explored branch"} for p in "abcd"]}).encode(),
        )

    monkeypatch.setattr(AgenticMutator, "optimize", deliver)
    selector = AgentTreeSelector(count=4)
    value = selector.select(
        tuple(VersionSummary(p, 1) for p in "abcd"),
        (),
        OptimizeContext(
            call_id="select",
            config={"direction": "maximize"},
            inputs={"evolution_tree": {"revision": "r", "nodes": []}},
            record=records.__setitem__,
        ),
    )
    assert value.parent_ids == tuple("abcd")
    assert seen["evolution_tree"]["revision"] == "r"
    assert records["parent-selection"]["tree_revision"] == "r"


@pytest.mark.parametrize("delivery", [b"{}", b"not-json", b'{"parents":[{"snapshot_id":"x","reason":"new"}]}'])
def test_selector_rejects_invalid_deliveries(monkeypatch, delivery):
    monkeypatch.setattr(AgenticMutator, "optimize", lambda s, w, d, c: w.write_bytes(w.report_path, delivery))
    with pytest.raises(InvalidOperatorOutput):
        AgentTreeSelector(count=1).select(
            (VersionSummary("a"),),
            (),
            OptimizeContext(call_id="select", inputs={"evolution_tree": {"revision": "r"}}, record=lambda *a: None),
        )


class Runtime:
    """Independent phase oracle, not a kernel run or end-to-end experiment."""

    def __init__(self, fail_stage=None):
        self.records, self.ends, self.calls = {}, {}, []
        self.operators = SimpleNamespace(
            **{s: s for s in ("select", "rollout", "diagnose", "optimize", "filter", "gate")}
        )
        self.fail_stage = fail_stage

    def load_record(self, key):
        return self.records.get(key)

    @staticmethod
    def artifact(key, name, **kw):
        return {"text": "invalid joint JSON"}

    def record(self, key, value):
        if key in self.records:
            assert self.records[key] == value
        self.records[key] = value
        return value

    @staticmethod
    def version_state():
        return {"population": list("abcd")}

    @staticmethod
    def evolution_tree():
        return {"revision": "r", "nodes": []}

    def start(self, attempt, **kw):
        pass

    @staticmethod
    def context(attempt):
        return OperatorContext(call_id=attempt, config={"direction": "maximize"})

    @staticmethod
    def versions(ids):
        return tuple(VersionSummary(p, 2 if p.startswith("c-") else 1) for p in ids)

    def call(self, stage, *, key, stage_input):
        self.calls.append(stage)
        if stage == "select":
            return ParentSelection(tuple("abcd"), ("potential",) * 4)
        if stage == "diagnose":
            assert len(stage_input["joint_branches"]) == 4
            assert [b["parent"] for b in stage_input["joint_branches"]] == list("abcd")
            if self.fail_stage == "diagnose":
                raise InvalidOperatorOutput("invalid joint delivery")
            plan = dict(
                format="joint-diagnosis-v1",
                comparison="Compare mechanisms across a, b, c, d",
                directions=[
                    dict(
                        branch_slot=i,
                        parent_snapshot_id=p,
                        direction="direction-" + p,
                        rationale="complementary " + p,
                        verification_plan="compile and full public correctness",
                    )
                    for i, p in enumerate("abcd")
                ],
            )
            return DiagnosisReport("a", plan["comparison"], plan=json.dumps(plan))
        return Decision(True, "correct")

    def record_result(self, attempt, stage, result):
        assert stage == "diagnose"
        parent = "abcd"[int(attempt.rsplit("-", 1)[-1])]
        assert result.parent_snapshot_id == parent
        assert "direction-" + parent in result.summary
        self.record(attempt + ":diagnose", result)

    def terminal(self, attempt):
        return self.ends.get(attempt)

    def finish_attempt(self, attempt, status, reason, **kw):
        if status == "no_change":
            assert kw.get("parent")
        self.ends[attempt] = status

    def fail(self, attempt, reason):
        self.ends[attempt] = "failed"

    @staticmethod
    def rollout_input(attempt, parent, ctx):
        return dict(attempt=attempt, parent=parent, ctx=ctx)

    def map(self, stage, *, inputs, keys, batch_key, max_concurrency):
        self.calls.append(stage)
        assert max_concurrency == 4
        result = []
        for i, row in enumerate(inputs):
            assert row["ctx"].inputs["branch_slot"] == int(row["attempt"].rsplit("-", 1)[-1])
            failed = stage == self.fail_stage and i == 0
            if stage == "optimize":
                assert "direction-" + row["parent"] in row["diagnosis"].summary
                assert len(row["ctx"].inputs["joint_directions"]) == 4
            value = {
                "rollout": RolloutPlan(("t0", "t1")),
                "diagnose": DiagnosisReport(row["parent"], "direction"),
                "optimize": {"snapshot_id": "c-" + row["parent"]},
                "filter": Decision(True, "valid"),
            }[stage]
            result.append(
                SimpleNamespace(failed=failed, error=ValueError("branch failure") if failed else None, value=value)
            )
        return result

    def record_candidate(self, *args):
        pass

    def evaluate_many(self, requests, *, parallelism):
        split = requests[0]["split"]
        assert self.calls[-1] == ("rollout" if split == "train" else "filter")
        self.calls.append("train-score" if split == "train" else "score")
        assert parallelism == (4 if split == "train" else 1)
        if split == "val":
            for parent, child in zip(requests[::2], requests[1::2], strict=False):
                assert parent["dispatch_group"] == child["dispatch_group"]
        return [report(r["snapshot_id"], split=split) for r in requests]

    @staticmethod
    def evaluation_report(key):
        return report("root", split="val")

    def commit_evolution_round(self, key, entries, *, attempts, selected):
        self.calls.append("commit")
        assert len(entries) == (0 if self.fail_stage in ("diagnose", "rollout") else 3 if self.fail_stage else 4)
        assert len(attempts) == 4
        if self.fail_stage not in ("diagnose", "rollout"):
            assert selected.startswith("c-")
        return self.record(f"evolution-round:{key}:commit", {"attempts": attempts, "selected": selected})


@pytest.mark.parametrize("failure", [None, "diagnose", "optimize", "filter"])
def test_round_barriers_multiple_parents_partial_failure_and_replay(failure):
    runtime = Runtime(failure)
    result = Orchestrator().round(runtime, 0, [], normalize_config({}))
    expected = ["select", "rollout", "train-score", "diagnose", "optimize", "filter"]
    if failure == "diagnose":
        expected.insert(4, "diagnose")
    if failure != "diagnose":
        expected.append("score")
    assert runtime.calls[: len(expected)] == expected
    assert runtime.calls[-1] == "commit"
    assert runtime.calls.count("diagnose") == (2 if failure == "diagnose" else 1)
    before = list(runtime.calls)
    assert Orchestrator().round(runtime, 0, [], normalize_config({})) == result
    assert runtime.calls == before


def test_missing_parent_feedback_prevents_partial_joint_diagnosis():
    runtime = Runtime("rollout")
    Orchestrator().round(runtime, 0, [], normalize_config({}))
    assert "diagnose" not in runtime.calls and "score" not in runtime.calls
    assert all(runtime.ends[f"attempt-0-branch-{i}"] == "failed" for i in range(4))


def test_one_repair_receives_error_and_original_delivery_then_distributes(monkeypatch):
    runtime = Runtime("diagnose")
    original = runtime.call
    attempts = []

    def call(stage, **kw):
        if stage == "diagnose":
            attempts.append(kw["key"])
            if len(attempts) == 2:
                repair = kw["stage_input"]["ctx"].inputs["diagnosis_repair"]
                assert "invalid joint delivery" in repair["validation_error"]
                assert repair["previous_delivery"] == "invalid joint JSON"
                runtime.fail_stage = None
        return original(stage, **kw)

    monkeypatch.setattr(runtime, "call", call)
    Orchestrator().round(runtime, 0, [], normalize_config({}))
    assert len(attempts) == 2 and attempts[1].endswith("diagnosis-repair-1:diagnose")
    for i in range(4):
        assert runtime.records[f"attempt-0-branch-{i}:diagnosis-source"]["call_key"] == attempts[1]


def test_diagnosis_execution_timeout_does_not_trigger_repair(monkeypatch):
    from corsi.kernel.execution.supervisor import ExecutionFailed

    runtime = Runtime("diagnose")
    original = runtime.call

    def call(stage, **kw):
        if stage == "diagnose":
            runtime.calls.append(stage)
            raise ExecutionFailed(dict(status="timeout", reason="backend timeout"))
        return original(stage, **kw)

    monkeypatch.setattr(runtime, "call", call)
    Orchestrator().round(runtime, 0, [], normalize_config({}))
    assert runtime.calls.count("diagnose") == 1
    assert "round-0:diagnosis-repair-feedback" not in runtime.records


def test_public_train_task_ids_can_differ_from_validation(monkeypatch):
    runtime = Runtime()
    original = runtime.evaluate_many

    def evaluate(requests, **kw):
        results = original(requests, **kw)
        if requests[0]["split"] == "train":
            for value in results:
                for item in value["items"]:
                    item["task_id"] += "::train"
                for item in value["conditions"]["tasks"]:
                    item[0] += "::train"
        return results

    monkeypatch.setattr(runtime, "evaluate_many", evaluate)
    assert Orchestrator().round(runtime, 0, [], normalize_config({}))["selected"].startswith("c-")


def test_joint_round_recovery_keeps_original_selection_scores(monkeypatch):
    runtime = Runtime()
    original_map = runtime.map

    def interrupt(stage, **kw):
        if stage == "optimize":
            raise OSError("interrupted after joint diagnosis")
        return original_map(stage, **kw)

    monkeypatch.setattr(runtime, "map", interrupt)
    with pytest.raises(OSError):
        Orchestrator().round(runtime, 0, [], normalize_config({}))
    original_call = runtime.call

    def call(stage, **kw):
        if stage == "select":
            assert all(v.val_score == 1 for v in kw["stage_input"]["versions"])
        return original_call(stage, **kw)

    monkeypatch.setattr(runtime, "call", call)
    monkeypatch.setattr(
        runtime, "versions", lambda ids: tuple(VersionSummary(p, 100 if p.startswith("c-") else 99) for p in ids)
    )
    monkeypatch.setattr(runtime, "map", original_map)
    Orchestrator().round(runtime, 0, [], normalize_config({}))


def test_concurrency_validation():
    with pytest.raises(ValueError):
        validate_loop(normalize_config({}), {})
    validate_loop(normalize_config({}), {"concurrency": {"max_operator_calls": 4, "max_active_workers": 4}})
    with pytest.raises(ValueError):
        validate_loop(
            normalize_config({"evaluation_workers": 5}),
            {"concurrency": {"max_operator_calls": 4, "max_active_workers": 4}},
        )
