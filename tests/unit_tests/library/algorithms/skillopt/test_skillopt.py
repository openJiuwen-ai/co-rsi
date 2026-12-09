"""SkillOpt plan boundaries, rejection memory and atomic resource changes."""

import json
from types import SimpleNamespace

import pytest

from corsi.adapters.workers.client import AgentClient
from corsi.contracts.models import DiagnosisReport, FileState, ScopeSpec, ScopeView
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.kernel.recipe import RecipeError, normalize_recipe
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from library.algorithms.skillopt.config import PLAN, edit_budget, normalize_config
from library.algorithms.skillopt.operators.diagnose.skillopt_reflection import SkillOptDiagnose
from library.algorithms.skillopt.operators.optimize.skillopt_update import SkillOptOptimize
from library.common.operators.optimize import skill_patch
from tests.support.liteagent_http import provider
from tests.unit_tests.library.common.operators.resource_responses import Model, edit


def context(replies, records, **inputs):
    return SimpleNamespace(
        model=Model(replies),
        record=lambda k, v: records.setdefault(k, v),
        config=dict(primary_metric="score"),
        inputs=dict(skillopt=normalize_config({}), **inputs),
    )


@pytest.mark.parametrize(
    "config",
    [
        dict(merge_batch_size=1),
        dict(max_steps=False),
        dict(use_meta_skill=1),
        dict(num_epochs=0),
        dict(success_threshold=float("nan")),
    ],
)
def test_invalid_config(config):
    with pytest.raises(ValueError):
        normalize_config(config)


def test_fixed_strict_gate_and_skill_scope(recipe_config, tmp_path, configuration_checks):
    import yaml

    from tests.support.paths import PROJECT

    recipe_config["orchestrator"] = yaml.safe_load((PROJECT / "library/algorithms/skillopt/recipe.yaml").read_text())[
        "orchestrator"
    ]
    with pytest.raises(RecipeError, match="SkillOpt observes"):
        normalize_recipe(recipe_config, base_dir=tmp_path)
    recipe_config["scope"] = dict(editable=["skills/**"], readonly=[], no_access=[])
    resolved = normalize_recipe(recipe_config, base_dir=tmp_path)
    assert resolved.config["orchestrator"]["operators"]["gate"]["config"] == dict(strict=True)
    recipe_config["orchestrator"]["operators"]["gate"] = dict(use="simple_hillclimb_gate")
    with pytest.raises(RecipeError, match="fixed"):
        normalize_recipe(recipe_config, base_dir=tmp_path)


def test_fast_grouping_and_memory_exclude_grader_artifacts():
    report = dict(
        items=[
            dict(
                task_id="train",
                status="graded",
                scores=dict(score=0),
                calls=[dict(stage="grade", result=dict(output="PRIVATE"))],
            )
        ]
    )
    records = {}
    ctx = context(['{"edits":[]}'], records, phase="fast", meta_skill="lesson", step_buffer=[dict(action="reject")])
    diagnosis = SkillOptDiagnose().diagnose(ScopeView("root", {"skills/a.md": b"Rule"}), report, ctx)
    payload = json.loads(ctx.model.requests[0]["messages"][1]["content"])
    assert payload["meta_skill"] == "lesson" and payload["step_buffer"] == [dict(action="reject")]
    assert "PRIVATE" not in json.dumps(ctx.model.requests)
    assert json.loads(diagnosis.summary)["proposals"] == dict(failure=[], success=[])


@pytest.mark.parametrize(
    "edits",
    [
        [edit(op="replace", target="Keep", content="Overwrite")],
        [edit(content="Valid"), edit(op="delete", target="missing")],
        [edit(path="skills/hidden.md", content="outside Scope")],
    ],
)
def test_invalid_fast_patch_writes_nothing(tmp_path, edits):
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "skillopt-test"))
    original = "Rule\n" + skill_patch.START + "\nKeep\n" + skill_patch.END
    root = store.save(build_snapshot({"skills/main.md": FileState(original.encode())}))
    scope = ScopeGuard(ScopeSpec(["skills/main.md"], [], []))
    diagnosis = DiagnosisReport(
        root.snapshot_id, json.dumps(dict(schema=PLAN, phase="fast", proposals=dict(failure=[edits], success=[])))
    )
    records = {}
    with store.edit(root, scope) as candidate:
        SkillOptOptimize().optimize(candidate, diagnosis, context([], records))
        assert candidate.read_bytes("skills/main.md") == original.encode()
    assert "invalid_patch" in records["skillopt-patch"]


def test_experiment_binds_skill_scope_and_shared_method_config():
    from corsi.run.evolution import compile_policy
    from corsi.run.experiment import load_experiment
    from corsi.run.native_methods import completed
    from tests.support.paths import PROJECT

    variants = PROJECT / "examples/searchqa_harness/variants/liteagent-sampled"
    config = load_experiment(variants / "liteagent-searchqa-skillopt.yaml")["config"]
    scope, operators = compile_policy(
        config,
        [],
        dict(skill=["skills/**"], prompt=["prompts/**"]),
        instruction_file="prompts/system.md",
        backend="liteagent",
        explicit_bindings=True,
    )
    assert scope["editable"] == ["skills/**"] and scope["readonly"] == []
    assert operators["diagnose"]["use"] == "skillopt_reflection"
    assert operators["optimize"]["use"] == "skillopt_update"
    assert config["orchestrator"]["config"]["num_epochs"] == 2
    assert completed(dict(reason="stream_finished", selected_version="winner"), config)


def test_merge_and_rank_prioritize_failure_and_apply_bounded_patch(tmp_path):
    records = {}
    config = normalize_config(dict(edit_budget=1, merge_batch_size=2))
    edits = [edit(content="failure fix"), edit(content="success advice")]
    replies = [json.dumps(dict(edits=edits)), '{"selected_indices":[0]}']
    ctx = context(replies, records)
    ctx.inputs["skillopt"] = config
    data = dict(schema=PLAN, phase="fast", meta_skill="Keep grounded edits",
                proposals=dict(failure=[dict(edits=[edits[0]], reasoning="Shared failure pattern")],
                               success=[[edits[1]]]))
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "skillopt-test"))
    root = store.save(build_snapshot({"skills/main.md": FileState(b"Rule")}))
    with store.edit(root, ScopeGuard(ScopeSpec(["skills/**"], [], []))) as candidate:
        SkillOptOptimize().optimize(candidate, DiagnosisReport(root.snapshot_id, json.dumps(data)), ctx)
        assert b"failure fix" in candidate.read_bytes("skills/main.md")
        assert b"success advice" not in candidate.read_bytes("skills/main.md")
    merge = json.loads(ctx.model.requests[0]["messages"][1]["content"])
    assert merge["kind"] == "failure_first"
    assert merge["patches"][0]["reasoning"] == "Shared failure pattern"
    assert records["skillopt-patch"]["edits"][0]["content"] == "failure fix"
    assert all(json.loads(row["messages"][1]["content"])["meta_skill"] == "Keep grounded edits"
               for row in ctx.model.requests)


@pytest.mark.parametrize("slow,meta,count", [(True, False, 1), (False, True, 1), (False, False, 0)])
def test_slow_and_meta_switches_are_independent(slow, meta, count):
    records = {}
    replies = [json.dumps(dict(meta_skill_content="optimizer memory"))] if meta else []
    replies += [json.dumps(dict(guidance={"skills/main.md": "long-term rule"}))] if slow else []
    ctx = context(replies, records, phase="slow", previous_files={"skills/main.md": "before"}, comparison=[])
    ctx.inputs["skillopt"] = normalize_config(dict(use_slow_update=slow, use_meta_skill=meta))
    diagnosis = SkillOptDiagnose().diagnose(ScopeView("root", {"skills/main.md": b"after"}), {}, ctx)
    assert len(ctx.model.requests) == count
    data = json.loads(diagnosis.summary)
    assert ("guidance" in data) == slow
    assert data["meta_skill"] == ("optimizer memory" if meta else "")


def test_worker_failure_is_not_misreported_as_invalid_patch():
    class BrokenWorker:
        async def invoke(self, **request):
            raise ValueError("Worker unavailable")

    ctx = context([], {}, phase="fast")
    ctx.model = BrokenWorker()
    report = dict(items=[dict(task_id="train", status="graded", scores=dict(score=0))])
    with pytest.raises(ValueError, match="Worker unavailable"):
        SkillOptDiagnose().diagnose(ScopeView("root", {"skills/main.md": b"Rule"}), report, ctx)


def test_budget_stop_after_committed_gate_keeps_promoted_version(monkeypatch):
    from corsi.substrate.metering.llm_meter import BudgetExhausted
    from library.algorithms.skillopt import orchestrator

    class Runtime:
        tasks = [SimpleNamespace(task_id="train", split="train")]

        def view(self, snapshot):
            return ScopeView(snapshot, {"skills/main.md": b"Rule"})

        def evaluate(self, *args):
            return dict(complete=True)

        def import_round(self, method):
            return 0, None

        def rounds(self, *args):
            return iter([0])

        def stop_reason(self):
            return "budget_exhausted"

        def started(self, attempt):
            return True

        def start(self, *args, **kwargs):
            pass

        def load_record(self, key):
            if key.endswith(":decision-state"):
                return dict(current="promoted-before-stop", best="promoted-before-stop", validation="candidate-val",
                            best_validation="candidate-val")
            return None

        def version_state(self):
            return dict(population=["root", "promoted-before-stop"])

        def promote(self, snapshot, **kwargs):
            assert snapshot == "promoted-before-stop"

        def finish_selected(self, reason, versions, selected):
            return selected

    def stopped_update(*args, **kwargs):
        raise BudgetExhausted("budget_exhausted")

    monkeypatch.setattr(orchestrator, "_update", stopped_update)
    result = orchestrator.Orchestrator().run(SimpleNamespace(
        runtime=Runtime(), config=normalize_config({}), root="root"))
    assert result == "promoted-before-stop"


def test_slow_guidance_preserves_original_body_bytes(tmp_path):
    original = b"Rule with a Markdown line break.  \n\n"
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "skillopt-test"))
    root = store.save(build_snapshot({"skills/main.md": FileState(original)}))
    diagnosis = DiagnosisReport(root.snapshot_id, json.dumps(dict(
        schema=PLAN, phase="slow", guidance={"skills/main.md": "Long-term guidance"})))
    with store.edit(root, ScopeGuard(ScopeSpec(["skills/**"], [], []))) as candidate:
        SkillOptOptimize().optimize(candidate, diagnosis, context([], {}))
        changed = candidate.read_bytes("skills/main.md")
    assert changed.startswith(original)
    assert skill_patch.section(changed.decode()) == (
        skill_patch.START + "\nLong-term guidance\n" + skill_patch.END)


@pytest.mark.parametrize("mode,expected", [
    ("constant", [4, 4, 4, 4]), ("linear", [4, 3, 2, 2]),
    ("cosine", [4, 3, 2, 2]), ("autonomous", [999, 999, 999, 999]),
])
def test_upstream_one_indexed_edit_schedule(mode, expected):
    config = normalize_config(dict(lr_scheduler=mode))
    assert [edit_budget(config, step, 4) for step in range(1, 5)] == expected
    assert edit_budget(config, 1, 1) == (999 if mode == "autonomous" else 4)


def test_reflection_separates_sources_before_minibatching_and_keeps_feedback():
    rows = [dict(task_id=str(i), status="graded", scores=dict(score=i % 2),
                 public_feedback=dict(reference_answers=["TRAIN REFERENCE"])) for i in range(6)]
    ctx = context(['{"edits":[]}'] * 2, {}, phase="fast", batch_seed=1043)
    ctx.inputs["skillopt"] = normalize_config(dict(reflection_minibatch_size=3))
    SkillOptDiagnose().diagnose(ScopeView("root", {"skills/a.md": b"Rule"}), dict(items=rows), ctx)
    payloads = [json.loads(row["messages"][1]["content"]) for row in ctx.model.requests]
    assert len(payloads) == 2  # splitting mixed groups first would make four calls
    assert {row["scores"]["score"] for row in json.loads(payloads[0]["evidence"])} == {0}
    assert {row["scores"]["score"] for row in json.loads(payloads[1]["evidence"])} == {1}
    assert "TRAIN REFERENCE" in payloads[0]["evidence"]
    assert "COMMON failure patterns" in ctx.model.requests[0]["messages"][0]["content"]


def test_meta_generation_receives_previous_optimizer_memory():
    ctx = context(['{"meta_skill_content":"revised"}'], {}, phase="slow", meta_skill="prior lesson",
                  previous_files={"skills/a.md": "before"}, comparison=[])
    ctx.inputs["skillopt"] = normalize_config(dict(use_slow_update=False))
    SkillOptDiagnose().diagnose(ScopeView("root", {"skills/a.md": b"Rule"}), {}, ctx)
    assert json.loads(ctx.model.requests[0]["messages"][1]["content"])["previous_meta_skill"] == "prior lesson"


def test_reflection_keeps_patch_reasoning_for_hierarchical_merge():
    reply = json.dumps(dict(patch=dict(reasoning="A recurring evidence-matching error",
                                      edits=[edit(content="Check all constraints")]),
                            failure_summary=[dict(failure_type="evidence", count=1, description="Missed constraint")]))
    ctx = context([reply], {}, phase="fast")
    report = dict(items=[dict(task_id="train", status="graded", scores=dict(score=0))])
    diagnosis = SkillOptDiagnose().diagnose(ScopeView("root", {"skills/main.md": b"Rule"}), report, ctx)
    data = json.loads(diagnosis.summary)
    assert data["proposals"]["failure"][0]["reasoning"] == "A recurring evidence-matching error"
    assert data["failure_summary"][0]["failure_type"] == "evidence"


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("missing_usage", "Missing provider usage"),
        ("content_filter", "Model generation did not complete: content_filter"),
    ],
)
def test_reflection_rejects_failed_liteagent_receipt(tmp_path, monkeypatch, fault, reason):
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "test"))
    root = store.save(build_snapshot({"skills/main.md": FileState(b"Initial")}))
    parent = store.view(root, ScopeGuard(ScopeSpec(["skills/**"])))
    train = dict(
        split="train",
        snapshot_id=root.snapshot_id,
        items=[dict(task_id="train-0", status="graded", scores={"correct": 0})],
    )
    records = {}
    # A valid patch makes the usage policy the only reason to reject this reply.
    patch = json.dumps(dict(edits=[edit()]))

    def transform(response):
        (choice,) = response["choices"]
        if fault == "missing_usage":
            response.pop("usage")
            choice["message"]["content"] = patch
        else:
            choice.update(finish_reason="content_filter", message={"role": "assistant", "content": None})

    with provider(transform=transform) as (llm, requests):
        monkeypatch.setenv("OPENAI_API_KEY", llm["api_key"])
        monkeypatch.setenv("OPENAI_BASE_URL", llm["base_url"])
        monkeypatch.setenv("WORKER_MODEL_NAME", "worker-test")
        client = AgentClient(
            model_env="WORKER_MODEL_NAME",
            model_api="chat_completions",
            max_turns=1,
            llm_max_retries=1,
        )
        ctx = context([], records, phase="fast")
        ctx.config["primary_metric"] = "correct"
        ctx.model = client
        with pytest.raises(InvalidOperatorOutput, match=reason):
            SkillOptDiagnose().diagnose(parent, train, ctx)
    (request,) = requests
    assert request["model"] == "worker-test" and not request.get("tools")
    (receipt,) = [record for record in records.values() if "agent_usage" in record]
    assert receipt["agent_usage"]["call_count"] == 1
    assert not receipt["agent_usage"]["complete"]
    (worker_record,) = receipt["records"]
    (call,) = worker_record["raw_usage"]["model_calls"]
    assert call["status_code"] == 200 and call["error"] == reason
    assert call["finish_reason"] == ("stop" if fault == "missing_usage" else fault)
    (failure,) = [record for key, record in records.items() if key.endswith("-error")]
    assert failure["kind"] == "InvalidOperatorOutput"
