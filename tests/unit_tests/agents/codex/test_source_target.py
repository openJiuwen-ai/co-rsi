# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import asyncio
import hashlib
import json

import pytest

from corsi.agents.codex import release_identity
from corsi.agents.codex.source import CORE_FILE, build, materialize_benchmark
from corsi.agents.registry import harness, resolve
from tests.support.codex_source import source_environment as source_environment


def test_source_target_reads_external_seed_and_freezes_prepared_identity(source_environment):
    root, identity, source = source_environment
    selected = harness("codex-source")
    assert selected.worker is None
    assert selected.target == harness("codex").target
    target_options = resolve(selected.normalize)(
        dict(
            source_environment=str(root),
            container_image="image",
            model_only_network=True,
            trusted_model_gateway=True,
            upstream_stream=True,
            max_calls=2,
        )
    )
    assert target_options["source_build_identity"] == identity
    other = dict(identity, builder_image="different")
    with pytest.raises(ValueError, match="Frozen Codex source build identity"):
        resolve(selected.normalize)(dict(target_options, source_build_identity=other))
    seed = materialize_benchmark(root / "seed", source_environment=root)
    assert (seed / "codex" / CORE_FILE).read_bytes() == source.read_bytes()


def test_candidate_artifact_reuses_one_build_and_rejects_missing_bytes(
    source_environment,
    monkeypatch,
):
    root, identity, source = source_environment
    sibling = source.parent / "nested" / "candidate.rs"
    sibling.parent.mkdir()
    sibling.write_bytes(b"original sibling")
    sibling_file = sibling.relative_to(root / "upstream").as_posix()
    files = {CORE_FILE: b"candidate", sibling_file: b"candidate sibling"}
    builds = []

    async def compile_fixture(image, platform, checkout, cargo, target, **options):
        assert not options["online"]
        payload = (checkout / CORE_FILE).read_bytes()
        assert (checkout / sibling_file).read_bytes() == files[sibling_file]
        builds.append(payload)
        await asyncio.sleep(0.02)
        (target / build.PROFILE / "codex").write_bytes(payload)
        return {"elapsed_seconds": 0.02}

    monkeypatch.setattr(build, "_container", compile_fixture)

    async def run():
        first, second = await asyncio.gather(
            *(
                build.candidate_artifact(root, identity, sources, timeout=5)
                for sources in (files, dict(reversed(list(files.items()))))
            )
        )
        assert first == second
        assert builds == [b"candidate"]
        assert first["sha256"] == hashlib.sha256(b"candidate").hexdigest()
        assert source.read_bytes() == b"base"
        assert sibling.read_bytes() == b"original sibling"
        binary = root / "artifacts" / (first["key"] + ".codex")
        binary.chmod(0o755)
        binary.write_bytes(b"corrupted fixture binary")
        with pytest.raises(ValueError, match="artifact digest or identity changed"):
            await build.candidate_artifact(root, identity, files, timeout=5)
        binary.unlink()
        with pytest.raises(ValueError, match="artifact is missing"):
            await build.candidate_artifact(root, identity, files, timeout=5)
        assert builds == [b"candidate"]

    asyncio.run(run())


def test_cancelled_build_does_not_publish_candidate(source_environment, monkeypatch):
    root, identity, _ = source_environment
    started = asyncio.Event()

    async def compile_fixture(*args, **kwargs):
        started.set()
        await asyncio.Future()

    monkeypatch.setattr(build, "_container", compile_fixture)

    async def run():
        task = asyncio.create_task(build.candidate_artifact(root, identity, CORE_FILE, b"cancelled", timeout=5))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not list((root / "artifacts").glob("*.json"))
        assert not list(root.glob("build-*"))

    asyncio.run(run())


def test_source_experiment_plans_public_target_with_managed_build_identity(
    tmp_path,
    source_environment,
    monkeypatch,
):
    import yaml

    from corsi.run.experiment import load_experiment, plan_experiment, prepare_experiment

    root, identity, _ = source_environment
    config = load_experiment("builtin:hello_world/codex.yaml")["config"]
    config["agent"]["backend"] = "codex-source"
    config["system_prompt"] = "Configured Codex source prompt"
    config["agent"].pop("components", None)
    config["agent"]["target"]["source_environment"] = str(root)
    path = tmp_path / "experiment.yaml"
    path.write_text(yaml.safe_dump(config))
    plan = plan_experiment(path, tmp_path / "evaluation")
    adapter = plan["recipe"]["target"]["adapter"]
    assert adapter["name"] == "AgentTarget"
    assert adapter["config"]["source_build_identity"] == identity
    prepared = tmp_path / "prepared-experiment"
    monkeypatch.setenv("MODEL_NAME", "codex-test")
    prepare_experiment(path, prepared, offline=True)
    assert (prepared / "source" / "codex" / CORE_FILE).read_bytes() == b"base"
    assert (prepared / "source/AGENTS.md").read_text().strip() == config["system_prompt"]

    frozen = plan["resolved"]
    archived = f"project/{CORE_FILE}"
    frozen["config"]["agent"]["components"] = {"code": [archived]}
    restored = plan_experiment(path, tmp_path / "restore", frozen=frozen)
    assert restored["profile"]["components"] == {"code": [f"codex/{CORE_FILE}"]}
    assert frozen["config"]["agent"]["components"] == {"code": [archived]}


def test_source_target_dispatches_resolved_artifact_only(source_environment, monkeypatch):
    from corsi.adapters.targets.harness import source as bridge
    from corsi.agents.codex import runner

    root, identity, _ = source_environment
    stage = materialize_benchmark(root / "snapshot", source_environment=root)
    (stage / "AGENTS.md").write_text("candidate prompt marker")
    adapter = runner.CodexSourceAdapter(
        {"model_name": "fixture"},
        source_environment=str(root),
        source_build_identity=identity,
        container_image="fixture",
        model_only_network=True,
        trusted_model_gateway=True,
        upstream_stream=True,
    )
    dispatches = []

    async def dispatch(adapter, peripherals, prompt, context, *, source_artifact, remaining_timeout):
        assert (peripherals / "AGENTS.md").read_text() == "candidate prompt marker"
        assert not (peripherals / "codex").exists()
        assert 0 < remaining_timeout <= adapter.timeout
        dispatches.append(source_artifact)
        return "evaluated", [], None, None

    monkeypatch.setattr(bridge, "run_task", dispatch)
    assert adapter.run_task(stage, "fixture", root)[0] == "evaluated"
    assert adapter.run_task(stage, "fixture", root)[0] == "evaluated"
    first, second = dispatches
    assert first == second
    (root / "artifacts" / (first["key"] + ".codex")).unlink()
    assert "artifact is missing" in adapter.run_task(stage, "fixture", root)[3]
    assert len(dispatches) == 2


def test_uncertain_cleanup_retains_build_and_blocks_next_build(source_environment, monkeypatch):
    from corsi.substrate.evaluation.evaluator import ExecutionUncertain

    root, identity, _ = source_environment

    async def build_fixture(*args, **kwargs):
        raise ExecutionUncertain("fixture container status unknown")

    monkeypatch.setattr(build, "_container", build_fixture)
    for payload in (b"candidate", b"another candidate"):
        with pytest.raises(ExecutionUncertain, match="fixture container status unknown"):
            asyncio.run(build.candidate_artifact(root, identity, CORE_FILE, payload, timeout=5))
    assert len(list(root.glob("build-*/source"))) == 1
    assert not list((root / "artifacts").glob("*.json"))


@pytest.mark.parametrize("cleanup_confirmed", [True, False])
def test_low_disk_during_staging_cancels_copy_without_publishing(
    source_environment,
    monkeypatch,
    cleanup_confirmed,
):
    from corsi.substrate.evaluation.evaluator import ExecutionUncertain

    root, identity, _ = source_environment
    copying = False
    stopped = False

    async def copy_fixture(*args, **kwargs):
        nonlocal copying, stopped
        copying = True
        try:
            await asyncio.Future()
        finally:
            stopped = True
            if not cleanup_confirmed:
                raise ExecutionUncertain("fixture copy cleanup unknown")

    def check_disk(directory):
        if copying:
            raise RuntimeError("fixture disk reserve reached")

    monkeypatch.setattr(build.ProcessRun, "execute", copy_fixture)
    monkeypatch.setattr(build, "_disk", check_disk)
    expected = "disk reserve reached" if cleanup_confirmed else "copy cleanup unknown"
    error = RuntimeError if cleanup_confirmed else ExecutionUncertain
    with pytest.raises(error, match=expected):
        asyncio.run(build.candidate_artifact(root, identity, CORE_FILE, b"candidate", timeout=5))
    assert stopped
    assert bool(list(root.glob("build-*/"))) is not cleanup_confirmed
    assert (root / "build-uncertain.txt").exists() is not cleanup_confirmed
    assert not list((root / "artifacts").glob("*.json"))


def test_setup_retry_blocks_when_baseline_container_cleanup_is_uncertain(
    source_environment,
    monkeypatch,
):
    from corsi.substrate.evaluation.evaluator import ExecutionUncertain

    root, _, _ = source_environment
    root.chmod(0o700)
    (root / "environment.json").unlink()
    monkeypatch.setattr(build, "_docker", lambda: "fixture")
    monkeypatch.setattr(
        build,
        "_command",
        lambda *args: (
            "aarch64" if args[1] == "info" else json.dumps([dict(Os="linux", Architecture="arm64", Id="fixture")])
        ),
    )
    monkeypatch.setattr(build, "_stage_v8", lambda *args, **kwargs: None)
    monkeypatch.setattr(build, "release_lock", lambda *args: b"lock")
    attempts = []

    async def build_fixture(*args, **kwargs):
        attempts.append("started")
        raise ExecutionUncertain("fixture baseline container status unknown")

    monkeypatch.setattr(build, "_container", build_fixture)
    for _ in range(2):
        with pytest.raises(ExecutionUncertain, match="baseline container status unknown"):
            build.setup_environment(root)
    assert attempts == ["started"]
    assert not (root / "environment.json").exists()


def test_release_lock_updates_only_local_workspace_package_versions(tmp_path):
    import tomllib

    workspace = tmp_path / "codex-rs"
    core = workspace / "core"
    core.mkdir(parents=True)
    (workspace / "Cargo.toml").write_text('[workspace.package]\nversion = "0.172.0"\n')
    (core / "Cargo.toml").write_text('[package]\nname = "core"\nversion.workspace = true\n')
    original = (
        'version = 4\n[[package]]\nname = "core"\nversion = "0.0.0"\n'
        '[[package]]\nname = "registry-fixture"\nversion = "0.0.0"\n'
        'source = "registry+https://example.invalid"\nchecksum = "fixture"\n'
    )
    (workspace / "Cargo.lock").write_text(original)
    resolved = build.release_lock(tmp_path, release_identity()).decode()
    assert tomllib.loads(resolved)["package"][1] == tomllib.loads(original)["package"][1]
    assert tomllib.loads(resolved)["package"][0] == {"name": "core", "version": "0.172.0"}
    assert (workspace / "Cargo.lock").read_text() == original


@pytest.mark.parametrize("source_build", [False, True], ids=["fixed", "source"])
def test_container_source_runner_uses_framework_prepared_task(tmp_path, monkeypatch, capsys, source_build):
    import base64
    import json

    from corsi.agents.codex import runner
    from corsi.substrate.metering.external_usage import UsageStats

    task = tmp_path / "request.json"
    monkeypatch.setenv("CORSI_TASK_REQUEST", str(task))
    from corsi.adapters.shared import task_entry

    prepare = task_entry.prepare_task

    def temporary_layout(payload, *, preflight):
        return prepare(payload, preflight=preflight, task_root=tmp_path / "working", temporary_root=tmp_path)

    monkeypatch.setattr(task_entry, "prepare_task", temporary_layout)
    artifact = {"key": "fixture"} if source_build else None

    class Adapter:
        def __init__(self, config, **options):
            assert options["_isolated_task"] is True

        async def arun_sdk(self, source, question, working, *, source_artifact):
            assert not task.exists()
            assert (source / "AGENTS.md").read_text() == "candidate instructions"
            assert question == "question" and working == tmp_path / "working"
            assert working.is_dir() and source_artifact == artifact
            return "answer", [], UsageStats(), None

    monkeypatch.setattr(runner, "CodexAdapter", Adapter)
    task.write_text(
        json.dumps(
            dict(
                question="question",
                files={"AGENTS.md": base64.b64encode(b"candidate instructions").decode()},
                config={},
                timeout=1,
                max_calls=1,
                runtime_identity={},
                source_artifact=artifact,
            )
        )
    )
    from corsi.adapters.targets.harness import codex

    entry = codex.run_source_task if source_build else codex.run_pinned_task
    entry()
    assert json.loads(capsys.readouterr().out)["output"] == "answer"
    assert not list(tmp_path.glob("corsi-harness-task-*"))
