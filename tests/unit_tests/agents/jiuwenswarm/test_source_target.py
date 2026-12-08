# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source registration, archive integrity, publication and candidate isolation."""

import asyncio
import hashlib
import io
import json
import os
import tarfile

import pytest

from corsi.agents.jiuwenswarm.source import CORE_FILE, IO_FILE, build, validate_candidate
from corsi.agents.registry import harness


def _local_hotpotqa(tmp_path, value):
    root = tmp_path / "hotpotqa"
    root.mkdir()
    for split, count in value["benchmark"]["config"]["counts"].items():
        rows = [
            dict(
                id=f"{split}-{i}",
                question=f"What is {split} record {i}?",
                answer="answer",
                context=[["Fixture", ["Supporting context."]]],
            )
            for i in range(count)
        ]
        (root / f"{split}.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows),
            encoding="utf-8",
        )


@pytest.fixture
def fixed_layout_experiment(tmp_path, monkeypatch):
    from corsi.agents.jiuwenswarm import source

    monkeypatch.setattr(source, "load_environment", lambda _: dict(files_sha256="baseline"))
    counts = dict(train=2, val=1, test=1)
    value = dict(
        schema_version=3,
        name="fixed-layout-ahe",
        benchmark=dict(
            use="hotpotqa",
            config=dict(
                source="local",
                seed=42,
                counts=counts,
                splits={split: f"hotpotqa/{split}.jsonl" for split in counts},
            ),
        ),
        agent=dict(
            backend="jiuwenswarm-source",
            target=dict(
                source_layout=source.BEHAVIOR_LAYOUT,
                source_environment=str(tmp_path),
                container_image="fixture:jiuwen",
                model_only_network=True,
                trusted_model_gateway=True,
            ),
            worker=dict(execution="process", max_turns=1),
        ),
        loop=dict(max_attempts=2, max_retries=0, run_seed=42),
        evaluation=dict(repetitions=1),
        orchestrator=dict(
            use="ahe",
            config=dict(max_steps=2),
            operators=dict(
                rollout=dict(
                    module="library.common.operators.rollout.epoch_batch",
                    name="EpochBatchSampler",
                    config=dict(batch_size=2, num_epochs=2, seed=42),
                ),
                diagnose=dict(use="ahe_debugger"),
                optimize=dict(
                    use="ahe_liteagent_mutator",
                    config=dict(
                        optimization_object=dict(kind="harness"),
                        objective="Improve task solving.",
                    ),
                ),
                filter=dict(use="ahe_manifest_filter"),
            ),
        ),
        system_prompt="",
        evolution=dict(
            strategy="ahe",
            editable_components=["code", "prompt", "skill"],
            readonly_components=[],
            modules=dict(
                process_cli=[CORE_FILE, IO_FILE],
                instructions=["prompts/system.md"],
                skills=["skills/**"],
            ),
        ),
    )
    _local_hotpotqa(tmp_path, value)
    return value


def test_source_registration_has_target_only_and_declared_code_scope():
    from adapters.targets.harness.jiuwenswarm import run_source_in_workspace
    from corsi.agents.components import backend_rules
    from corsi.agents.registry import resolve

    selected = harness("jiuwenswarm-source")
    assert selected.worker is None and selected.artifact_mounts
    assert resolve(selected.workspace_entry) is run_source_in_workspace
    assert backend_rules(selected) == dict(backend_rules(harness("jiuwenswarm")), code=["jiuwenswarm/**"])
    assert not selected.external


def test_source_candidate_rejects_extra_files_and_empty_code(tmp_path):
    from types import SimpleNamespace

    from corsi.agents.jiuwenswarm import materialize_benchmark
    from corsi.agents.jiuwenswarm.source import validate_container_resources

    validate_candidate({CORE_FILE: SimpleNamespace(content=b"print('candidate')")}, {})
    for files in (
        {CORE_FILE: SimpleNamespace(content=b" ")},
        {CORE_FILE: SimpleNamespace(content=b"ok"), "outside.py": b"bad"},
    ):
        with pytest.raises(ValueError):
            validate_candidate(files, {})
    legacy = materialize_benchmark(tmp_path / "legacy")
    validate_container_resources(legacy)
    resources = materialize_benchmark(tmp_path / "resources", profile="resources")
    validate_container_resources(resources)
    with pytest.raises(ValueError, match="tool"):
        validate_container_resources(resources, prompt_profile="qa_text_v1")


def test_source_configuration_freezes_image_and_environment(tmp_path, monkeypatch):
    from corsi.adapters.shared.harness_options import native_options, normalize_native
    from corsi.agents.jiuwenswarm import source

    monkeypatch.setattr(source, "load_environment", lambda _: dict(files_sha256="fixed-baseline"))
    config = dict(
        backend="jiuwenswarm-source",
        source_environment=str(tmp_path),
        container_image="fixture:jiuwen",
        model_only_network=True,
        trusted_model_gateway=True,
    )
    frozen = normalize_native(config, tmp_path)
    assert frozen["source_build_identity"]["task_image"] == "fixture:jiuwen"
    assert normalize_native(frozen, tmp_path) == frozen
    from corsi.agents.jiuwenswarm import (
        baseline_runtime_identity,
        pre_codecheck_runtime_identity,
        pre_relocation_runtime_identity,
        pre_rename_runtime_identity,
        pre_repository_patch_runtime_identity,
        pre_ruff_runtime_identity,
        pre_workspace_runtime_identity,
        previous_workspace_runtime_identity,
        workspace_smoke_runtime_identity,
    )
    from corsi.agents.jiuwenswarm.runner import JiuwenSwarmSourceAdapter
    from tests.unit_tests.agents.jiuwenswarm.broker_payload import llm

    assert frozen["runtime_identity"]["runtime_version"] == "2"
    assert "runtime_files" not in frozen["runtime_identity"]
    previous = pre_codecheck_runtime_identity()
    assert previous != frozen["runtime_identity"]
    pre_relocation = pre_relocation_runtime_identity()
    frozen_record = json.dumps(pre_relocation, sort_keys=True) + "\n"
    assert hashlib.sha256(frozen_record.encode()).hexdigest() == (
        "f881754b7589d8d260a2d45d535e24fc53d8afb6bf291b7ff3a1d64b134ef139"
    )
    pre_ruff = pre_ruff_runtime_identity()
    pre_repository_patch = pre_repository_patch_runtime_identity()
    checked_releases = (
        (pre_ruff, "e2ed52d29a4f3fa3fc16d04273aba6117c7ec2b8aad786946c5a2f418f94ee6c"),
        (pre_repository_patch, "e27002c297afed5518b9ecf5bdc6281cdd5aeb513f7c146fd07ebea2ed3a5bd2"),
        (pre_workspace_runtime_identity(), "600e34cebe177654ae788bc064d43559e894c44e948ea18b17a31748345a6427"),
        (previous_workspace_runtime_identity(), "61e4ef3a3999e07d6eb0526d79cfece9942196211cb46f3faf05d66e3b341bd2"),
        (workspace_smoke_runtime_identity(), "136c99ca100cefd18370a00e879f42b415abe3d5374fd1d3091293974a18af78"),
    )
    for identity, digest in checked_releases:
        frozen_record = json.dumps(identity, sort_keys=True) + "\n"
        assert hashlib.sha256(frozen_record.encode()).hexdigest() == digest
        assert identity != frozen["runtime_identity"]
    legacy = (
        source.legacy_runtime_identity(),
        source.project_runtime_identity(),
        baseline_runtime_identity(),
        pre_rename_runtime_identity(),
    )
    for identity in legacy:
        assert "runtime/entry.py" in identity["runtime_files"]
    archives = (*legacy, previous, pre_relocation, *(identity for identity, _ in checked_releases))
    for identity in archives:
        archived = dict(frozen, runtime_identity=identity)
        assert normalize_native(archived, tmp_path) == archived
        archived_options = native_options(archived)
        assert archived_options["runtime_identity"] == identity
        assert JiuwenSwarmSourceAdapter(llm(), **archived_options).runtime_identity == identity
    drifted = pre_repository_patch_runtime_identity()
    drifted["runtime_files"]["runner.py"] = "0" * 64
    with pytest.raises(ValueError, match="Frozen JiuwenSwarm runtime identity changed"):
        normalize_native(dict(frozen, runtime_identity=drifted), tmp_path)
    with pytest.raises(ValueError, match="Frozen JiuwenSwarm runtime identity changed"):
        JiuwenSwarmSourceAdapter(llm(), **dict(native_options(frozen), runtime_identity=drifted))
    options = native_options(frozen)
    assert options["source_build_identity"] == frozen["source_build_identity"]
    assert "source_dir" not in options and "python_executable" not in options
    multi = normalize_native(dict(config, source_layout="process-cli"), tmp_path)
    assert multi["source_build_identity"]["source_layout"] == "process-cli"
    assert normalize_native(multi, tmp_path) == multi
    joint = normalize_native(dict(config, source_resources="joint"), tmp_path)
    assert joint["prompt_profile"] == "qa_skill_v1"
    assert normalize_native(joint, tmp_path) == joint
    assert native_options(joint)["source_resources"] == "joint"
    frozen["container_image"] = "fixture:changed"
    with pytest.raises(ValueError, match="Frozen jiuwenswarm-source build identity"):
        normalize_native(frozen, tmp_path)


@pytest.mark.parametrize("profile", ["qa_text_v1", "qa_skill_v1"])
def test_jiuwen_frozen_prompt_profile_keeps_exact_old_image_receipt(tmp_path, profile):
    from corsi.adapters.shared.harness_options import native_options, normalize_native
    from corsi.agents.jiuwenswarm import pre_repository_patch_runtime_identity
    from corsi.agents.jiuwenswarm.runner import JiuwenSwarmAdapter
    from corsi.agents.jiuwenswarm.runtime.profile import profile_file_names, prompt_profile_identity
    from tests.unit_tests.agents.jiuwenswarm.broker_payload import llm

    identity = pre_repository_patch_runtime_identity()
    archived = dict(
        profile=profile,
        profile_version="1",
        runtime_files={name: identity["runtime_files"][f"runtime/{name}"] for name in profile_file_names(profile)},
    )
    config = dict(
        backend="jiuwenswarm",
        container_image="fixture:old-jiuwen",
        model_only_network=True,
        trusted_model_gateway=True,
        runtime_identity=identity,
        prompt_profile=profile,
        prompt_profile_identity=archived,
    )
    frozen = normalize_native(config, tmp_path)
    assert frozen["prompt_profile_identity"] == archived
    assert JiuwenSwarmAdapter(llm(), **native_options(frozen)).profile_identity == archived

    drifted = json.loads(json.dumps(archived))
    drifted["runtime_files"]["profile.py"] = "0" * 64
    with pytest.raises(ValueError, match="prompt profile runtime identity changed"):
        normalize_native(dict(config, prompt_profile_identity=drifted), tmp_path)
    current = normalize_native(
        {key: value for key, value in config.items() if key not in ("runtime_identity", "prompt_profile_identity")},
        tmp_path,
    )
    expected = prompt_profile_identity(profile)
    assert current["prompt_profile_identity"] == expected == dict(profile=profile, profile_version="2")
    with pytest.raises(ValueError, match="prompt profile runtime identity changed"):
        normalize_native(dict(current, prompt_profile_identity=archived), tmp_path)


@pytest.mark.parametrize(
    "identity_factory",
    [
        "pre_repository_patch_runtime_identity",
        "pre_workspace_runtime_identity",
        "previous_workspace_runtime_identity",
        "workspace_smoke_runtime_identity",
    ],
)
def test_jiuwen_source_image_preflight_requires_matching_runtime_release(monkeypatch, identity_factory):
    from adapters.targets.harness import jiuwenswarm as target
    from corsi.agents import jiuwenswarm

    archived = getattr(jiuwenswarm, identity_factory)()
    payload = dict(
        backend="jiuwenswarm-source",
        config=dict(
            api_key="task-local-placeholder",
            base_url="http://model-egress:8080/v1",
            model_name="fixture",
            max_tokens=120,
        ),
        max_turns=1,
        max_calls=1,
        deadline=10,
        timeout=3,
        enable_file_tools=False,
        upstream_stream=False,
        source_artifact={},
        runtime_identity=archived,
    )
    monkeypatch.setattr(target, "time", lambda: 0)
    monkeypatch.setattr(target, "checked_environment", lambda deadline: {"deadline": deadline})

    with pytest.raises(ValueError, match="runtime identity differs from its controller"):
        target.preflight(payload, source_build=True)
    monkeypatch.setattr(jiuwenswarm, "release_identity", lambda: archived)
    assert target.preflight(payload, source_build=True) == (payload["config"], {"deadline": 3}, 3)

    drifted = dict(archived, dependency_lock="0" * 64)
    with pytest.raises(ValueError, match="runtime identity differs from its controller"):
        target.preflight(dict(payload, runtime_identity=drifted), source_build=True)


@pytest.mark.parametrize(
    ("error", "closed", "ready", "settled_event"),
    [
        (None, True, True, None),
        (None, False, False, None),
        ({"code": "TURN_LIMIT_EXCEEDED"}, True, True, ("swebench_stop", "turn_limit")),
        ({"code": "TURN_LIMIT_EXCEEDED"}, False, False, None),
        (
            {"code": "RUNTIME_ERROR", "message": "Agent tool allowlist denied: bash"},
            True,
            True,
            ("swebench_stop", "tool_denied"),
        ),
        (
            {"code": "RUNTIME_ERROR", "message": "APIError: Incomplete model response"},
            True,
            True,
            ("jiuwen_workspace_settled", "pending_gateway_stop"),
        ),
        ({"code": "RUNTIME_ERROR", "message": "Unexpected process output"}, True, False, None),
    ],
)
def test_source_workspace_reports_settlement_separately_from_native_error(
    tmp_path,
    monkeypatch,
    error,
    closed,
    ready,
    settled_event,
):
    from adapters.targets.harness import jiuwenswarm as target

    options = {"prompt_profile": "qa_text_v1"}
    source, working = tmp_path / "source", tmp_path / "checkout"
    checked = object()
    monkeypatch.setattr(target, "preflight", lambda payload, *, source_build: checked)
    native_error = json.dumps(error) if error is not None else None
    lifecycle = {
        "type": "process_lifecycle",
        "lifecycle": {
            "process_exited": True,
            "scope_closed": closed,
            "cleanup_error": None,
        },
    }

    def execute(payload, question, candidate, checkout, private, preflight, **settings):
        assert (payload, question, candidate, checkout, private, preflight) == (
            options,
            "answer",
            source,
            working,
            tmp_path,
            checked,
        )
        assert settings == dict(
            source_build=True,
            allowed_tools=None,
            compact_observations=True,
            runs_root=tmp_path / "runs",
        )
        return dict(output="42", steps=[lifecycle], usage={}, error=native_error)

    monkeypatch.setattr(target, "execute", execute)
    result = target.run_source_in_workspace(options, "answer", source, working, tmp_path)
    assert result["error"] == native_error
    assert result["ready_for_result"] is ready
    assert result.get("settled_error", False) is bool(settled_event and settled_event[0] == "swebench_stop")
    steps = [lifecycle]
    if settled_event:
        steps.append(dict(type=settled_event[0], reason=settled_event[1]))
    assert result["steps"] == steps


def test_public_joint_experiment_freezes_profile_and_combined_scope(tmp_path, monkeypatch):
    import yaml

    from corsi.agents.jiuwenswarm import source
    from corsi.run.experiment import plan_experiment
    from tests.support.paths import PROJECT

    monkeypatch.setattr(source, "load_environment", lambda _: dict(files_sha256="baseline"))
    value = yaml.safe_load((PROJECT / "examples/hello_world/jiuwenswarm.yaml").read_bytes())
    value["agent"].pop("environment")
    value["agent"].update(backend="jiuwenswarm-source", resources="joint")
    value["agent"]["target"]["source_environment"] = str(tmp_path)
    value["system_prompt"] = ""
    path = tmp_path / "joint.yaml"
    path.write_text(yaml.safe_dump(value))
    plan = plan_experiment(path, tmp_path / "prepared")
    target = plan["recipe"]["target"]["adapter"]["config"]
    assert target["source_resources"] == "joint"
    assert target["prompt_profile"] == "qa_skill_v1"
    from corsi.run.harness import resource_declaration

    assert resource_declaration(harness("jiuwenswarm-source"), profile="joint")["skill"] == ["skills/**"]


def test_fixed_layout_ahe_compiles_combined_editable_scope(tmp_path, fixed_layout_experiment):
    import yaml

    from corsi.contracts.models import ScopeSpec
    from corsi.run.experiment import plan_experiment
    from corsi.substrate.storage.scope_guard import ScopeGuard

    value = fixed_layout_experiment
    assert "resources" not in value["agent"]
    path = tmp_path / "ahe.yaml"
    path.write_text(yaml.safe_dump(value))
    plan = plan_experiment(path, tmp_path / "prepared")
    frozen_target = plan["recipe"]["target"]["adapter"]["config"]
    assert frozen_target["source_resources"] == "joint"
    assert frozen_target["prompt_profile"] == "qa_skill_v1"
    assert "resources" not in plan["resolved"]["config"]["agent"]
    scope = plan["recipe"]["scope"]
    guard = ScopeGuard(ScopeSpec(scope["editable"], scope["readonly"], scope["no_access"]))
    for resource in (CORE_FILE, IO_FILE, "prompts/system.md", "skills/new_skill/SKILL.md"):
        assert guard.resolve(resource) == "editable"
    assert guard.resolve("agent.yaml") != "editable"
    assert guard.resolve("sources/jiuwenswarm/elsewhere.py") != "editable"
    from corsi.run.experiment_scope import query_experiment_scope

    assert query_experiment_scope(value, {})["selection"]["scope"] == scope

    # A new experiment can select source-only modules without inheriting the
    # previously derived loading mode; the already frozen Recipe stays joint.
    from copy import deepcopy

    from corsi.adapters.shared.harness_options import normalize_native

    next_value = deepcopy(plan["resolved"]["config"])
    next_value["evolution"].update(
        modules={"process_cli": [CORE_FILE, IO_FILE]}, editable_components=["code"], readonly_components=[]
    )
    path.write_text(yaml.safe_dump(next_value))
    next_plan = plan_experiment(path, tmp_path / "next")
    next_target = next_plan["recipe"]["target"]["adapter"]["config"]
    assert "source_resources" not in next_target
    assert "prompt_profile" not in next_target
    assert normalize_native(frozen_target, tmp_path)["source_resources"] == "joint"

    # Every configured AHE step needs a full Train rollout, even though AHE
    # reuses the preceding evaluation instead of executing the parent twice.
    from types import SimpleNamespace

    from library.common.operators.rollout.epoch_batch import EpochBatchSampler

    rollout = plan["recipe"]["orchestrator"]["operators"]["rollout"]["config"]
    sampler = EpochBatchSampler(**rollout)
    tasks = [SimpleNamespace(task_id=str(index)) for index in range(value["benchmark"]["config"]["counts"]["train"])]
    for step in range(value["orchestrator"]["config"]["max_steps"]):
        sampled = sampler.plan_rollout(
            None,
            tasks,
            (),
            SimpleNamespace(call_id=f"attempt-{step}", config={}),
        )
        assert set(sampled.task_ids) == {task.task_id for task in tasks}


@pytest.mark.parametrize("selected", ["source", "prompt", "skill", "readonly"])
def test_modules_infer_staging_without_changing_frozen_native_defaults(tmp_path, fixed_layout_experiment, selected):
    import yaml

    from corsi.adapters.shared.harness_options import normalize_native
    from corsi.run.experiment import plan_experiment

    value = fixed_layout_experiment
    path = {"source": CORE_FILE, "prompt": "prompts/system.md", "skill": "skills/**", "readonly": CORE_FILE}[selected]
    category = {"source": "code", "prompt": "prompt", "skill": "skill", "readonly": "code"}[selected]
    value["evolution"].update(
        modules={"selected": [path]},
        editable_components=[category],
        readonly_components=["prompt"] if selected == "readonly" else [],
    )
    config_path = tmp_path / "inferred.yaml"
    config_path.write_text(yaml.safe_dump(value))
    plan = plan_experiment(config_path, tmp_path / "prepared")
    frozen = plan["recipe"]["target"]["adapter"]["config"]
    if selected == "source":
        assert "source_resources" not in frozen
        assert "resources" not in plan["resolved"]["config"]["agent"]
    else:
        assert frozen["source_resources"] == "joint"
        assert frozen["prompt_profile"] == "qa_skill_v1"
    # Native Recipe options retain their frozen choice without a policy input.
    assert normalize_native(frozen, tmp_path).get("source_resources", "text") == (
        "text" if selected == "source" else "joint"
    )


def test_behavior_layout_freezes_sources_and_modules_only_change_write_scope(
    tmp_path, monkeypatch, fixed_layout_experiment
):
    import yaml

    from corsi.adapters.shared.harness_options import normalize_native
    from corsi.agents.jiuwenswarm import source
    from corsi.run.experiment import ExperimentError, plan_experiment

    value = fixed_layout_experiment
    paths = source.declared_behavior_sources()
    behavior_file = paths[2]
    value["evolution"]["modules"]["behavior"] = [behavior_file]
    config = tmp_path / "behavior.yaml"
    config.write_text(yaml.safe_dump(value))
    recipe = plan_experiment(config, tmp_path / "first")["recipe"]
    frozen = recipe["target"]["adapter"]["config"]
    assert source.source_paths(frozen["source_build_identity"]) == paths
    assert behavior_file in recipe["scope"]["editable"]
    assert set(paths[3:]) <= set(recipe["scope"]["readonly"])

    del value["evolution"]["modules"]["behavior"]
    config.write_text(yaml.safe_dump(value))
    narrower = plan_experiment(config, tmp_path / "second")["recipe"]
    assert narrower["target"]["adapter"]["config"] == frozen
    assert behavior_file in narrower["scope"]["readonly"]
    assert behavior_file not in narrower["scope"]["editable"]
    future_file = "sources/jiuwenswarm/jiuwenswarm/extra_behavior.py"
    value["evolution"]["modules"]["outside"] = [future_file]
    config.write_text(yaml.safe_dump(value))
    with pytest.raises(ExperimentError, match="outside editable components"):
        plan_experiment(config, tmp_path / "outside")

    monkeypatch.setattr(source, "declared_behavior_sources", lambda: (*paths, future_file))
    restored = normalize_native(frozen, tmp_path)["source_build_identity"]
    assert source.source_paths(restored) == paths
    assert restored == frozen["source_build_identity"]


def test_explicit_source_only_profile_does_not_silently_switch(tmp_path, fixed_layout_experiment):
    import yaml

    from corsi.run.experiment import ExperimentError, plan_experiment

    value = fixed_layout_experiment
    value["agent"].update(resources="text")
    path = tmp_path / "explicit.yaml"
    path.write_text(yaml.safe_dump(value))
    with pytest.raises((ExperimentError, ValueError)):
        plan_experiment(path, tmp_path / "prepared")


@pytest.mark.parametrize("in_workspace", [False, True])
def test_public_source_adapter_uses_each_selected_snapshot(tmp_path, monkeypatch, in_workspace):
    from corsi.adapters.targets.harness import source as bridge
    from corsi.agents.jiuwenswarm.runner import JiuwenSwarmSourceAdapter
    from corsi.substrate.metering.external_usage import UsageStats
    from tests.unit_tests.agents.jiuwenswarm.broker_payload import llm

    observed = []
    workspace = {"base_commit": "a" * 40, "artifact": {"key": "b" * 64, "sha256": "c" * 64}}
    context = dict(execution_id="selected")
    if in_workspace:
        context["repository_workspace"] = workspace

    async def package(directory, identity, content, timeout):
        observed.append(content)
        return dict(key=hashlib.sha256(content).hexdigest(), sha256="a" * 64)

    async def run_task(adapter, peripherals, question, context, *, source_artifact, remaining_timeout):
        assert (peripherals / "prompts/system.md").read_bytes() == observed[-1]
        assert source_artifact["key"] == hashlib.sha256(observed[-1]).hexdigest()
        assert context["execution_id"] == "selected" and remaining_timeout > 0
        assert context.get("repository_workspace") == (workspace if in_workspace else None)
        return "42", [], UsageStats(), None

    monkeypatch.setattr(JiuwenSwarmSourceAdapter, "candidate_artifact", staticmethod(package))
    monkeypatch.setattr(bridge, "run_task", run_task)
    adapter = JiuwenSwarmSourceAdapter(
        llm(),
        source_environment=str(tmp_path),
        source_build_identity=dict(task_image="fixture:jiuwen"),
        container_image="fixture:jiuwen",
        model_only_network=True,
        trusted_model_gateway=True,
    )
    candidate = tmp_path / "snapshot"
    entry = candidate / CORE_FILE
    entry.parent.mkdir(parents=True)
    prompt = candidate / "prompts/system.md"
    prompt.parent.mkdir()
    for content in (b"baseline", b"candidate", b"baseline"):
        entry.write_bytes(content)
        prompt.write_bytes(content)
        assert adapter.run_task(candidate, "answer", tmp_path, ctx=context)[0] == "42"
    assert observed == [b"baseline", b"candidate", b"baseline"]


@pytest.mark.parametrize("member", ["expected.py", "../outside.py", "extra.py"])
def test_archive_recovery_checks_exact_content_and_members(tmp_path, member):
    archive = tmp_path / "runtime.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        entry = tarfile.TarInfo(member)
        entry.mode = 0o644
        entry.size = 4
        stream.addfile(entry, io.BytesIO(b"code"))
    expected = {"expected.py": dict(sha256=hashlib.sha256(b"code").hexdigest(), executable=False)}
    if member == "expected.py":
        build.verify_archive(archive, expected)
        with pytest.raises(ValueError, match="differs"):
            build.verify_archive(archive, {"expected.py": dict(sha256="changed", executable=False)})
    else:
        with pytest.raises(ValueError, match="member"):
            build.verify_archive(archive, expected)


@pytest.fixture
def source_environment(tmp_path):
    if os.name != "posix":
        pytest.skip("Source publication requires real POSIX flock and permissions")
    tmp_path.chmod(0o700)
    for name in ("upstream", "artifacts", "locks", "artifact-identities"):
        (tmp_path / name).mkdir()
    source = tmp_path / "upstream" / CORE_FILE
    source.parent.mkdir(parents=True)
    source.write_bytes(b"baseline")
    (tmp_path / "upstream" / IO_FILE).write_bytes(b"baseline io")
    (tmp_path / "baseline-files.json").write_text(json.dumps(build.tree_identity(tmp_path / "upstream")))
    identity = dict(definition=build._definition(), files_sha256=build.sha256_file(tmp_path / "baseline-files.json"))
    (tmp_path / "environment.json").write_text(json.dumps(identity))
    return tmp_path, dict(identity, task_image="fixture:jiuwen")


@pytest.mark.parametrize(
    "archived",
    [
        "current",
        "upstream-v1",
        "previous-workspace",
        "workspace-smoke",
        "pre-repository-patch",
        "pre-ruff",
        "pre-relocation",
        "pre-codecheck",
        "pre-rename",
        "baseline",
    ],
)
def test_source_publication_reuses_and_restores_receipt(source_environment, archived):
    root, identity = source_environment
    if archived != "current":
        from corsi.agents.jiuwenswarm import (
            baseline_runtime_identity,
            pre_codecheck_runtime_identity,
            pre_relocation_runtime_identity,
            pre_rename_runtime_identity,
            pre_repository_patch_runtime_identity,
            pre_ruff_runtime_identity,
            pre_workspace_runtime_identity,
            previous_workspace_runtime_identity,
            workspace_smoke_runtime_identity,
        )

        releases = {
            "upstream-v1": pre_workspace_runtime_identity,
            "previous-workspace": previous_workspace_runtime_identity,
            "workspace-smoke": workspace_smoke_runtime_identity,
            "pre-ruff": pre_ruff_runtime_identity,
            "baseline": baseline_runtime_identity,
            "pre-rename": pre_rename_runtime_identity,
            "pre-codecheck": pre_codecheck_runtime_identity,
            "pre-relocation": pre_relocation_runtime_identity,
            "pre-repository-patch": pre_repository_patch_runtime_identity,
        }
        release = releases[archived]()
        identity["definition"] = dict(
            release=release,
            packaging="1" if archived == "upstream-v1" else release["runtime_files"]["source/build.py"],
        )
        (root / "environment.json").write_text(
            json.dumps({key: value for key, value in identity.items() if key != "task_image"})
        )
        assert build.load_environment(root)["definition"] == identity["definition"]

    async def run():
        first, second = await asyncio.gather(
            build.candidate_artifact(root, identity, b"candidate", 30),
            build.candidate_artifact(root, identity, b"candidate", 30),
        )
        assert first == second
        receipt = root / "artifacts" / (first["key"] + ".json")
        receipt.unlink()
        assert await build.candidate_artifact(root, identity, b"candidate", 30) == first
        assert json.loads(receipt.read_bytes()) == first
        # A crash before the independent identity is published leaves only the
        # completed archive. Recovery must verify and adopt those exact bytes.
        (root / "artifact-identities" / (first["key"] + ".json")).unlink()
        receipt.unlink()
        assert await build.candidate_artifact(root, identity, b"candidate", 30) == first
        assert (root / "upstream" / CORE_FILE).read_bytes() == b"baseline"
        return first

    descriptor = asyncio.run(run())
    (root / "artifacts" / (descriptor["key"] + ".tar.gz")).unlink()
    (root / "artifacts" / (descriptor["key"] + ".json")).unlink()
    with pytest.raises(ValueError, match="missing"):
        asyncio.run(build.candidate_artifact(root, identity, b"candidate", 30))


def test_source_environment_rejects_drift_from_pre_repository_patch(source_environment):
    from corsi.agents.jiuwenswarm import pre_repository_patch_runtime_identity

    root, _ = source_environment
    receipt = root / "environment.json"
    identity = json.loads(receipt.read_bytes())
    release = pre_repository_patch_runtime_identity()
    identity["definition"] = dict(
        release=release,
        packaging=release["runtime_files"]["source/build.py"],
    )
    release["runtime_files"]["runner.py"] = "0" * 64
    receipt.write_text(json.dumps(identity))
    with pytest.raises(ValueError, match="JiuwenSwarm source environment definition changed"):
        build.load_environment(root)


def test_source_changed_baseline_and_expired_budget_fail(source_environment):
    root, identity = source_environment
    with pytest.raises(TimeoutError):
        asyncio.run(build.candidate_artifact(root, identity, b"candidate", 0))
    (root / "upstream" / CORE_FILE).write_bytes(b"polluted")
    with pytest.raises(ValueError, match="baseline differs"):
        asyncio.run(build.candidate_artifact(root, identity, b"candidate", 30))


def test_source_publication_recovers_after_product_commit_and_rejects_corruption(source_environment, monkeypatch):
    root, identity = source_environment
    publish = build.write_json_atomic

    def crash(path, value):
        if path.parent.name == "artifact-identities":
            raise RuntimeError("injected publication interruption")
        return publish(path, value)

    monkeypatch.setattr(build, "write_json_atomic", crash)
    with pytest.raises(RuntimeError, match="publication interruption"):
        asyncio.run(build.candidate_artifact(root, identity, b"candidate", 30))
    (product,) = (root / "artifacts").glob("*.tar.gz")
    assert not list((root / "artifacts").glob("*.json"))
    assert not list((root / "artifact-identities").glob("*.json"))
    with tarfile.open(product) as archive:
        assert archive.extractfile(CORE_FILE).read() == b"candidate"
    monkeypatch.setattr(build, "write_json_atomic", publish)
    recovered = asyncio.run(build.candidate_artifact(root, identity, b"candidate", 30))
    assert recovered["sha256"] == hashlib.sha256(product.read_bytes()).hexdigest()
    product.write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="missing or changed"):
        asyncio.run(build.candidate_artifact(root, identity, b"candidate", 30))
    assert product.read_bytes() == b"corrupted"


@pytest.mark.skipif(os.name != "posix", reason="Source setup uses real POSIX locks and permissions")
def test_source_setup_reuses_a_checked_managed_environment(tmp_path, monkeypatch):
    cache = tmp_path / "managed"
    cache.mkdir()
    (cache / "backend.json").write_text("{}")
    source = cache / "sources/jiuwenswarm"
    relative = "jiuwenswarm/channels/process_cli/machine_entry.py"
    entry = source / relative
    entry.parent.mkdir(parents=True)
    entry.write_bytes(b"baseline")
    unicode_file = "docs/ACP插件.png"
    asset = source / unicode_file
    asset.parent.mkdir()
    asset.write_bytes(b"pinned-asset")
    checks = []

    def check(directory, **options):
        checks.append(directory)
        return dict(source_dir=str(source))

    monkeypatch.setattr(build.fixed_environment, "check_environment", check)
    monkeypatch.setattr(build, "run_supervised", lambda *args, **kwargs: relative + "\0" + unicode_file + "\0")
    result = build.setup_environment(tmp_path / "prepared", source_cache=cache, offline=True)
    assert checks == [cache]
    assert (tmp_path / "prepared/upstream" / CORE_FILE).read_bytes() == b"baseline"
    assert (tmp_path / "prepared/upstream/sources/jiuwenswarm" / unicode_file).read_bytes() == b"pinned-asset"
    assert build.load_environment(tmp_path / "prepared")["files_sha256"] == result["files_sha256"]


def test_source_cancellation_waits_for_packaging_thread(source_environment, monkeypatch):
    import fcntl
    import threading

    root, identity = source_environment
    first = asyncio.run(build.candidate_artifact(root, identity, b"candidate", 30))
    entered = threading.Event()
    load = build.load_environment

    def observed_load(directory):
        result = load(directory)
        entered.set()
        return result

    monkeypatch.setattr(build, "load_environment", observed_load)
    with (root / "locks" / (first["key"] + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)

        async def cancel_waiter():
            job = asyncio.create_task(build.candidate_artifact(root, identity, b"candidate", 30))
            assert await asyncio.to_thread(entered.wait, 5)
            job.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(job, 5)

        asyncio.run(cancel_waiter())
    assert asyncio.run(build.candidate_artifact(root, identity, b"candidate", 30)) == first


@pytest.mark.parametrize("arm,diagnose", [("dsh-ahe", "SwebenchAHEDebugger"), ("ahe-control", "SwebenchPatchDebugger")])
@pytest.mark.parametrize("scale", ["smoke", "formal"])
def test_swebench_source_uses_ahe(source_environment, arm, diagnose, scale):
    import yaml

    from corsi.run.experiment import load_experiment, plan_experiment
    from tests.support.paths import PROJECT

    root, _ = source_environment
    path = PROJECT / f"experiments/swebench/jiuwenswarm-{arm}-{scale}.yaml"
    original = yaml.safe_load(path.read_bytes())
    original["agent"]["target"]["source_environment"] = str(root)
    resolved = load_experiment(path, content=yaml.safe_dump(original).encode())
    source = resolved["config"]
    if scale == "formal":
        comparison = PROJECT / "experiments/swebench/jiuwenswarm-trace-comparison.yaml"
        fixed = yaml.safe_load(comparison.read_bytes())["benchmark"]
        assert source["benchmark"] == fixed
        assert source["orchestrator"]["operators"]["rollout"]["config"]["batch_size"] == 24
    ahe = yaml.safe_load(
        (PROJECT / "experiments/harness-method-comparison/jiuwenswarm-hotpotqa-subtrees-ahe.yaml").read_bytes()
    )
    identity = source["agent"]["target"]["source_build_identity"]
    assert identity["source_layout"]["name"] == ahe["agent"]["target"]["source_layout"]
    assert source["evolution"]["modules"] == {
        name: paths
        for name, paths in ahe["evolution"]["modules"].items()
        if all(path.startswith("sources/") for path in paths)
    }
    frozen = root / "frozen.yaml"
    frozen.write_text(yaml.safe_dump(source), encoding="utf-8")
    assert load_experiment(frozen)["sha256"] == resolved["sha256"]
    recipe = plan_experiment(frozen, root / "prepare")["recipe"]
    assert recipe["scope"]["readonly"] == ["prompts/system.md", "skills/repository_repair/SKILL.md"]
    assert recipe["orchestrator"]["use"] == "ahe"
    operators = recipe["orchestrator"]["operators"]
    assert operators["optimize"]["name"] == ahe["orchestrator"]["operators"]["optimize"]["name"]
    assert operators["filter"]["name"] == "JiuwenSourcePromptGuard"
    assert operators["diagnose"]["name"] == diagnose
    assert "gate" not in operators  # AHE owns its attribution gate.


def test_multi_file_publication_tracks_both_overrides(source_environment):
    root, identity = source_environment
    identity = dict(identity, source_layout="process-cli")
    both = {CORE_FILE: b"candidate entry", IO_FILE: b"candidate io"}

    async def run():
        candidate = await build.candidate_artifact(root, identity, both, 30)
        for path in both:
            changed = await build.candidate_artifact(root, identity, dict(both, **{path: b"other"}), 30)
            assert changed["key"] != candidate["key"]
        assert await build.candidate_artifact(root, identity, both, 30) == candidate
        with tarfile.open(root / "artifacts" / (candidate["key"] + ".tar.gz")) as archive:
            for path, content in both.items():
                assert archive.extractfile(path).read() == content

    asyncio.run(run())
    assert (root / "upstream" / CORE_FILE).read_bytes() == b"baseline"
    assert (root / "upstream" / IO_FILE).read_bytes() == b"baseline io"


def test_subtree_experiment_and_artifact_roundtrip(source_environment):
    from copy import deepcopy
    from types import SimpleNamespace

    import yaml

    from corsi.adapters.shared.harness_options import normalize_native
    from corsi.agents.jiuwenswarm import source
    from corsi.contracts.models import ScopeSpec
    from corsi.run.experiment import ExperimentError, plan_experiment
    from corsi.substrate.storage.scope_guard import ScopeGuard
    from tests.support.paths import PROJECT

    root, _ = source_environment
    excluded = source.subtree_exclusions()[0]
    initial = excluded.rsplit("/", 1)[0] + "/obsolete.py"
    created = initial.replace("obsolete.py", "helper.py")
    for path in (initial, excluded):
        destination = root / "upstream" / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"original")
    (root / "baseline-files.json").write_text(json.dumps(build.tree_identity(root / "upstream")))
    (root / "environment.json").write_text(
        json.dumps(dict(definition=build._definition(), files_sha256=build.sha256_file(root / "baseline-files.json")))
    )
    path = root / "experiment.yaml"
    experiment = yaml.safe_load(
        (PROJECT / "experiments/harness-method-comparison/jiuwenswarm-hotpotqa-subtrees-ahe.yaml").read_bytes()
    )
    _local_hotpotqa(root, experiment)
    experiment["agent"]["target"]["source_environment"] = str(root)
    path.write_text(yaml.safe_dump(experiment))
    recipe = plan_experiment(path, root / "prepare")["recipe"]
    target = recipe["target"]["adapter"]["config"]
    identity = target["source_build_identity"]
    guard = ScopeGuard(ScopeSpec(**{key + "_globs": val for key, val in recipe["scope"].items()}))
    assert guard.resolve(created) == "editable"
    assert guard.resolve("skills/answer_contract/SKILL.md") == "editable"
    assert guard.resolve("skills/answer_contract.md") == "hidden"
    assert guard.resolve(excluded) == "no_access"
    alias = excluded.removesuffix(".py") + "/__init__.py"
    assert guard.resolve(alias) == "no_access"
    assert set(source.source_paths(identity)) == {CORE_FILE, IO_FILE, initial}
    assert normalize_native(target, root)["source_build_identity"] == identity
    altered = deepcopy(target)
    altered["source_build_identity"]["source_layout"]["paths"].remove(initial)
    with pytest.raises(ValueError, match="paths differ from the source baseline"):
        normalize_native(altered, root)

    experiment["evolution"]["modules"]["prompt_construction"] = [created]
    path.write_text(yaml.safe_dump(experiment))
    narrower = plan_experiment(path, root / "narrower")["recipe"]
    scope = narrower["scope"]
    narrowed = ScopeGuard(ScopeSpec(scope["editable"], scope["readonly"], scope["no_access"]))
    assert narrowed.resolve(created) == "editable"
    assert narrowed.resolve(initial) == "readonly"
    assert narrower["target"]["adapter"]["config"]["source_build_identity"] == identity

    experiment["evolution"]["modules"]["disallowed"] = [excluded]
    path.write_text(yaml.safe_dump(experiment))
    with pytest.raises(ExperimentError, match="exceed"):
        plan_experiment(path, root / "disallowed")

    a = {CORE_FILE: b"baseline", IO_FILE: b"baseline io", initial: b"original"}
    b = {CORE_FILE: b"modified", IO_FILE: b"baseline io", created: b""}
    for candidate in (a, b):
        files = {name: SimpleNamespace(content=data) for name, data in candidate.items()}
        files["prompts/system.md"] = SimpleNamespace(content=b"prompt")
        source.validate_candidate(files, target)
        with pytest.raises(ValueError):
            source.validate_candidate(dict(files, **{excluded: SimpleNamespace(content=b"bad")}), target)
    first = asyncio.run(build.candidate_artifact(root, identity, a, 30))
    second = asyncio.run(build.candidate_artifact(root, identity, b, 30))
    for denied in (excluded, alias):
        with pytest.raises(ValueError, match="frozen subtree layout"):
            asyncio.run(build.candidate_artifact(root, identity, dict(b, **{denied: b"bad"}), 30))
    with pytest.raises(ValueError, match="frozen subtree layout"):
        asyncio.run(
            build.candidate_artifact(root, identity, {name: data for name, data in b.items() if name != CORE_FILE}, 30)
        )
    assert first["key"] != second["key"]
    assert asyncio.run(build.candidate_artifact(root, identity, a, 30)) == first
    with tarfile.open(root / "artifacts" / (second["key"] + ".tar.gz")) as archive:
        assert initial not in archive.getnames()
        assert archive.extractfile(excluded).read() == b"original"
        assert archive.extractfile(created).read() == b""
        assert archive.extractfile(CORE_FILE).read() == b"modified"
