# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source registration, archive integrity, publication and candidate isolation."""

import asyncio
import hashlib
import io
import json
import os
import tarfile

import pytest

from corsi.agents.jiuwenswarm.source import CORE_FILE, build, validate_candidate
from corsi.agents.registry import harness


def test_source_registration_has_target_only_and_declared_code_scope():
    from corsi.agents.components import backend_rules

    selected = harness("jiuwenswarm-source")
    assert selected.worker is None and selected.artifact_mounts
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
        pre_ruff_runtime_identity,
    )
    from corsi.agents.jiuwenswarm.runner import JiuwenSwarmSourceAdapter
    from tests.unit_tests.agents.jiuwenswarm.broker_payload import llm

    assert frozen["runtime_identity"]["runtime_version"] == "1"
    assert "runtime_files" not in frozen["runtime_identity"]
    previous = pre_codecheck_runtime_identity()
    assert previous != frozen["runtime_identity"]
    pre_relocation = pre_relocation_runtime_identity()
    frozen_record = json.dumps(pre_relocation, sort_keys=True) + "\n"
    assert hashlib.sha256(frozen_record.encode()).hexdigest() == (
        "f881754b7589d8d260a2d45d535e24fc53d8afb6bf291b7ff3a1d64b134ef139"
    )
    pre_ruff = pre_ruff_runtime_identity()
    frozen_record = json.dumps(pre_ruff, sort_keys=True) + "\n"
    assert hashlib.sha256(frozen_record.encode()).hexdigest() == (
        "e2ed52d29a4f3fa3fc16d04273aba6117c7ec2b8aad786946c5a2f418f94ee6c"
    )
    assert pre_ruff != frozen["runtime_identity"]
    archived_identities = (
        pre_ruff,
        source.legacy_runtime_identity(),
        source.project_runtime_identity(),
        baseline_runtime_identity(),
        pre_rename_runtime_identity(),
        previous,
        pre_relocation,
    )
    for identity in archived_identities:
        if identity not in (previous, pre_relocation, pre_ruff):
            assert "runtime/entry.py" in identity["runtime_files"]
        archived = dict(frozen, runtime_identity=identity)
        assert normalize_native(archived, tmp_path) == archived
        archived_options = native_options(archived)
        assert archived_options["runtime_identity"] == identity
        assert JiuwenSwarmSourceAdapter(llm(), **archived_options).runtime_identity == identity
    options = native_options(frozen)
    assert options["source_build_identity"] == frozen["source_build_identity"]
    assert "source_dir" not in options and "python_executable" not in options
    frozen["container_image"] = "fixture:changed"
    with pytest.raises(ValueError, match="Frozen jiuwenswarm-source build identity"):
        normalize_native(frozen, tmp_path)


def test_public_source_adapter_uses_each_selected_snapshot(tmp_path, monkeypatch):
    from corsi.adapters.targets.harness import source as bridge
    from corsi.agents.jiuwenswarm.runner import JiuwenSwarmSourceAdapter
    from corsi.substrate.metering.external_usage import UsageStats
    from tests.unit_tests.agents.jiuwenswarm.broker_payload import llm

    observed = []

    async def package(directory, identity, content, timeout):
        observed.append(content)
        return dict(key=hashlib.sha256(content).hexdigest(), sha256="a" * 64)

    async def run_task(adapter, peripherals, question, context, *, source_artifact, remaining_timeout):
        assert (peripherals / "prompts/system.md").read_bytes() == observed[-1]
        assert source_artifact["key"] == hashlib.sha256(observed[-1]).hexdigest()
        assert context["execution_id"] == "selected" and remaining_timeout > 0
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
        assert adapter.run_task(candidate, "answer", tmp_path, ctx=dict(execution_id="selected"))[0] == "42"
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
    (tmp_path / "baseline-files.json").write_text(json.dumps(build.tree_identity(tmp_path / "upstream")))
    identity = dict(definition=build._definition(), files_sha256=build.sha256_file(tmp_path / "baseline-files.json"))
    (tmp_path / "environment.json").write_text(json.dumps(identity))
    return tmp_path, dict(identity, task_image="fixture:jiuwen")


@pytest.mark.parametrize(
    "archived",
    [None, "pre-ruff", "pre-relocation", "pre-codecheck", "pre-rename", "baseline"],
    ids=["current", "pre-ruff", "pre-relocation", "pre-codecheck", "pre-rename", "baseline"],
)
def test_source_publication_reuses_and_restores_receipt(source_environment, archived):
    root, identity = source_environment
    if archived:
        from corsi.agents.jiuwenswarm import (
            baseline_runtime_identity,
            pre_codecheck_runtime_identity,
            pre_relocation_runtime_identity,
            pre_rename_runtime_identity,
            pre_ruff_runtime_identity,
        )

        releases = {
            "pre-ruff": pre_ruff_runtime_identity,
            "baseline": baseline_runtime_identity,
            "pre-rename": pre_rename_runtime_identity,
            "pre-codecheck": pre_codecheck_runtime_identity,
            "pre-relocation": pre_relocation_runtime_identity,
        }
        release = releases[archived]()
        identity["definition"] = dict(
            release=release,
            packaging=release["runtime_files"]["source/build.py"],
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
