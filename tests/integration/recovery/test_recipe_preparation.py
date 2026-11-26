# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recipe configuration, assembly and persistent execution contracts."""

import json
import os
import subprocess
import sys
import time

import pytest
import yaml

from corsi.kernel import assembly
from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.state.journal import Journal
from tests.support.recipe import journal, resolve


@pytest.mark.parametrize(
    "key", ["recipe:identity", "recipe:root", "recipe:benchmark", "recipe:prepared"]
)
@pytest.mark.usefixtures("local_component_checks")
def test_complete_results_survive_commit_interruptions(recipe_config, tmp_path, monkeypatch, key):
    recipe = resolve(recipe_config, tmp_path)
    original = Journal.put

    def interrupt(self, current, value):
        if current == key:
            raise SystemExit(79)
        return original(self, current, value)

    with monkeypatch.context() as patch:
        patch.setattr(Journal, "put", interrupt)
        with pytest.raises(SystemExit):
            with create_run(recipe, run_dir=tmp_path / "run"):
                pass
    identity_file = tmp_path / "run" / assembly._identity_path()
    if key == "recipe:identity":
        # At this checkpoint the standalone identity exists, but no archive
        # artifact references it yet. Simulate the previous writer's envelope.
        identity = json.loads(identity_file.read_bytes())
        identity["orchestrator_implementation"] = {"sha256": "0" * 64}
        for binding in identity["implementations"].values():
            binding["source_sha256"] = "1" * 64
        identity_file.write_text(json.dumps(identity))
    else:
        (tmp_path / "seed/solver.py").unlink()
    saved_identity = identity_file.read_bytes()
    with resume_run(tmp_path / "run") as run:
        assert run.root_id
        assert journal(run.directory, run.run_id).get("recipe:prepared")
    assert identity_file.read_bytes() == saved_identity
    assert len((tmp_path / "prepare.log").read_text().splitlines()) == 1


def test_real_interruption_during_preparation(recipe_config, tmp_path):
    recipe_config["evaluation"]["benchmark"]["config"]["delay"] = 60
    recipe_path = tmp_path / "recipe.yaml"
    recipe_path.write_text(yaml.safe_dump(recipe_config))
    directory = tmp_path / "run"
    code = "from corsi.kernel.recipe import load_recipe\nfrom corsi.kernel.assembly import create_run\nimport sys\nwith create_run(load_recipe(sys.argv[1]),run_dir=sys.argv[2]): pass"
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    process = subprocess.Popen(
        [sys.executable, "-c", code, str(recipe_path), str(directory)], env=env
    )
    try:
        until = time.monotonic() + 20
        while not (tmp_path / "prepare.log").exists() and time.monotonic() < until:
            assert process.poll() is None
            time.sleep(0.05)
        assert (tmp_path / "prepare.log").exists()
        process.kill()
        process.wait(timeout=10)
        from corsi.kernel.execution.supervisor import ExecutionUncertain

        executor = assembly.ProcessExecutor(directory / "executions")
        until = time.monotonic() + 10
        while True:
            try:
                executor.reconcile()
                break
            except ExecutionUncertain:
                if time.monotonic() >= until:
                    raise
                time.sleep(0.05)
        with resume_run(directory) as run:
            assert journal(directory, run.run_id).get("recipe:prepared")
        attempts = (tmp_path / "prepare.log").read_text().splitlines()
        assert len(attempts) == 2
        assert attempts[0].endswith(":0") and attempts[1].endswith(":1")
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)

@pytest.mark.parametrize("field,actual", [("record_format", "unknown"), ("schema_version", 999)])
@pytest.mark.usefixtures("local_component_checks")
def test_resume_rejects_invalid_format_without_editing_identity(recipe_config, tmp_path, field, actual):
    from corsi.run.run_format import FORMAT_FILE

    recipe = resolve(recipe_config, tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory):
        pass
    marker = directory / FORMAT_FILE
    data = json.loads(marker.read_bytes())
    data[field] = actual
    marker.write_text(json.dumps(data))
    identity = directory / assembly._identity_path()
    before = identity.read_bytes()
    with pytest.raises(assembly.RunConflict, match=rf"run-format.json.{field}: expected .* got {actual!r}"):
        with resume_run(directory):
            pytest.fail("Invalid record format reached the scheduler")
    assert identity.read_bytes() == before
