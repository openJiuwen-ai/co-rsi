# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise Artifact through the plugin API and the real Recipe subprocess."""

import importlib.util
import json

import pytest
import yaml

from corsi.kernel.registry import builtin_registry
from tests.support.paths import PROJECT


@pytest.fixture
def artifact_api():
    script = PROJECT / "plugins/rsi-lab/tools/rsi_lab_api.py"
    spec = importlib.util.spec_from_file_location("artifact_api_test", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_werewolf_catalog_and_group_preview_preserve_native_roles(artifact_api):
    core = artifact_api.load_core()
    rows, warnings = core.list_artifact_templates(PROJECT)
    task = next(row for row in rows if row["path"] == "artifact:werewolf_arena")
    assert task["optimization_objects"] == ["harness"]
    assert task["configuration_kind"] == "file_recipe"
    assert len(task["task_agents"]) == len(task["editable_files"]) == 6
    assert "artifact_single_agent" in task["operator_choices"]["optimize"]
    result = artifact_api.dispatch(
        "POST",
        "/api/experiment",
        body=dict(
            root=str(PROJECT),
            base=task["path"],
            name="werewolf-preview-only",
            optimization_object="harness",
            method="artifact_group",
            action="preview-yaml",
        ),
    )
    assert result["success"], result
    recipe = yaml.safe_load(result["content"])
    flow = recipe["orchestrator"]
    assert flow["config"]["rollout_workers"] == 4
    assert flow["config"]["optimization_workers"] == 6
    assert flow["config"]["persistent_sessions"] is False
    roles = flow["operators"]["optimize"]["config"]["role_agents"]
    assert len(roles) == 6
    assert sum("jiuwenswarm" in role["args"] for role in roles.values()) == 2
    assert sum("liteagent" in role["args"] for role in roles.values()) == 2
    assert sum("codex" in role["args"] for role in roles.values()) == 2
    assert flow["operators"]["gate"]["config"]["criteria"][0]["metric"] == "{agent}.balanced_win_rate"
    _, _, manifest = core._artifact_template(PROJECT, task["path"])
    manifest = core._artifact_method_manifest(PROJECT, manifest, "artifact_group")
    assert manifest["run_paths"] == {}
    assert manifest["runtime_python"] == "/opt/corsi-env/bin/python"


def test_operator_catalog_lists_every_registered_operator_in_supported_stages(artifact_api):
    catalog = artifact_api.dispatch("GET", "/api/bootstrap", query={"refresh": "true"}, default_root=str(PROJECT))
    stages = {"select", "rollout", "diagnose", "optimize", "filter", "gate"}
    expected = {(entry.stage, entry.name): entry for entry in builtin_registry().list() if entry.stage in stages}
    rows = catalog["operators"]
    keys = [(row["stage"], row["name"]) for row in rows]
    assert len(set(keys)) == len(keys)
    registered = {(row["stage"], row["name"]): row for row in rows if row["registered"]}
    assert registered.keys() == expected.keys()
    for key, row in registered.items():
        entry = expected[key]
        assert row["file"] == entry.module.rsplit(".", 1)[-1] + ".py"
        assert row["class"] == entry.implementation
    for key in (
        ("diagnose", "artifact_agent_diagnoser"),
        ("optimize", "artifact_agent"),
        ("optimize", "artifact_single_agent"),
    ):
        assert registered[key]["summary"]


def test_paper_form_allows_stage_replacement_and_narrows_scope(artifact_api):
    def request(method, route, **payload):
        return artifact_api.dispatch(method, route, body=payload, default_root=str(PROJECT))

    form = dict(
        base="artifact:paper_refinement",
        name="paper-custom",
        optimization_object="artifact",
        action="preview-yaml",
    )
    catalog = request("GET", "/api/bootstrap")
    template = next(row for row in catalog["experiments"] if row["path"] == form["base"])
    assert "latest_accepted" in template["operator_choices"]["select"]
    assert "sections/introduction.tex" in template["editable_files"]
    assert "refs.bib" not in template["editable_files"]
    assert "evidence/numbers.json" not in template["editable_files"]
    files = ["sections/introduction.tex", "sections/conclusion.tex"]
    preview = request(
        "POST",
        "/api/experiment",
        **form,
        operators={"select": "latest_accepted"},
        editable_paths=files,
    )
    assert preview["preview"], preview
    recipe = yaml.safe_load(preview["content"])
    assert recipe["orchestrator"]["operators"]["filter"]["config"]["parameters"]["cache_dir"] == "paper-cache"
    assert recipe["orchestrator"]["operators"]["select"] == {"use": "latest_accepted"}
    assert recipe["orchestrator"]["operators"]["gate"]["use"] == "task_function_gate"
    assert recipe["evaluation"]["pairwise"]["name"] == "PaperPairwiseEvaluator"
    assert recipe["scope"]["editable"] == files
    assert {"evidence/**", "refs.bib", "main.tex", "sections/method.tex"} <= set(recipe["scope"]["readonly"])
    assert not set(files).intersection(recipe["scope"]["readonly"])
    for invalid in (["refs.bib"], ["evidence/numbers.json"], ["sections/*.tex"], ["../main.tex"]):
        assert request("POST", "/api/experiment", **form, editable_paths=invalid)["code"] == "SCOPE_NOT_ALLOWED"
    assert request("POST", "/api/experiment", **form, editable_paths=[])["code"] == "SCOPE_REQUIRED"
    assert (
        request("POST", "/api/experiment", **form, operators={"select": "resource_guard"})["code"] == "OPERATOR_UNKNOWN"
    )
    default = request("POST", "/api/experiment", **form)
    assert default["surface"]["editable"] == ["main.tex", "sections/*.tex"]


@pytest.mark.parametrize("line_ending", ["", "\n", "\r\n"])
@pytest.mark.parametrize("parallel", [False, True])
def test_cannbench_choices_survive_preview_save_and_launch(artifact_api, tmp_path, monkeypatch, line_ending, parallel):
    core = artifact_api.load_core()
    runner = core._cannbench_runner()
    monkeypatch.setattr(core, "local_runs_dir", lambda root: tmp_path / "runs")
    form = dict(
        root=str(PROJECT),
        base="artifact:cannbench_operator",
        name="generic-cann",
        optimization_object="artifact",
        operators={"select": "latest_accepted", "diagnose": "artifact_agent_diagnoser", "optimize": "artifact_agent"},
    )
    if parallel:
        form.update(method="tree_exploration", operators={}, exploration_workers=6, evaluation_workers=2)
    catalog = runner.catalog(core, PROJECT, form["base"], dict(title="CANN", description="source"), check_image=False)
    assert "artifact_agent" in catalog["operator_choices"]["optimize"]
    preview = artifact_api.dispatch("POST", "/api/experiment", body=dict(form, action="preview-yaml"))
    assert preview["success"], preview
    values = yaml.safe_load(preview["content"])
    assert values["operators"]["select"] == ("batch_function_selector" if parallel else "latest_accepted")
    assert artifact_api.dispatch("POST", "/api/experiment", body=form)["success"]
    descriptor = core._read_json(core._artifact_descriptor(PROJECT, form["name"]))
    assert descriptor["overrides"] == values
    grading = tmp_path / "grading.yaml"
    grading.write_text("eval:\n  timeout: 10\n", encoding="utf-8")
    paths = {"GRADING_CONFIG": grading}
    monkeypatch.setattr(runner, "profile", lambda runtime: (paths, [], "test-secret"))
    image = "sha256:" + "a" * 64
    monkeypatch.setattr(core, "docker_text", lambda *a, **k: image + line_ending)
    monkeypatch.setattr(core, "execution_state", lambda *a, **k: dict(status="exited"))
    calls = []
    monkeypatch.setattr(core, "launch_pipeline", lambda *args: calls.append(args))
    run_root = tmp_path / "runs/generic-cann"
    result = runner.start(
        core,
        PROJECT,
        PROJECT,
        run_root,
        "generic-cann",
        "artifact:generic-cann",
        descriptor,
        dict(title="CANN"),
        dict(dry_run=False),
    )
    assert result["success"] and len(calls) == 1
    selected = json.loads((run_root / "input/operators.json").read_text())
    assert selected == values["operators"]
    argv = calls[0][2][0]["argv"]
    assert argv[-5] == image
    assert argv[argv.index("--memory") + 1] == "8g"
    runtime_settings = core._read_json(run_root / "input/runtime-settings.json")
    assert runtime_settings["optimization_flow"] == ("tree_exploration" if parallel else "default")
    if parallel:
        assert runtime_settings["exploration_workers"] == 6
        assert runtime_settings["evaluation_workers"] == 2
    assert any("/inputs/runtime-settings.json" in arg for arg in argv)
    assert core._read_json(run_root / "input/artifact.json")["image"] == image
    assert any(
        "containers/cannbench/launch.py,target=/usr/local/libexec/corsi-launch.py,readonly" in arg.replace("\\", "/")
        for arg in argv
    )
    assert any(
        "examples/__init__.py,target=/opt/corsi/examples/__init__.py,readonly" in arg.replace("\\", "/") for arg in argv
    )
    assert any("/inputs/operators.json" in arg for arg in argv)
    invalid = artifact_api.dispatch(
        "POST", "/api/experiment", body=dict(form, action="preview-yaml", operators={"diagnose": "raw_passthrough"})
    )
    assert invalid["success"] is not parallel


def test_tetris_generic_parameters_survive_catalog_preview_save_and_plan(artifact_api, tmp_path, monkeypatch):
    core = artifact_api.load_core()
    monkeypatch.setattr(core, "local_runs_dir", lambda root: tmp_path / "runs")
    monkeypatch.setattr(core, "docker_text", lambda *args, **kwargs: "sha256:test-image")
    catalog, warnings = core.list_artifact_templates(PROJECT)
    task = next(row for row in catalog if row["path"] == "artifact:tetris_group")
    assert "artifact_single_agent" in task["operator_choices"]["optimize"]
    preset = core.artifact_method(PROJECT, "artifact_group")
    binding = preset["orchestrator"]["operators"]["optimize"]
    assert binding["use"] == "artifact_single_agent"
    assert binding["config"]["session"]["enabled"] is True
    assert task["operator_choices"]["diagnose"] == []
    assert len(task["task_agents"]) == 6 and len(task["editable_files"]) == 6
    form = dict(
        root=str(PROJECT),
        base=task["path"],
        name="tetris-form-test",
        optimization_object="artifact",
        method="artifact_group",
        max_attempts=2,
        max_operator_calls=6,
        max_active_workers=12,
        orchestrator_config=dict(optimization_workers=3),
        operator_configs=dict(optimize=dict(timeout=1850)),
    )
    preview = artifact_api.dispatch("POST", "/api/experiment", body=dict(form, action="preview-yaml"))
    assert preview["success"], preview
    recipe = yaml.safe_load(preview["content"])
    assert recipe["orchestrator"]["config"]["optimization_workers"] == 3
    assert recipe["orchestrator"]["operators"]["optimize"]["config"]["timeout"] == 1850
    private = recipe["orchestrator"]["operators"]["optimize"]["config"]
    assert "session" not in private
    assert private["history_directory"].endswith("tetris-history")
    assert artifact_api.dispatch("POST", "/api/experiment", body=form)["success"]
    env_file = tmp_path / "model.env"
    env_file.write_text("MODEL_NAME=test-model\nOPENAI_API_KEY=test-key\nOPENAI_BASE_URL=http://unused.invalid\n")
    commands, saved, _ = core._artifact_pipeline(
        PROJECT, tmp_path / "runs/new-tetris", "artifact:tetris-form-test", env_file, False
    )
    actual = saved["recipe"]
    assert actual["loop"]["max_attempts"] == 2 and actual["loop"]["concurrency"]["max_active_workers"] == 12
    assert actual["orchestrator"]["config"]["optimization_workers"] == 3
    config = actual["orchestrator"]["operators"]["optimize"]["config"]
    assert config["timeout"] == 1850 and config["history_directory"] == "/work/tetris-history"
    assert "session" not in config
    assert config["agent"]["model"] == "test-model"
    assert actual["target"]["source"].startswith("/rsi-platform/") and len(commands) == 2


def test_group_curves_use_each_round_parent_for_rejected_and_failed_roles(artifact_api):
    records = artifact_api.load_core().records
    evaluations = [
        dict(evaluation_id="baseline", metrics={"a.rank": 3.5, "b.rank": 3.5}),
        dict(evaluation_id="attempt-0-agent-a:group-val", metrics={"a.rank": 1.5}),
        dict(evaluation_id="attempt-0-agent-b:group-val", metrics={"b.rank": 5.0}),
        dict(evaluation_id="attempt-1-group:baseline", metrics={"a.rank": 2.0, "b.rank": 4.0}),
    ]
    rounds = [
        dict(round=0, decisions={"a": dict(status="promoted"), "b": dict(status="rejected_gate")}),
        dict(round=1, decisions={"a": dict(status="failed"), "b": dict(status="no_change")}),
    ]
    curves = records.group_series(evaluations, rounds, "a.rank")
    assert [[p["score"] for p in row["points"]] for row in curves] == [
        [3.5, 1.5, 2.0],
        [3.5, 3.5, 4.0],
    ]
    assert curves[1]["points"][1]["candidate_score"] == 5.0


def test_paper_preview_reads_filter_build_parameters(artifact_api, tmp_path):
    core = artifact_api.load_core()
    directory = tmp_path / "input"
    directory.mkdir()
    parameters = dict(image="tex:test", main="draft.tex", build_timeout=25, cache_dir="custom")
    recipe = dict(orchestrator=dict(operators=dict(filter=dict(config=dict(parameters=parameters)))))
    (directory / "recipe.yaml").write_text(yaml.safe_dump(recipe), encoding="utf-8")
    assert core._paper_build_config(tmp_path) == dict(
        image="tex:test",
        main="draft.tex",
        timeout=25,
        cache_dir=tmp_path / "custom",
    )


def test_paper_artifacts_skip_malformed_archive_lines(artifact_api, tmp_path):
    from corsi.contracts.models import FileState
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot

    for directory in ("examples", "src/corsi", "library"):
        (tmp_path / directory).mkdir(parents=True)
    run = tmp_path / "local_runs/paper/run"
    (run.parent / "logs").mkdir(parents=True)
    store = SnapshotStore(run, FileRules(lambda _: True, "test"))
    before_snapshot = store.save(build_snapshot({"main.tex": FileState(b"draft\n")}))
    after_snapshot = store.save(build_snapshot({"main.tex": FileState(b"revised\n")}, parent=before_snapshot))
    before, after = before_snapshot.snapshot_id, after_snapshot.snapshot_id

    def snapshot_event(snapshot_id):
        return json.dumps(
            {
                "event": {
                    "kind": "snapshot_recorded",
                    "record_id": snapshot_id,
                    "snapshot": {"snapshot_id": snapshot_id},
                }
            }
        )

    (run / "archive.jsonl").write_text(
        "\n".join(
            [
                snapshot_event(before),
                "{invalid",
                '[{"event": {}}]',
                '{"event": ["legacy"]}',
                '{"version": 1}',
                snapshot_event(after),
                "",
            ]
        ),
        encoding="utf-8",
    )

    response = artifact_api.dispatch(
        "GET", "/api/artifact", query={"root": str(tmp_path), "name": "paper", "view": "list"}
    )
    assert response["success"], response
    assert [item["id"] for item in response["snapshots"]] == [before, after]
    assert [item["file_count"] for item in response["snapshots"]] == [1, 1]
    assert response["snapshots"][1]["changes"] == [{"path": "main.tex", "kind": "modified", "added": 1, "removed": 1}]


def test_single_method_preserves_task_protocols(artifact_api):
    core = artifact_api.load_core()
    methods = core.list_method_templates(PROJECT)
    assert next(m for m in methods if m["id"] == "artifact_single")["operators"]["optimize"] == "artifact_agent"
    result = artifact_api.dispatch(
        "POST",
        "/api/experiment",
        body=dict(
            root=str(PROJECT),
            base="artifact:paper_refinement",
            name="single-parity-preview",
            method="artifact_single",
            optimization_object="artifact",
            action="preview-yaml",
        ),
    )
    assert result["success"], result
    recipe = yaml.safe_load(result["content"])
    baseline, _ = core._load_artifact_template(PROJECT / "examples/paper_refinement/rsi-lab-artifact.yaml")
    original = core._artifact_recipe(
        baseline, core._load_artifact_template(PROJECT / "examples/paper_refinement/rsi-lab-artifact.yaml")[1], {}
    )
    assert recipe["evaluation"] == original["evaluation"]
    bindings = recipe["orchestrator"]["operators"]
    assert bindings["filter"]["use"] == "task_function_filter"
    assert bindings["filter"]["config"]["parameters"]["max_diff_ratio"] == 0.3
    assert bindings["gate"]["use"] == "task_function_gate"
    assert bindings["gate"]["config"]["function"]["module"] == "examples.paper_refinement.src.gate"
    # Selecting the existing method preserves its task-owned stage bindings.
    for stage in ("diagnose", "optimize"):
        assert bindings[stage] == original["orchestrator"]["operators"][stage]
    runner = core._cannbench_runner()
    value = runner.configuration(core, PROJECT, dict(method="artifact_single"))
    assert value["operators"]["diagnose"] == "artifact_agent_diagnoser"
    assert value["operators"]["optimize"] == "artifact_agent"
    assert runner.OPERATORS["gate"] == "task_function_gate"


@pytest.mark.parametrize("explore,evaluate", [(4, 4), (2, 1), (6, 3)])
def test_cann_parallel_method_preserves_counts_and_generic_bindings(artifact_api, explore, evaluate):
    core = artifact_api.load_core()
    runner = core._cannbench_runner()
    method = next(m for m in core.list_method_templates(PROJECT) if m["id"] == "tree_exploration")
    assert method["operators"]["diagnose"] == "artifact_joint_agent_diagnoser"
    preview = artifact_api.dispatch(
        "POST",
        "/api/experiment",
        body=dict(
            root=str(PROJECT),
            base="artifact:cannbench_operator",
            name="parallel-preview",
            method="tree_exploration",
            action="preview-yaml",
            exploration_workers=explore,
            evaluation_workers=evaluate,
        ),
    )
    assert preview["success"], preview
    settings = yaml.safe_load(preview["content"])
    assert settings["optimization_flow"] == "tree_exploration"
    assert settings["exploration_workers"] == explore
    assert settings["evaluation_workers"] == evaluate
    assert settings["operators"] == runner.PARALLEL_OPERATORS
    assert settings["memory_mb"] == 8192
    for invalid in (0, -1, True, "4"):
        with pytest.raises(core.LabError):
            runner.configuration(core, PROJECT, dict(method="tree_exploration", exploration_workers=invalid))


def test_cann_runtime_forwards_custom_parallel_counts_and_preserves_resume(artifact_api):
    import sys

    sys.path.insert(0, str(PROJECT / "plugins/rsi-lab/tools"))
    try:
        from rsi_lab_cannbench_runtime import run_command

        settings = dict(optimization_flow="tree_exploration", exploration_workers=6, evaluation_workers=2)
        command = run_command("run", "1", settings, True)
        assert command[command.index("--exploration-workers") + 1] == "6"
        assert command[command.index("--evaluation-workers") + 1] == "2"
        assert "--operators-config" in command
        assert "--optimization-flow" not in run_command("resume", "1", settings, True)
    finally:
        sys.path.pop(0)
    core = artifact_api.load_core()
    phase = core._phase(
        PROJECT,
        None,
        "running",
        dict(
            optimization_flow="tree_exploration",
            attempt_order=["attempt-0-selection", "attempt-0-branch-0", "attempt-0-branch-1", "attempt-0-diagnosis"],
            calls=[dict(call_id="joint", stage="diagnose")],
        ),
        {},
    )
    assert phase["attempts_started"] == 1
    assert "诊断" in phase["label"]
