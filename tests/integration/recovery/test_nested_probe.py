# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.reporting import read_report
from tests.support.paths import PROJECT


@pytest.fixture
def gepa_config(recipe_config, tmp_path):
    config = recipe_config
    overlay = yaml.safe_load((PROJECT / "library/recipes/gepa.yaml").read_text())
    config["orchestrator"] = overlay["orchestrator"]
    config["orchestrator"]["config"] = dict(overlay["orchestrator"]["config"], max_metric_calls=14)
    config["loop"].update(overlay["loop"])
    seed = tmp_path / "seed/prompts/system.md"
    seed.parent.mkdir(parents=True)
    seed.write_text("root")
    config["target"]["include"] = ["prompts/system.md"]
    config["scope"]["editable"] = ["prompts/system.md"]
    config["target"]["adapter"] = dict(module="tests.support.gepa_search", name="Target")
    config["evaluation"]["benchmark"]["module"] = "tests.support.gepa_search"
    config["worker"]["client"] = dict(module="tests.support.gepa_search", name="Model")
    return config


@pytest.mark.usefixtures("local_component_checks")
def test_nested_probe_cannot_refresh_filter_deadline_on_resume(gepa_config, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from corsi.kernel import runtime

    gepa_config["orchestrator"]["config"].update(max_metric_calls=6, max_iterations=1)
    directory = tmp_path / "run"

    def checkpoint(label):
        if label == "filter:started":
            raise RuntimeError("interrupt before nested probe")

    with create_run(normalize_recipe(gepa_config, base_dir=tmp_path), run_dir=directory) as run:
        run._kernel.checkpoint = checkpoint
        with pytest.raises(RuntimeError, match="interrupt before nested probe"):
            run.run()
        timing = run._kernel.journal.get("attempt-0:filter:deadline")
    with resume_run(directory) as run:
        monkeypatch.setattr(
            runtime, "time", SimpleNamespace(time=lambda: timing["deadline"] + 0.05)
        )
        result = run.run()
        assert result["selected_version"] == run.root_id
        assert run.candidates()[1]["status"] == "failed"
        assert run._kernel.journal.get("attempt-0:filter:deadline") == timing
        assert run._kernel.journal.get("attempt-0:filter:start:1") is None
        assert run._kernel.journal.get("attempt-0:filter") is None
    assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 3
    assert not [e for e in read_report(directory)["evaluations"] if ":probe:" in e["evaluation_id"]]
