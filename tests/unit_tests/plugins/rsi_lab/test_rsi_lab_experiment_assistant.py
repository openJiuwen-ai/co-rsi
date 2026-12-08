# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise the experiment assistant through the same API as the plugin page."""

import importlib.util
import json
import time

import pytest
import yaml

from tests.support.paths import PROJECT

ENDPOINT = "/api/experiment-assistant"


@pytest.fixture
def lab(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    root = repo
    (root / "src/corsi").mkdir(parents=True)
    (root / "library").mkdir()
    experiment = root / "experiments/searchqa/pilot.yaml"
    experiment.parent.mkdir(parents=True)
    experiment.write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "name": "searchqa-pilot",
                "agent": {"backend": "liteagent"},
                "benchmark": {
                    "use": "searchqa",
                    "variant": "skillopt-hard-f1",
                    "config": {"counts": {"train": 8, "val": 4, "test": 4}},
                },
                "loop": {"max_attempts": 3, "budget": {"token_limit": 10000}},
            }
        ),
        encoding="utf-8",
    )
    paper = root / "examples/paper"
    paper.mkdir(parents=True)
    (paper / "draft.tex").write_text("Paper", encoding="utf-8")
    (paper / "rsi-lab-artifact.yaml").write_text('title: "Paper refinement"\n', encoding="utf-8")
    (paper / "recipe.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "name": "paper",
                "target": {"source": ".", "include": ["draft.tex"]},
                "surface": {"editable": ["draft.tex"]},
                "loop": {"max_attempts": 3},
            }
        ),
        encoding="utf-8",
    )
    for skill in ("corsi-experiment", "corsi-adapter"):
        folder = repo / ".agents/skills" / skill
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(skill, encoding="utf-8")

    spec = importlib.util.spec_from_file_location(
        "rsi_lab_api_assistant_test", PROJECT / "plugins/rsi-lab/tools/rsi_lab_api.py"
    )
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    launches = []

    def launch(path, payload):
        launches.append(payload)
        return {"success": True}

    monkeypatch.setattr(api.load_core(), "start_run", launch)
    monkeypatch.setattr(api.load_core(), "_check_yaml_schema", lambda *args, **kwargs: {})

    def request(verb, **payload):
        return api.dispatch(verb, ENDPOINT, body=payload, default_root=str(root))

    def agent_returns(plan, previous=None):
        def native(directory, port, *, action="run"):
            assert port == 19000
            workspace = directory / "workspace"
            assert (workspace / ".agents/skills/corsi-experiment/SKILL.md").is_file()
            data = json.loads((workspace / "catalog.json").read_text(encoding="utf-8"))
            assert {"experiments/searchqa/pilot.yaml", "artifact:paper"} == {row["path"] for row in data["templates"]}
            text = (directory / "request.txt").read_text(encoding="utf-8")
            if previous is None:
                assert action == "run" and "测试请求" in text
                (directory / "native-session.json").write_text(
                    json.dumps({"project_id": "test-project", "session_id": "test-session"}),
                    encoding="utf-8",
                )
                output = "plan.json"
            else:
                assert action == "revise" and directory.name == previous["id"] and "改轮数" in text
                output = f"plan-v{previous['revision'] + 1}.json"
                assert output in text
            (workspace / output).write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            return 0

        monkeypatch.setattr(api._dataset_module(), "launch_native_chat", native)
        initial = (
            request("POST", action="plan", prompt="测试请求：计划跑一轮。")
            if previous is None
            else request(
                "POST",
                action="plan",
                prompt="改轮数为两轮",
                id=previous["id"],
                revision=previous["revision"],
            )
        )
        assert initial["status"] == "planning", initial
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            result = request("GET", id=initial["id"])
            assert result["success"], result
            if result["status"] != "planning":
                return result
            time.sleep(0.02)
        pytest.fail("assistant did not finish planning")

    return root, launches, request, agent_returns


@pytest.mark.parametrize(
    "base,target", [("experiments/searchqa/pilot.yaml", "harness"), ("artifact:paper", "artifact")]
)
def test_only_a_reviewed_assistant_plan_can_launch(lab, base, target):
    root, launches, request, agent_returns = lab
    reviewed = agent_returns({"base": base, "max_attempts": 1, "token_limit": 25000})
    assert reviewed["status"] == "review", reviewed
    assert reviewed["summary"]["optimization_object"] == target
    assert reviewed["summary"]["max_attempts"] == 1
    assert reviewed["summary"]["token_limit"] == 25000
    assert "max_attempts: 1" in reviewed["preview"]
    assert not launches
    assert not list((root / "experiments").glob("rsi-lab/*.yaml"))
    assert not request("POST", action="start", id=reviewed["id"])["success"]
    started = request("POST", action="start", id=reviewed["id"], confirm=True)
    assert started["status"] == "started", started
    assert launches[0]["confirm"] and not launches[0]["dry_run"]
    assert launches[0]["run_name"] == started["run_name"]
    again = request("POST", action="start", id=reviewed["id"], confirm=True)
    assert started == again
    assert len(launches) == 1


def test_changes_to_the_template_require_a_new_review(lab):
    root, launches, request, agent_returns = lab
    reviewed = agent_returns({"base": "experiments/searchqa/pilot.yaml", "max_attempts": 1})
    experiment = root / "experiments/searchqa/pilot.yaml"
    config = yaml.safe_load(experiment.read_text(encoding="utf-8"))
    config["loop"]["budget"]["token_limit"] = 20000
    experiment.write_text(yaml.safe_dump(config), encoding="utf-8")
    rejected = request("POST", action="start", id=reviewed["id"], confirm=True)
    assert not rejected["success"] and "已变化" in rejected["error"]
    assert not launches


def test_feedback_reuses_the_native_task_and_invalidates_the_old_review(lab):
    _, launches, request, agent_returns = lab
    original = agent_returns({"base": "experiments/searchqa/pilot.yaml", "max_attempts": 1})
    assert original["can_revise"]
    revised = agent_returns({"base": "experiments/searchqa/pilot.yaml", "max_attempts": 2}, original)
    assert revised["id"] == original["id"]
    assert revised["revision"] == 2
    assert revised["summary"]["max_attempts"] == 2
    old = request("POST", action="start", id=original["id"], revision=1, confirm=True)
    assert not old["success"] and not launches
    started = request("POST", action="start", id=revised["id"], revision=2, confirm=True)
    assert started["status"] == "started"
    assert launches[0]["run_name"].endswith("-v2")
