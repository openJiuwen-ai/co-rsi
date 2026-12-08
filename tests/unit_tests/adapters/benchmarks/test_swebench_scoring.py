# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
import os
import subprocess
import tarfile
from hashlib import sha256
from io import BytesIO

import pytest

from adapters.benchmarks.swebench.scoring import (
    DependencySetupError,
    ScoringError,
    prediction,
    score_report,
    scoring_identity,
)


@pytest.mark.parametrize(
    ("dependency_setup", "instance_logged", "failure", "retry"),
    [
        (True, False, b"requests.exceptions.ConnectionError: unreachable", True),
        (False, False, b"requests.exceptions.ConnectionError: unreachable", False),
        (True, False, b"requests.exceptions.ProxyError: connection refused", True),
        (True, True, b"requests.exceptions.ConnectionError: unreachable", False),
        (True, False, b"adapters.benchmarks.swebench.scoring.DependencySetupError: transient HTTP", True),
        (True, True, b"adapters.benchmarks.swebench.scoring.DependencySetupError: transient HTTP", False),
        (True, False, b"ValueError: Could not find requirements.txt at paths ['requirements.txt']", True),
        (True, False, b"ValueError: Could not find environment.yml at paths ['environment.yml']", True),
        (True, False, b"requests.exceptions.SSLError: SSLEOFError(8, 'UNEXPECTED_EOF_WHILE_READING')", True),
        (False, False, b"requests.exceptions.SSLError: SSLEOFError(8, 'UNEXPECTED_EOF_WHILE_READING')", False),
        (True, False, b"requests.exceptions.SSLError: SSLCertVerificationError(1, 'CERTIFICATE_VERIFY_FAILED')", False),
    ],
)
def test_official_scoring_only_retries_network_errors_in_dependency_setup(
    tmp_path,
    monkeypatch,
    dependency_setup,
    instance_logged,
    failure,
    retry,
):
    from adapters.benchmarks.swebench import official

    calls = []
    waits = []
    if instance_logged:
        (tmp_path / "logs" / "run_evaluation").mkdir(parents=True)

    def run(command, *, stderr, timeout, **kwargs):
        calls.append(timeout)
        if len(calls) == 1:
            if dependency_setup:
                stderr.write(b'File "test_spec.py", line 215, in make_test_spec\n')
                stderr.write(b'File "python.py", line 141, in get_requirements_by_commit\n')
            stderr.write(failure + b"\n")
            return subprocess.CompletedProcess(command, 1)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(official.subprocess, "run", run)
    monkeypatch.setattr(official.time, "sleep", waits.append)
    if not retry:
        with pytest.raises(subprocess.CalledProcessError) as caught:
            official._run_evaluation(["scorer"], tmp_path, 30)
        assert caught.value.stderr == failure.split(b":", 1)[0].decode()
        assert len(calls) == 1 and not waits
    else:
        official._run_evaluation(["scorer"], tmp_path, 30)
        assert len(calls) == 2 and 0 < calls[1] <= calls[0] <= 30
        assert waits == [2]


def test_official_cli_bounds_slow_dependency_fetch(monkeypatch):
    import runpy
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    import requests

    pytest.importorskip("swebench")
    from swebench.harness.test_spec import python as test_spec

    from adapters.benchmarks.swebench import official

    release_response = threading.Event()
    fetched = threading.Event()

    class DelayedResponse(BaseHTTPRequestHandler):
        def do_GET(self):
            fetched.set()
            release_response.wait(2)

    with ThreadingHTTPServer(("127.0.0.1", 0), DelayedResponse) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            monkeypatch.setattr(test_spec, "requests", requests)
            monkeypatch.setattr(
                test_spec,
                "SWE_BENCH_URL_RAW",
                f"http://127.0.0.1:{server.server_port}",
            )
            monkeypatch.setenv("NO_PROXY", "127.0.0.1")
            monkeypatch.setenv("no_proxy", "127.0.0.1")
            monkeypatch.setattr(official, "DEPENDENCY_REQUEST_TIMEOUT", (1, 0.3))

            def dispatch(module, *, run_name, alter_sys):
                assert module == "swebench.harness.run_evaluation"
                assert run_name == "__main__" and alter_sys
                test_spec.get_requirements_by_commit("django/django", "timeout-test")

            monkeypatch.setattr(runpy, "run_module", dispatch)
            with pytest.raises(requests.exceptions.ReadTimeout):
                official.run_official_cli()
            assert fetched.is_set()
        finally:
            release_response.set()
            server.shutdown()
            thread.join()


@pytest.mark.parametrize("included_status", [200, 408, 429, 503])
def test_official_cli_surfaces_transient_http_errors_for_nested_requirements(
    monkeypatch,
    included_status,
):
    import runpy
    from types import SimpleNamespace

    pytest.importorskip("swebench")
    import requests
    from swebench.harness.test_spec import python as test_spec

    from adapters.benchmarks.swebench import official

    repo = "django/django"
    requirements = {
        "missing.txt": (404, ""),
        "requirements.txt": (200, "-r included.txt\nbase==1"),
        "included.txt": (included_status, "extra==2"),
    }
    requests_made = []
    collected = []

    def get(url, *, headers, timeout):
        filename = url.rsplit("/", 1)[-1]
        requests_made.append((filename, timeout))
        status, body = requirements[filename]
        return SimpleNamespace(status_code=status, text=body)

    def dispatch(*args, **kwargs):
        collected.append(test_spec.get_requirements_by_commit(repo, f"http-{included_status}"))

    monkeypatch.setitem(test_spec.MAP_REPO_TO_REQS_PATHS, repo, ["missing.txt", "requirements.txt"])
    monkeypatch.setattr(test_spec, "requests", requests)
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(runpy, "run_module", dispatch)
    try:
        if included_status == 200:
            official.run_official_cli()
            assert collected == ["extra==2\nbase==1"]
        else:
            with pytest.raises(DependencySetupError, match=f"HTTP {included_status}"):
                official.run_official_cli()
            assert collected == []
        assert requests_made == [(name, official.DEPENDENCY_REQUEST_TIMEOUT) for name in requirements]
    finally:
        test_spec.get_requirements_by_commit.cache_clear()


@pytest.fixture
def django_checkout(tmp_path, monkeypatch):
    """Publish a small checkout using the production store layout."""
    repo, commit = "django/django", "a" * 40
    monkeypatch.setenv("CORSI_SWEBENCH_WORKSPACE_ARTIFACTS", str(tmp_path))

    def publish(*, head=commit, link=None, digest_mismatch=False):
        archive = tmp_path / "checkout.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            files = {
                ".git/HEAD": (head + "\n").encode(),
                ".git/config": b"private git config",
                "tests/requirements/py3.txt": b"-r base.txt\nproject==1",
                "tests/requirements/base.txt": b"dependency==2",
            }
            for name, data in files.items():
                entry = tarfile.TarInfo("./" + name)
                if name == "tests/requirements/py3.txt" and link is not None:
                    entry.type = link
                    entry.linkname = "./tests/requirements/base.txt"
                    tar.addfile(entry)
                else:
                    entry.size = len(data)
                    tar.addfile(entry, BytesIO(data))
        digest = "b" * 64 if digest_mismatch else sha256(archive.read_bytes()).hexdigest()
        archive.rename(tmp_path / f"{digest}.tar.gz")
        descriptor = json.dumps(dict(key=digest, sha256=digest))
        (tmp_path / f"{digest}.json").write_text(descriptor)
        key = sha256(f"{repo}:{commit}".encode()).hexdigest()
        (tmp_path / f"checkout-{key}.json").write_text(descriptor)

    return repo, commit, publish


def test_official_cli_loads_fixed_dependency_includes_without_network(monkeypatch, django_checkout):
    import runpy

    import requests

    pytest.importorskip("swebench")
    from swebench.harness.test_spec import python as test_spec

    from adapters.benchmarks.swebench import official

    repo, commit, publish = django_checkout
    publish()

    def unavailable(*args, **kwargs):
        pytest.fail("Frozen dependencies must not go to the network")

    def dispatch(*args, **kwargs):
        assert test_spec.get_requirements_by_commit(repo, commit) == "dependency==2\nproject==1"

    monkeypatch.setattr(test_spec, "requests", requests)
    monkeypatch.setattr(requests, "get", unavailable)
    monkeypatch.setattr(runpy, "run_module", dispatch)
    try:
        official.run_official_cli()
    finally:
        test_spec.get_requirements_by_commit.cache_clear()


@pytest.mark.parametrize("defect", ["symbolic_head", "different_commit", "symlink", "hardlink", "digest", "absent"])
def test_official_cli_falls_back_to_bounded_http_for_unusable_cache(monkeypatch, django_checkout, defect):
    import runpy
    from types import SimpleNamespace

    import requests

    pytest.importorskip("swebench")
    from swebench.harness.test_spec import python as test_spec

    from adapters.benchmarks.swebench import official

    repo, commit, publish = django_checkout
    defective = dict(
        symbolic_head={"head": "ref: refs/heads/main"},
        different_commit={"head": "f" * 40},
        symlink={"link": tarfile.SYMTYPE},
        hardlink={"link": tarfile.LNKTYPE},
        digest={"digest_mismatch": True},
    )
    if defect in defective:
        publish(**defective[defect])
    fetched = []

    def get(url, *, headers, timeout):
        fetched.append((url, timeout))
        return SimpleNamespace(status_code=200, text="remote==3")

    def dispatch(*args, **kwargs):
        assert test_spec.get_requirements_by_commit(repo, commit) == "remote==3"

    monkeypatch.setattr(test_spec, "requests", requests)
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(runpy, "run_module", dispatch)
    try:
        official.run_official_cli()
        url = f"https://raw.githubusercontent.com/{repo}/{commit}/tests/requirements/py3.txt"
        assert fetched == [(url, official.DEPENDENCY_REQUEST_TIMEOUT)]
    finally:
        test_spec.get_requirements_by_commit.cache_clear()


def test_dependency_cache_matches_only_canonical_fixed_github_file(django_checkout):
    from adapters.benchmarks.swebench.workspace_source import cached_dependency

    repo, commit, publish = django_checkout
    publish()
    raw = f"https://raw.githubusercontent.com/{repo}/{commit}/"
    requests = (
        raw + ".git/config",
        raw + "tests/../tests/requirements/py3.txt",
        raw + "tests/requirements/missing.txt",
        raw + "tests/requirements/py3.txt?download=1",
        raw.replace(commit, "main") + "tests/requirements/py3.txt",
        raw.replace("raw.githubusercontent.com", "example.org") + "tests/requirements/py3.txt",
    )
    assert all(cached_dependency(url) is None for url in requests)


def test_patch_and_evaluator_identity():
    first = prediction("demo__repo-1", "first patch")
    second = prediction("demo__repo-1", "second patch")
    pinned = {"dataset_digest": "data", "evaluator_id": "evaluator"}
    assert scoring_identity(first, **pinned) == scoring_identity(first, **pinned)
    assert scoring_identity(first, **pinned) != scoring_identity(second, **pinned)
    assert scoring_identity(first, **pinned) != scoring_identity(
        first, dataset_digest="other", evaluator_id="evaluator"
    )
    assert scoring_identity(first, **pinned) != scoring_identity(first, dataset_digest="data", evaluator_id="other")
    assert prediction("demo__repo-1", "  ")["model_patch"] == ""


def test_exhausted_dependency_fetch_reports_setup_error(tmp_path, monkeypatch):
    from adapters.benchmarks.swebench import official

    waits = []

    def run(command, *, stderr, **kwargs):
        stderr.write(b"in make_test_spec\nin get_requirements_by_commit\nrequests.exceptions.ReadTimeout: timed out\n")
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(official.subprocess, "run", run)
    monkeypatch.setattr(official.time, "sleep", waits.append)
    with pytest.raises(DependencySetupError, match="during test setup"):
        official._run_evaluation(["scorer"], tmp_path, 30)
    assert waits == [2, 5, 15]


@pytest.mark.parametrize(
    ("field", "status", "score"),
    [
        ("resolved_ids", "resolved", 1.0),
        ("unresolved_ids", "unresolved", 0.0),
        ("empty_patch_ids", "empty_patch", 0.0),
    ],
)
def test_official_report_outcomes(field, status, score):
    instance = "demo__repo-1"
    report = {"submitted_ids": [instance], field: [instance]}
    assert score_report(instance, report) == {"status": status, "resolved": score}


@pytest.mark.parametrize(
    "report",
    [
        {"submitted_ids": ["other"], "resolved_ids": ["demo"]},
        {"submitted_ids": ["demo"]},
        {"submitted_ids": ["demo"], "resolved_ids": ["demo"], "unresolved_ids": ["demo"]},
        {"submitted_ids": ["demo"], "unresolved_ids": ["demo"], "infra_failure_ids": ["demo"]},
        {"submitted_ids": ["demo"], "error_ids": ["demo"]},
    ],
)
def test_invalid_or_failed_reports_do_not_produce_scores(report):
    with pytest.raises(ScoringError):
        score_report("demo", report)


def test_patch_application_error_is_scored_only_with_official_evidence():
    report = {"submitted_ids": ["demo"], "error_ids": ["demo"]}
    assert score_report("demo", report, patch_apply_failed=True) == {
        "status": "patch_apply_failed",
        "resolved": 0.0,
    }
    report["infra_failure_ids"] = ["demo"]
    with pytest.raises(ScoringError):
        score_report("demo", report, patch_apply_failed=True)


def test_experiment_uses_exact_manifest_and_rejects_changed_digest(tmp_path):
    from hashlib import sha256

    import yaml

    from adapters.benchmarks.swebench.benchmark import SWEBench
    from corsi.adapters.benchmarks.binding import resolve_type
    from corsi.adapters.benchmarks.registration import registration
    from corsi.run.experiment import plan_experiment
    from tests.support.paths import PROJECT

    manifest = tmp_path / "dataset.json"
    original = b'[{"split":"test","instance":{}}]'
    manifest.write_bytes(original)
    recipe = yaml.safe_load((PROJECT / "experiments/swebench/jiuwenswarm-baseline-smoke.yaml").read_bytes())
    recipe["benchmark"] = {
        "use": "swebench",
        "config": {
            "source": "local_manifest",
            "seed": 42,
            "counts": {"train": 0, "val": 0, "test": 1},
            "manifest": manifest.name,
            "sha256": sha256(original).hexdigest(),
        },
    }
    experiment = tmp_path / "experiment.yaml"
    experiment.write_text(yaml.safe_dump(recipe), encoding="utf-8")
    plan = plan_experiment(experiment, tmp_path / "input")
    assert plan["data_plan"]["manifest"] == str(manifest)
    provider = registration("swebench").dataset_provider()
    binding = plan["recipe"]["evaluation"]["benchmark"]
    assert resolve_type(binding) is SWEBench
    assert binding["config"] == {"manifest": "dataset/manifest.json"}
    dataset_plan = plan["profile"]["dataset_plan"]
    destination = tmp_path / "frozen"
    destination.mkdir()
    context = dict(root=destination, offline=True, cancelled=lambda: False)
    provider.materialize_dataset(dataset_plan, context)
    assert (destination / "dataset/manifest.json").read_bytes() == original
    manifest.write_bytes(b"[]")
    with pytest.raises(ValueError, match="digest"):
        plan_experiment(experiment, tmp_path / "input")
    with pytest.raises(ValueError, match="digest"):
        provider.materialize_dataset(dataset_plan, context)


@pytest.mark.skipif(os.name == "nt", reason="Formal archive publication requires directory fsync")
def test_recipe_grader_keeps_private_rows_out_of_target_input(tmp_path, monkeypatch):
    from dataclasses import replace
    from types import SimpleNamespace

    from adapters.benchmarks.swebench import benchmark
    from corsi.adapters.benchmarks.pinned_data import digest, encode
    from corsi.adapters.targets.harness.agent import AgentTarget
    from corsi.contracts.benchmark import AdapterError, Task
    from corsi.contracts.models import FileState
    from corsi.substrate.evaluation.evaluator import _execution_result
    from corsi.substrate.metering.external_usage import UsageStats
    from corsi.substrate.preparation import PreparationContext, ScoringContext
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot

    row = {
        "instance_id": "demo__repo-1",
        "base_commit": "a" * 40,
        "repo": "demo/repo",
        "problem_statement": "Repair ordinary output formatting",
        "test_patch": "private grader patch",
    }
    workspace = {"key": "b" * 64, "sha256": "c" * 64}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            [
                dict(
                    split="test",
                    instance=row,
                    workspace_artifact=workspace,
                )
            ]
        ),
        encoding="utf-8",
    )
    cls = benchmark.SWEBench
    config = cls.resolve_config({"manifest": str(manifest)}, base_dir=tmp_path)
    prepared = cls.prepare(config, PreparationContext(tmp_path, "smoke", "prepare", None))
    assert prepared["schema_version"] == 2
    assert prepared["conditions"]["primary_metric"] == "resolved"
    task = Task(**prepared["tasks"][0])
    descriptor = {"base_commit": row["base_commit"], "artifact": workspace}
    assert prepared["conditions"]["execution"] == {
        "workspace": {"kind": "git"},
        "result": {"kind": "git_patch"},
    }
    assert task.public_input == {"prompt": row["problem_statement"]}
    assert task.execution_input == {"workspace": descriptor}
    frozen_public = dict(
        prompt=row["problem_statement"], repo=row["repo"], base_commit=row["base_commit"], swebench_workspace=descriptor
    )
    assert task.content_id == digest(encode(frozen_public))
    frozen_task = replace(task, public_input=frozen_public, execution_input=None)
    assert prepared["conditions"]["runtime_id"] == digest(
        encode(
            [
                cls.grader_id,
                prepared["private_artifacts"][0]["sha256"],
                [frozen_task.to_record()],
            ]
        )
    )
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test harness"))
    root = store.save(build_snapshot({"prompt.txt": FileState(b"Repair the formatting")}))
    context = ScoringContext(
        prepared,
        config,
        directory=tmp_path,
        run_id="smoke",
        root_id=root.snapshot_id,
    )
    grader = cls.create(prepared, context)
    expected_patch = (
        "diff --git a/example.txt b/example.txt\n--- a/example.txt\n+++ b/example.txt\n@@ -1 +1 @@\n-old\n+new\n"
    )

    def run_task(resources, prompt, working, *, ctx):
        assert ctx["repository_workspace"] == descriptor
        assert ctx["execution"] == prepared["conditions"]["execution"]
        ctx["git_patch"] = expected_patch.encode("utf-8")
        return "", [], UsageStats(prompt_tokens=7, completion_tokens=3, total_tokens=10, llm_calls=1), None

    def fake_evaluation(instance, patch, *, timeout):
        assert instance == row
        assert patch == expected_patch
        assert timeout == 10
        return dict(run_id="evaluation", resolved=1.0, status="resolved")

    target = AgentTarget.__new__(AgentTarget)
    target.directory, target.run_id = tmp_path, "smoke"
    target.execution = prepared["conditions"]["execution"]
    target.config = dict(backend="jiuwenswarm", provider="mock", max_retry_tokens=None, max_tokens=32)
    monkeypatch.setattr(
        target,
        "_model_config",
        lambda: dict(
            api_key="test-key",
            base_url="http://localhost",
            model_name="test-model",
            max_tokens=32,
        ),
    )
    monkeypatch.setattr(target, "_adapter", lambda *_: SimpleNamespace(run_task=run_task))
    monkeypatch.setenv("CORSI_EXECUTION_ID", "execute")
    execution = target.execute(root.snapshot_id, task, timeout=10)
    output = _execution_result(execution, task, root.snapshot_id, target)
    assert output["payload"]["model_patch"] == expected_patch
    assert context.read_execution_artifact(output, "git_patch") == expected_patch.encode()
    named_patch = output["result_artifacts"]["git_patch"]
    assert named_patch in output["artifacts"]

    monkeypatch.setattr(benchmark, "evaluate_patch", fake_evaluation)
    monkeypatch.setenv("CORSI_EXECUTION_ID", "grade")
    result = grader.grade(
        task,
        dict(
            output,
            payload=dict(output["payload"], model_patch="untrusted inline patch"),
        ),
        timeout=10,
    )
    assert result["scores"] == {"resolved": 1.0, "tokens": 10}
    evidence = result["artifacts"][0]["path"]
    assert evidence.startswith("grading-evidence/") and evidence.endswith("/swebench-grades/evaluation.json")
    assert (tmp_path / evidence).is_file()
    with pytest.raises(AdapterError, match="mismatched"):
        grader.grade(replace(task, repetition=1), output, timeout=10)
    with pytest.raises(AdapterError, match="mismatched"):
        grader.grade(task, dict(output, result_artifacts={}), timeout=10)
    assert grader.grade(frozen_task, dict(output, result_artifacts={}), timeout=10)["scores"] == result["scores"]

    manifest.write_text(json.dumps([dict(split="test", instance=row)]))
    with pytest.raises(ValueError, match="workspace artifact"):
        cls.prepare(config, PreparationContext(tmp_path, "smoke", "prepare", None))

    def unavailable(*args, **kwargs):
        raise DependencySetupError("dependency network unavailable")

    monkeypatch.setattr(benchmark, "evaluate_patch", unavailable)
    with pytest.raises(AdapterError, match="dependency network unavailable") as exc:
        grader.grade(task, output, timeout=10)
    assert exc.value.retryable and not exc.value.fatal and exc.value.wait == 30
