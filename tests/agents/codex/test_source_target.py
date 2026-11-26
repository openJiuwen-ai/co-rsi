# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import asyncio
import hashlib
import json

import pytest

from corsi.agents.codex import release_identity
from corsi.agents.codex.source import CORE_FILE, materialize_benchmark
from corsi.agents.codex.source import build
from corsi.agents.registry import harness, resolve


@pytest.fixture
def source_environment(tmp_path, monkeypatch):
    root = tmp_path / "environment"
    source = root / "upstream" / CORE_FILE
    source.parent.mkdir(parents=True)
    source.write_bytes(b"base")
    baseline = root / "base-target" / build.PROFILE / "codex"
    baseline.parent.mkdir(parents=True)
    baseline.write_bytes(b"baseline binary fixture")
    (root / "cargo").mkdir()
    (root / "artifacts").mkdir()
    identity = dict(
        release=release_identity(), toolchain=build.TOOLCHAIN,
        platform="linux/arm64", builder_image="fixture", profile=build.PROFILE,
        baseline_binary_sha256=build.binary_sha256(baseline),
    )
    (root / "environment.json").write_text(json.dumps(identity))
    monkeypatch.setattr(build, "_verify_source", lambda *args: None)
    return root, identity, source


def test_source_target_reads_external_seed_and_freezes_prepared_identity(source_environment):
    root, identity, source = source_environment
    selected = harness("codex-source")
    assert selected.worker is None
    assert selected.target == harness("codex").target
    target_options = resolve(selected.normalize)(dict(
        source_environment=str(root), container_image="image",
        model_only_network=True, trusted_model_gateway=True, upstream_stream=True, max_calls=2,
    ))
    assert target_options["source_build_identity"] == identity
    other = dict(identity, builder_image="different")
    with pytest.raises(ValueError, match="Frozen Codex source build identity"):
        resolve(selected.normalize)(dict(target_options, source_build_identity=other))
    seed = materialize_benchmark(root / "seed", source_environment=root)
    assert (seed / CORE_FILE).read_bytes() == source.read_bytes()


def test_candidate_artifact_reuses_one_build_and_rejects_missing_bytes(
    source_environment, monkeypatch,
):
    root, identity, source = source_environment
    builds = []

    async def compile_fixture(image, platform, checkout, cargo, target, **options):
        assert not options["online"]
        payload = (checkout / CORE_FILE).read_bytes()
        builds.append(payload)
        await asyncio.sleep(0.02)
        (target / build.PROFILE / "codex").write_bytes(payload)
        return {"elapsed_seconds": 0.02}

    monkeypatch.setattr(build, "_container", compile_fixture)

    async def run():
        first, second = await asyncio.gather(*(
            build.candidate_artifact(root, identity, CORE_FILE, b"candidate", timeout=5)
            for _ in range(2)
        ))
        assert first == second
        assert builds == [b"candidate"]
        assert first["sha256"] == hashlib.sha256(b"candidate").hexdigest()
        assert source.read_bytes() == b"base"
        binary = root / "artifacts" / (first["key"] + ".codex")
        binary.chmod(0o755)
        binary.write_bytes(b"corrupted fixture binary")
        with pytest.raises(ValueError, match="artifact digest or identity changed"):
            await build.candidate_artifact(root, identity, CORE_FILE, b"candidate", timeout=5)
        binary.unlink()
        with pytest.raises(ValueError, match="artifact is missing"):
            await build.candidate_artifact(root, identity, CORE_FILE, b"candidate", timeout=5)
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
        task = asyncio.create_task(
            build.candidate_artifact(root, identity, CORE_FILE, b"cancelled", timeout=5)
        )
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not list((root / "artifacts").glob("*.json"))
        assert not list(root.glob("build-*"))

    asyncio.run(run())


def test_source_experiment_plans_public_target_with_managed_build_identity(
    tmp_path, source_environment, monkeypatch,
):
    import yaml

    from corsi.run.experiment import load_experiment, plan_experiment, prepare_experiment

    root, identity, _ = source_environment
    config = load_experiment("builtin:hello_world/codex.yaml")["config"]
    config["agent"]["backend"] = "codex-source"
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
    assert (prepared / "source" / CORE_FILE).read_bytes() == b"base"


def test_source_target_dispatches_resolved_artifact_only(source_environment, monkeypatch):
    from corsi.agents.codex.source import runner

    root, identity, _ = source_environment
    stage = materialize_benchmark(root / "snapshot", source_environment=root)
    adapter = runner.CodexSourceAdapter(
        {"model_name": "fixture"}, source_environment=str(root), source_build_identity=identity,
        container_image="fixture", model_only_network=True,
        trusted_model_gateway=True, upstream_stream=True,
    )
    dispatches = []

    async def dispatch(adapter, peripherals, prompt, context, *, source_artifact, remaining_timeout):
        assert (peripherals / "AGENTS.md").is_file()
        assert not (peripherals / CORE_FILE).exists()
        assert 0 < remaining_timeout <= adapter.timeout
        dispatches.append(source_artifact)
        return "evaluated", [], None, None

    monkeypatch.setattr(runner, "run_task", dispatch)
    assert adapter.run_task(stage, "fixture", root)[0] == "evaluated"
    assert adapter.run_task(stage, "fixture", root)[0] == "evaluated"
    first, second = dispatches
    assert first == second
    (root / "artifacts" / (first["key"] + ".codex")).unlink()
    assert "artifact is missing" in adapter.run_task(stage, "fixture", root)[3]
    assert len(dispatches) == 2


def test_rust_builder_cancellation_removes_docker_container(tmp_path, monkeypatch):
    import os
    import subprocess
    import uuid
    from types import SimpleNamespace

    image = os.environ.get("CORSI_CODEX_RUST_TEST_IMAGE")
    if not image:
        pytest.skip("Select a Rust builder image for the native cancellation fixture")
    source, cargo, target = (tmp_path / name for name in ("source", "cargo", "target"))
    for path in (source, cargo, target):
        path.mkdir()
    crate = source / "codex-rs"
    (crate / "src").mkdir(parents=True)
    (crate / "Cargo.toml").write_text(
        '[package]\nname = "codex"\nversion = "0.1.0"\nedition = "2021"\n'
        '[profile.dev-small]\ninherits = "dev"\n'
    )
    (crate / "Cargo.lock").write_text(
        'version = 4\n[[package]]\nname = "codex"\nversion = "0.1.0"\n'
    )
    (crate / "src" / "main.rs").write_text("fn main() {}")
    (crate / "build.rs").write_text(
        'fn main() { std::fs::write("/target/started", b"started").unwrap();'
        ' std::thread::sleep(std::time::Duration::from_secs(60)); }'
    )
    token = uuid.uuid4()
    monkeypatch.setattr(build, "uuid", SimpleNamespace(uuid4=lambda: token))
    name = "corsi-codex-build-" + token.hex
    platform = subprocess.check_output(
        [build._docker(), "image", "inspect", image, "--format", "{{.Os}}/{{.Architecture}}"],
        text=True,
    ).strip()

    async def run():
        task = asyncio.create_task(build._container(
            image, platform, source, cargo, target,
            online=False, timeout=90, cancelled=lambda: False,
        ))
        try:
            async with asyncio.timeout(30):
                while not (target / "started").exists():
                    if task.done():
                        await task
                    await asyncio.sleep(0.1)
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(run())
    result = subprocess.run(
        [build._docker(), "container", "inspect", name], capture_output=True
    )
    assert result.returncode and b"No such" in result.stderr
    assert not (target / build.PROFILE / "codex").exists()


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
    source_environment, monkeypatch, cleanup_confirmed,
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
    source_environment, monkeypatch,
):
    from corsi.substrate.evaluation.evaluator import ExecutionUncertain

    root, _, _ = source_environment
    root.chmod(0o700)
    (root / "environment.json").unlink()
    monkeypatch.setattr(build, "_docker", lambda: "fixture")
    monkeypatch.setattr(build, "_command", lambda *args: (
        "aarch64" if args[1] == "info" else
        json.dumps([dict(Os="linux", Architecture="arm64", Id="fixture")])
    ))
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


def test_native_rust_cold_and_incremental_cache_with_small_crate(
    source_environment,
):
    import os
    import subprocess

    image = os.environ.get("CORSI_CODEX_RUST_TEST_IMAGE")
    if not image:
        pytest.skip("Select a Rust builder image for the build and cache fixture")
    root, identity, source_file = source_environment
    identity["builder_image"] = image
    identity["platform"] = subprocess.check_output(
        [build._docker(), "image", "inspect", image, "--format", "{{.Os}}/{{.Architecture}}"],
        text=True,
    ).strip()
    upstream = root / "upstream"
    crate = upstream / "codex-rs"
    (crate / "Cargo.toml").write_text(
        '[package]\nname = "codex"\nversion = "0.1.0"\nedition = "2021"\n'
        '[[bin]]\nname = "codex"\npath = "core/src/session/world_state.rs"\n'
        '[profile.dev-small]\ninherits = "dev"\n'
    )
    (crate / "Cargo.lock").write_text(
        'version = 4\n[[package]]\nname = "codex"\nversion = "0.1.0"\n'
    )
    original = b'fn main() { println!("base"); }'
    source_file.write_bytes(original)
    baseline_target = root / "base-target"
    (baseline_target / build.PROFILE / "codex").unlink()

    async def run():
        cold = await build._container(
            image, identity["platform"], upstream, root / "cargo", baseline_target,
            online=False, timeout=60, cancelled=lambda: False,
        )
        identity["baseline_binary_sha256"] = build.binary_sha256(
            baseline_target / build.PROFILE / "codex"
        )
        (root / "environment.json").write_text(json.dumps(identity))
        published = [
            await build.candidate_artifact(
                root, identity, CORE_FILE, original.replace(b"base", variant), timeout=60
            )
            for variant in (b"base", b"candidate-one", b"candidate-two")
        ]
        metrics = [
            json.loads((root / "artifacts" / (item["key"] + ".metrics.json")).read_text())
            for item in published
        ]
        print(json.dumps({
            "cold": cold,
            "incremental": [item["build"] for item in metrics[1:]],
            "retained_bytes": sum(item["artifact_bytes"] for item in metrics),
        }))
        assert len({item["sha256"] for item in published}) == 3
        assert all(item["build"]["elapsed_seconds"] > 0 for item in metrics[1:])
        assert not list(root.glob("build-*"))

    asyncio.run(run())
    assert source_file.read_bytes() == original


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
