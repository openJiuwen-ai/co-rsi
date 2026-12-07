# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compare the archived Target with the resolved Target during input planning."""

from copy import deepcopy
import pytest
from corsi.adapters.shared.harness_options import normalize_native
from corsi.run.experiment import load_experiment, plan_experiment
from corsi.run.harness import target_configuration
from tests.unit_tests.run.experiment_configurations import write_config
from tests.unit_tests.agents.jiuwenswarm.planning_fixtures import _native
from tests.support.paths import PROJECT


ROOT = PROJECT / "experiments"


@pytest.mark.parametrize(
    "changed",
    [None, "environment", "source_dir", "python_executable", "max_calls", "container_image"],
)
def test_archived_target_must_match_complete_target_after_metadata_resolution(
    tmp_path, monkeypatch, changed
):
    metadata = _native(tmp_path, monkeypatch)
    baseline = load_experiment(
        write_config(
            tmp_path / "baseline.yaml",
            benchmark="nq",
            mode="baseline",
            harness="jiuwenswarm",
            dataset="sampled",
        )
    )["config"]
    native = {key: metadata[key] for key in ("source_dir", "python_executable")}
    native["environment"] = baseline["agent"]["environment"]
    expected = normalize_native(
        target_configuration("jiuwenswarm", native, baseline["agent"]["target"]), ROOT
    )
    source = deepcopy(expected)
    if changed:
        source[changed] = (
            expected["max_calls"] + 1 if changed == "max_calls" else "different-runtime-identity"
        )
    order = []

    def load(directory):
        order.append("environment")
        return metadata

    def selected(directory, requested, *, expected_method):
        order.append("source")
        assert requested == ["prompt"]
        assert expected_method == "component"
        return (
            dict(
                target_adapter=dict(
                    module="corsi.adapters.targets.harness.legacy",
                    name="SnapshotHarness",
                    config=source,
                )
            ),
            {},
            {},
        )

    monkeypatch.setattr("corsi.agents.jiuwenswarm.environment.load_environment", load)
    monkeypatch.setattr("corsi.run.resource_transfer.selected_resources", selected)
    path = tmp_path / "transfer.yaml"
    write_config(
        path,
        benchmark="nq",
        mode="baseline",
        harness="jiuwenswarm",
        dataset="sampled",
        overrides=dict(
            transfer_from=str(tmp_path / "source-run"),
            transfer_resources=["prompt"],
            transfer_method="component",
        ),
    )
    if changed:
        with pytest.raises(ValueError, match="identical Task"):
            plan_experiment(path, tmp_path / "not-created")
    else:
        plan = plan_experiment(path, tmp_path / "not-created")
        assert normalize_native(plan["recipe"]["target"]["adapter"]["config"], ROOT) == expected
    assert order == ["environment", "source"]
