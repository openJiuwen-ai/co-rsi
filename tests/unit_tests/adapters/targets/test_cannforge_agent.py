# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""CannforgeAgent boundary: seed snapshot, stub project, cannforge invocation."""

import json
import os

import pytest

from adapters.benchmarks.cannbench.benchmark import CannBench
from adapters.targets.cannbench.cannforge import CannforgeAgent, _project_directory, _slug
from corsi.adapters.shared.project_bundle import digest
from corsi.contracts.benchmark import Task
from corsi.contracts.models import FileState
from corsi.substrate.configuration import ConfigurationError
from corsi.substrate.evaluation.evaluator import _execution_result
from corsi.substrate.preparation import ScoringContext
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot


def write_operator(root, level, name):
    directory = root / "cann-bench" / "tasks" / f"level{level}" / name
    directory.mkdir(parents=True)
    (directory / "proto.yaml").write_text(
        f"operator:\n  name: {name.capitalize()}\n  category: math\n  difficulty: L{level}\n",
        encoding="utf-8",
    )
    (directory / "desc.md").write_text("# spec\n", encoding="utf-8")
    return directory


@pytest.fixture
def dataset(tmp_path):
    root = tmp_path / "data"
    write_operator(root, 1, "exp")
    write_operator(root, 1, "swi_glu")
    return root


@pytest.fixture
def scene(dataset, tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    seed = tmp_path / "seed"
    seed.mkdir()
    (seed / "brief.md").write_text("# brief\n保持命令可复现。\n", encoding="utf-8")
    store = SnapshotStore(run_dir, FileRules(lambda path: path == "brief.md", "seed"))
    root = store.save(build_snapshot({"brief.md": FileState((seed / "brief.md").read_bytes())}))
    benchmark_config = CannBench.resolve_config(
        {
            "variant": "operator-split",
            "dataset_root": str(dataset),
            "levels": [1],
            "gate": 1,
            "mode": "stub",
        },
        base_dir=None,
    )
    prepared = CannBench.prepare(benchmark_config, None)
    benchmark = CannBench.create(
        prepared,
        ScoringContext(
            prepared,
            benchmark_config,
            directory=run_dir,
            run_id="run-1",
            root_id=root.snapshot_id,
        ),
    )
    task = Task(**next(item for item in prepared["tasks"] if item["split"] == "val"))
    return dict(
        run_dir=run_dir,
        root=root,
        task=task,
        benchmark=benchmark,
        conditions=prepared["conditions"],
    )


def stub_target(scene, tmp_path, **overrides):
    config = dict(dataset_root=str(tmp_path / "data"), mode="stub", timeout=60)
    config.update(overrides)
    normalized = CannforgeAgent.normalize_config(config, base_dir=None)
    runtime = dict(
        directory=str(scene["run_dir"]),
        run_id="run-1",
        conditions=scene["conditions"]["execution"],
        evaluation_conditions={k: scene["conditions"][k] for k in ("grader_id", "runtime_id", "metrics")},
    )
    return CannforgeAgent.from_runtime(normalized, runtime)


def test_config_requires_agent_essentials(tmp_path):
    with pytest.raises(ConfigurationError):
        CannforgeAgent.normalize_config({}, base_dir=None)
    with pytest.raises(ConfigurationError):
        CannforgeAgent.normalize_config({"dataset_root": str(tmp_path), "mode": "agent"}, base_dir=None)
    with pytest.raises(ConfigurationError):
        CannforgeAgent.normalize_config({"dataset_root": str(tmp_path), "mode": "other"}, base_dir=None)
    with pytest.raises(ConfigurationError):
        CannforgeAgent.normalize_config({"dataset_root": str(tmp_path), "mode": "stub", "rounds": 0}, base_dir=None)
    with pytest.raises(ConfigurationError):
        CannforgeAgent.normalize_config({"dataset_root": str(tmp_path), "mode": "stub", "attempts": 9}, base_dir=None)
    with pytest.raises(ConfigurationError):
        CannforgeAgent.normalize_config({"dataset_root": str(tmp_path), "mode": "stub", "unknown": 1}, base_dir=None)
    config = CannforgeAgent.normalize_config(
        {"dataset_root": str(tmp_path), "mode": "agent", "rsi_root": str(tmp_path / "rsi")},
        base_dir=None,
    )
    assert config["rsi_root"] == str((tmp_path / "rsi").resolve())


def test_from_runtime_rejects_changed_dataset_revision(scene, tmp_path):
    config = CannforgeAgent.normalize_config({"dataset_root": str(tmp_path / "data"), "mode": "stub"}, base_dir=None)
    runtime = dict(
        directory=str(scene["run_dir"]),
        run_id="run-1",
        conditions=scene["conditions"]["execution"],
        evaluation_conditions={k: scene["conditions"][k] for k in ("grader_id", "runtime_id", "metrics")},
    )
    assert CannforgeAgent.from_runtime(config, runtime)
    with pytest.raises(ValueError):
        CannforgeAgent.from_runtime(
            config,
            dict(runtime, conditions={"adapter": "cannforge-agent-v1", "dataset_revision": "stale"}),
        )


def test_stub_execution_produces_a_gradable_project(scene, tmp_path):
    target = stub_target(scene, tmp_path)
    result = target.execute(scene["root"].snapshot_id, scene["task"], timeout=60)
    assert result["status"] == "completed" and result["elapsed"] >= 0
    output = result["output"]
    assert (output["task_id"], output["content_id"], output["repetition"]) == (
        scene["task"].task_id,
        scene["task"].content_id,
        0,
    )
    bundle = scene["run_dir"] / output["project"]["path"]
    assert digest(bundle.read_bytes()) == output["project"]["sha256"]
    evidence = scene["run_dir"] / output["evidence"]["path"]
    assert json.loads(evidence.read_bytes())["agent_mode"] == "stub"

    grade = grade_cannforge(scene, target, result)
    assert grade["scores"]["correct"] == 1.0
    assert grade["scores"]["score"] > 0


def test_brief_changes_the_stub_project_digest(scene, tmp_path):
    target = stub_target(scene, tmp_path)
    first = target.execute(scene["root"].snapshot_id, scene["task"], timeout=60)
    store = SnapshotStore(scene["run_dir"], FileRules(lambda path: path == "brief.md", "seed"))
    edited = store.save(build_snapshot({"brief.md": FileState(b"# brief\nnew harness text\n")}))
    second = target.execute(edited.snapshot_id, scene["task"], timeout=60)
    assert first["output"]["project"]["sha256"] != second["output"]["project"]["sha256"]


def test_missing_brief_fails_without_side_effects(scene, tmp_path):
    store = SnapshotStore(scene["run_dir"], FileRules(lambda path: True, "any"))
    other = store.save(build_snapshot({"other.md": FileState(b"x")}))
    target = stub_target(scene, tmp_path)
    with pytest.raises(ValueError):
        target.execute(other.snapshot_id, scene["task"], timeout=60)


def test_slug_matches_the_rsiagent_slug_rule():
    assert _slug("level1/swi_glu") == "level1-swi_glu"
    assert _slug("level2/exp") == "level2-exp"


def test_project_directory_prefers_the_shallowest_slug_match(tmp_path):
    artifacts = tmp_path / ".rsi" / "experiments" / "exp-1" / "artifacts"
    (artifacts / "nested" / "level1-exp" / "deeper").mkdir(parents=True)
    (artifacts / "level1-exp").mkdir()
    found = _project_directory(tmp_path, "exp-1", "level1/exp")
    assert found == artifacts / "level1-exp"
    assert _project_directory(tmp_path, None, "level1/exp") is None
    assert _project_directory(tmp_path, "missing", "level1/exp") is None


@pytest.mark.skipif(os.name != "posix", reason="POSIX shell shim")
def test_agent_mode_drives_the_outer_script(scene, tmp_path, dataset):
    project = "$ws/.rsi/experiments/exp-1/artifacts/exp-1/level1-exp"
    summary = '{"experimentId":"exp-1","slots":[{"task":"level1/exp","passed":["M0"]}]}'
    shim = tmp_path / "node"
    shim.write_text(
        "#!/bin/sh\n"
        "while [ $# -gt 0 ]; do\n"
        '  case "$1" in\n'
        '    --workspace) ws="$2"; shift 2;;\n'
        '    --json-out) out="$2"; shift 2;;\n'
        "    *) shift;;\n"
        "  esac\n"
        "done\n"
        f'mkdir -p "{project}"\n'
        f'printf "kernel\\n" > "{project}/main.cpp"\n'
        f"cat > \"$out\" <<'JSON'\n{summary}\nJSON\n"
        "echo EXPERIMENT_ID=exp-1\n",
        encoding="utf-8",
    )
    shim.chmod(0o755)
    rsi_root = tmp_path / "rsi"
    rsi_root.mkdir()
    config = CannforgeAgent.normalize_config(
        {
            "dataset_root": str(dataset),
            "rsi_root": str(rsi_root),
            "mode": "agent",
            "node": str(shim),
            "rounds": 1,
            "timeout": 120,
        },
        base_dir=None,
    )
    target = CannforgeAgent.from_runtime(
        config,
        dict(
            directory=str(scene["run_dir"]),
            run_id="run-1",
            conditions=scene["conditions"]["execution"],
            evaluation_conditions={k: scene["conditions"][k] for k in ("grader_id", "runtime_id", "metrics")},
        ),
    )
    result = target.execute(scene["root"].snapshot_id, scene["task"], timeout=120)
    assert result["status"] == "completed"
    output = result["output"]
    assert output["experiment_id"] == "exp-1"
    assert output["slots"][0]["passed"] == ["M0"]
    assert grade_cannforge(scene, target, result)["scores"]["correct"] == 1.0
    assert (scene["run_dir"] / output["project"]["path"]).is_file()


@pytest.mark.skipif(os.name != "posix", reason="POSIX shell shim")
def test_agent_mode_without_artifacts_reports_failure(scene, tmp_path, dataset):
    shim = tmp_path / "node"
    shim.write_text("#!/bin/sh\necho EXPERIMENT_ID=exp-2\nexit 0\n", encoding="utf-8")
    shim.chmod(0o755)
    rsi_root = tmp_path / "rsi"
    rsi_root.mkdir()
    config = CannforgeAgent.normalize_config(
        {
            "dataset_root": str(dataset),
            "rsi_root": str(rsi_root),
            "mode": "agent",
            "node": str(shim),
            "timeout": 120,
        },
        base_dir=None,
    )
    target = CannforgeAgent.from_runtime(
        config,
        dict(
            directory=str(scene["run_dir"]),
            run_id="run-1",
            conditions=scene["conditions"]["execution"],
            evaluation_conditions={k: scene["conditions"][k] for k in ("grader_id", "runtime_id", "metrics")},
        ),
    )
    result = target.execute(scene["root"].snapshot_id, scene["task"], timeout=120)
    assert result["status"] == "failed"
    assert "no operator directory" in result["output"]["reason"]
    grade = grade_cannforge(scene, target, result)
    assert grade["scores"] == {"correct": 0.0, "score": 0.0}
    evidence = scene["run_dir"] / result["output"]["evidence"]["path"]
    assert evidence.is_file()


def grade_cannforge(scene, target, receipt):
    task = scene["task"]
    scoring = _execution_result(receipt, task, scene["root"].snapshot_id, target)
    assert scoring["snapshot_id"] == scene["root"].snapshot_id
    return scene["benchmark"].grade(task, scoring, timeout=60)
