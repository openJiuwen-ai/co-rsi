# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from tests.support.advanced_operators import advanced_config
from tests.support.recipe import journal

pytestmark = pytest.mark.usefixtures("local_component_checks")


@pytest.mark.parametrize("crash_at", ["diagnose:saved", "probe:saved"])
def test_advanced_recipe_real_processes_resume_without_duplicate_usage(
    recipe_config, tmp_path, crash_at
):
    config = advanced_config(recipe_config)
    recipe = normalize_recipe(config, base_dir=tmp_path)
    directory = tmp_path / "run"
    crashed = False

    def checkpoint(label):
        nonlocal crashed
        if label == crash_at and not crashed:
            crashed = True
            raise RuntimeError("simulated interruption")

    with create_run(recipe, run_dir=directory) as run:
        run._kernel.checkpoint = checkpoint
        run_id = run.run_id
        if crash_at:
            with pytest.raises(RuntimeError, match="simulated interruption"):
                run.run()
        else:
            result = run.run()
    with resume_run(directory) as run:
        result = run.run()
    assert result["attempts"][0]["terminal"]["event"]["status"] == "promoted"
    assert result["usage"]["known_tokens"] == 60
    calls = [
        json.loads(line) for line in (directory / "target-calls.jsonl").read_text().splitlines()
    ]
    assert len(calls) == 6  # baseline, rollout, two probes, two formal Gate evaluations
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 2
    records = journal(directory, run_id)
    stage = records.get("attempt-0:diagnose")
    assert stage is not None
    with resume_run(directory) as run:
        assert run.run() == result
    assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 6
