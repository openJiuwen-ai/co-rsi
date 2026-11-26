# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Release check against an installed wheel, outside every source checkout.

Set CORSI_INSTALLED_PYTHON to an interpreter built from A's lock with the wheel
installed. This test never installs packages or calls an external provider.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support.benchmark_sources import searchqa_source as searchqa_source
from tests.support.miniagent_http import provider


@pytest.mark.skipif(
    not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected"
)
def test_installed_wheel_check_prepare_relocate_run_resume(tmp_path):
    python = os.environ["CORSI_INSTALLED_PYTHON"]
    environment = dict(os.environ, PYTHONPATH="")
    environment.pop("PYTHONHOME", None)
    origin = subprocess.check_output(
        [python, "-c", "import corsi; print(corsi.__file__)"],
        cwd=tmp_path,
        env=environment,
        text=True,
    ).strip()
    assert "site-packages" in origin
    requests = []

    def transform(response):
        request = requests[-1]
        messages = request["messages"]
        text = str(messages)
        can_edit = any(
            tool["function"]["name"] == "write_file" for tool in request.get("tools", [])
        )
        choice = response["choices"][0]
        if can_edit and not any(message["role"] == "tool" for message in messages):
            choice.update(
                finish_reason="tool_calls",
                message=dict(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        dict(
                            id="edit",
                            type="function",
                            function=dict(
                                name="write_file",
                                arguments=json.dumps(
                                    dict(
                                        path="prompts/system.md",
                                        content="WHEEL_MARKER: follow the requested task format.",
                                    )
                                ),
                            ),
                        )
                    ],
                ),
            )
        elif "Analyze Train feedback" in text:
            choice["message"]["content"] = "Follow the requested output format."
        elif "WHEEL_MARKER" in text:
            answers = [
                ("18 + 24", "42"),
                ("1.25 times 2", "2.5"),
                ("9 greater than 12", "false"),
                ("person's name is Lin", '{"name":"Lin"}'),
            ]
            choice["message"]["content"] = next(
                (answer for prompt, answer in answers if prompt in text), "done"
            )
        else:
            choice["message"]["content"] = "wrong"

    def command(*arguments, env=environment):
        result = subprocess.run(
            [python, "-m", "corsi", *map(str, arguments), "--format", "json"],
            cwd=tmp_path,
            env=env,
            text=True,
            capture_output=True,
            timeout=240,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    assert command("agent", "check")["ready"]
    # Test-only material is transferred as an external Recipe, independently of the wheel.
    from tests.support.harness import prepare

    prepare(tmp_path / "prepared")
    recipes = subprocess.check_output(
        [
            python,
            "-c",
            """
from importlib.resources import files
from pathlib import Path
import sys
import yaml
from corsi.kernel.recipe import normalize_recipe
from library.catalogs import paper_artifact_registry

assert callable(paper_artifact_registry)
from library.operators._shared.ace import playbook
assert callable(playbook.split)
assert {item.name for item in files('library.operators').iterdir() if item.name.endswith('.py')} == {'__init__.py', '_artifact_task.py'}
base_path = Path(sys.argv[1])
base = yaml.safe_load(base_path.read_text())
for name in ('gepa', 'ace', 'ahe', 'opro'):
    overlay = yaml.safe_load(files('library').joinpath('recipes', name + '.yaml').read_text())
    config = dict(base, orchestrator=overlay['orchestrator'], loop={**base['loop'], **overlay['loop']})
    operators = normalize_recipe(config, base_dir=base_path.parent, components=False).config['orchestrator']['operators']
    if name == 'ahe':
        assert operators['gate']['name'] == 'AHEAttributionGate'
    print(name, len(operators))
""",
            str(tmp_path / "prepared" / "recipe.yaml"),
        ],
        cwd=tmp_path,
        env=environment,
        text=True,
    )
    assert recipes.splitlines() == ["gepa 6", "ace 4", "ahe 5", "opro 7"]
    assert (
        command("agent", "plan", "--config", "builtin:searchqa/evolution.yaml")["status"]
        == "planned"
    )
    for backend in ("codex", "dsh", "pi", "claude"):
        packed = command("agent", "plan", "--config", f"builtin:hello_world/{backend}.yaml")
        assert packed["status"] == "planned"
        assert packed["config"]["agent"]["backend"] == backend
        assert packed["config"]["mode"] == "baseline"
        assert packed["config"]["benchmark"]["counts"] == dict(train=0, val=0, test=1)
    codex_recipe = Path(__file__).resolve().parents[3] / "tests/fixtures/evolution/codex-searchqa.yaml"
    packed = command("agent", "plan", "--config", str(codex_recipe))
    assert packed["config"]["agent"]["backend"] == "codex"
    assert packed["config"]["mode"] == "evolution"
    # Planning the external Target requires /opt/corsi-backends/jiuwenswarm.
    # Loading the bundled YAML is independent of that managed environment.
    config = subprocess.check_output(
        [
            python,
            "-c",
            """
import json
from corsi.run.experiment import load_experiment
print(json.dumps(load_experiment('builtin:hello_world/jiuwenswarm.yaml')['config']))
""",
        ],
        cwd=tmp_path,
        env=environment,
        text=True,
    )
    jiuwen = json.loads(config)
    assert jiuwen["agent"]["backend"] == "jiuwenswarm"
    assert jiuwen["benchmark"]["counts"] == {"train": 0, "val": 0, "test": 1}
    assert all(
        not (Path(origin).parent / relative).exists()
        for relative in ("scenarios", "tests", "experiments")
    )
    shutil.move(tmp_path / "prepared", tmp_path / "relocated")
    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        configured = dict(
            environment,
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME=llm["model_name"],
        )
        result = command(
            "run",
            "--recipe",
            tmp_path / "relocated/recipe.yaml",
            "--output",
            tmp_path / "run",
            env=configured,
        )
        assert result["attempts"][0]["terminal"]["event"]["status"] == "promoted"
        assert result["usage"]["known_calls"] == len(requests)
        assert result["usage"]["known_tokens"] == 6 * len(requests)
        count = len(requests)
        without_credentials = {
            key: value
            for key, value in environment.items()
            if key not in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "MODEL_NAME")
        }
        assert command("run", "--resume", "--output", tmp_path / "run", env=configured) == result
        assert len(requests) == count
        assert command("report", "--output", tmp_path / "run", env=without_credentials)[
            "complete_read"
        ]


@pytest.mark.skipif(
    not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected"
)
def test_installed_wheel_runs_one_experiment_yaml(tmp_path, searchqa_source):
    import re

    import yaml

    from corsi.adapters.benchmarks.searchqa import data

    python = os.environ["CORSI_INSTALLED_PYTHON"]
    environment = dict(os.environ, PYTHONPATH="")
    environment.pop("PYTHONHOME", None)
    origin = Path(
        subprocess.check_output(
            [python, "-c", "import corsi; print(corsi.__file__)"],
            cwd=tmp_path,
            env=environment,
            text=True,
        ).strip()
    )
    assert "site-packages" in str(origin)
    source = data.definition()
    fixture_path = tmp_path / "local_data"
    fixture_path.mkdir()
    (fixture_path / "sitecustomize.py").write_text(
        "from corsi.adapters.benchmarks.searchqa import data\n"
        f"data.definition = lambda: {source!r}\n"
    )
    cache = tmp_path / "cache"
    shutil.copytree(searchqa_source, cache / source["cache_key"])
    directory = tmp_path / "standalone"
    directory.mkdir()
    path = directory / "experiment.yaml"

    def command(*args):
        run = subprocess.run(
            [python, "-m", "corsi", *map(str, args), "--format", "json"],
            cwd=directory,
            env=environment,
            capture_output=True,
            text=True,
            timeout=90,
        )
        assert run.returncode == 0, run.stderr or run.stdout
        return json.loads(run.stdout)

    config = command("agent", "plan", "--config", "builtin:searchqa/baseline.yaml")["config"]
    assert config["schema_version"] == 3
    config["mode"] = "baseline"
    config["agent"]["resources"] = "text"
    config["benchmark"]["counts"] = {"train": 1, "val": 1, "test": 1}
    target = config["agent"]["target"]
    for key in (
        "container_image",
        "enable_file_tools",
        "model_only_network",
        "trusted_model_gateway",
        "upstream_stream",
    ):
        target.pop(key, None)
    target.update(max_turns=1, max_tokens=256)
    path.write_text(yaml.safe_dump(config))
    assert list(directory.iterdir()) == [path]

    requests = []

    def answer(response):
        match = re.search(r"test question (\d+)\?", str(requests[-1]["messages"]))
        assert match
        response["choices"][0]["message"]["content"] = "alias " + match[1]

    # Subprocesses load the installed wheel with a local pin for the fixture data.
    environment["PYTHONPATH"] = str(fixture_path)
    with provider(transform=answer) as (llm, recorded):
        requests = recorded
        environment.update(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME=llm["model_name"],
        )
        root = tmp_path / "evaluated"
        result = command(
            "evaluate", "--config", path, "--output", root, "--dataset-cache", cache, "--offline"
        )
        assert result["final_complete"] and result["metrics"]["correct"] == 1
        path.unlink()
        assert command("evaluate", "--resume", "--output", root)["metrics"] == result["metrics"]
        assert len(requests) == 1
