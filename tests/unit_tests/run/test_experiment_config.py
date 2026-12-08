# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Strict, source-tracked YAML composition independent of model credentials."""

import pytest
import yaml

from corsi.run.experiment import ExperimentError, load_experiment
from tests.unit_tests.run.experiment_profiles import write_experiment_profile

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("case", ["valid", "other_prompt", "empty", "rejected_source"])
def test_prompt_transfer_reuses_validated_export_without_reopening_archive(tmp_path, monkeypatch, case):
    from corsi.contracts.models import FileState
    from corsi.run import experiment, resource_transfer

    calls = []
    directory = tmp_path / "source-without-a-second-reader"

    def selected(source, requested):
        calls.append((source, requested))
        if case == "rejected_source":
            raise ValueError("Source validation rejected")
        root = {"prompts/system.md": FileState(b"initial"), "prompts/other.md": FileState(b"fixed")}
        files = dict(root, **{"prompts/system.md": FileState(b" \n" if case == "empty" else b"selected")})
        if case == "other_prompt":
            files["prompts/other.md"] = FileState(b"changed")
        return dict(source_run_id="source-run", selected_version="selected-id"), files, root

    monkeypatch.setattr(resource_transfer, "selected_resources", selected)
    if case == "valid":
        provenance, prompt = experiment._transfer_prompt(directory)
        assert prompt == "selected"
        assert provenance["source_run_id"] == "source-run" and provenance["selected_version"] == "selected-id"
        assert provenance["source_run"] == str(directory)
        import hashlib

        assert provenance["prompt_sha256"] == hashlib.sha256(b"selected").hexdigest()
        assert provenance["scope"] == "prompts/system.md only; target runtime/tools remain fixed"
    elif case == "rejected_source":
        with pytest.raises(ValueError, match="Source validation rejected"):
            experiment._transfer_prompt(directory)
    else:
        with pytest.raises(
            ExperimentError,
            match="Legacy transfer" if case == "other_prompt" else "Source Prompt is empty",
        ):
            experiment._transfer_prompt(directory)
    assert calls == [(directory, ["prompt"])]


@pytest.mark.parametrize(
    ("section", "field", "value", "reason"),
    [
        ((), "name", "duplicate", "YAML mapping keys must be unique strings"),
        (("agent",), "api_key", "fixture", "Use credential environment references"),
        (("loop", "budget"), "tokens", 4, r"budget\.tokens=4"),
        (("benchmark",), "variant", "unknown", "requires a variant from"),
        (("benchmark",), "scoring", "text_em_f1", "requires either use/variant or module/name"),
        (("agent", "target"), "max_tokens", True, "max_tokens: Invalid integer or range"),
        ((), "typo_field", 4, r"experiment\.typo_field=4"),
        (
            ("orchestrator", "operators", "gate"),
            "use",
            7,
            r"orchestrator\.operators\.gate\.use"
            r": Expected nonempty text",
        ),
        (
            ("orchestrator", "operators", "gate"),
            "use",
            "",
            r"orchestrator\.operators\.gate\.use"
            r": Expected nonempty text",
        ),
    ],
)
def test_invalid_yaml_is_rejected_before_data_or_models(tmp_path, section, field, value, reason):
    path = write_experiment_profile(tmp_path / "invalid.yaml", "searchqa")
    document = yaml.safe_load(path.read_text())
    if field == "use":
        gate = document["orchestrator"]["operators"]["gate"]
        gate.clear()
        gate["use"] = "simple_hillclimb_gate"
        path.write_text(yaml.safe_dump(document))
    assert load_experiment(path)["config"]["schema_version"] == 3
    if value == "duplicate":
        path.write_text(path.read_text() + "name: duplicate\n")
    else:
        owner = document
        for key in section:
            owner = owner[key]
        owner[field] = value
        path.write_text(yaml.safe_dump(document))
    with pytest.raises(ExperimentError, match=reason):
        load_experiment(path)


def test_source_hash_detects_semantically_equal_file_changes(tmp_path):
    path = write_experiment_profile(tmp_path / "config.yaml", "searchqa")
    before = load_experiment(path)
    path.write_text(path.read_text() + "# comment\n")
    after = load_experiment(path)
    assert before["sha256"] == after["sha256"]
    assert before["sources"] != after["sources"]


def test_standalone_configuration_requires_all_six_operator_bindings(tmp_path):
    path = write_experiment_profile(tmp_path / "missing-gate.yaml", "searchqa")
    config = yaml.safe_load(path.read_text())
    del config["orchestrator"]["operators"]["gate"]
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ExperimentError, match=r"orchestrator\.operators\.gate: Required"):
        load_experiment(path)


@pytest.mark.parametrize(
    "concurrency",
    [
        dict(max_operator_calls=2, max_active_workers=3),
        dict(calls=2, executions=3),
    ],
)
def test_experiment_concurrency_reaches_compiled_recipe(tmp_path, concurrency):
    from corsi.run.experiment import plan_experiment
    from tests.unit_tests.run.experiment_configurations import configuration, write_single_config

    config = tmp_path / "concurrency.yaml"
    value = configuration(benchmark="aime", mode="baseline", dataset="sampled")
    value["loop"]["concurrency"] = concurrency
    write_single_config(config, value)
    plan = plan_experiment(config, tmp_path / "output")
    assert plan["recipe"]["loop"]["concurrency"] == dict(max_operator_calls=2, max_active_workers=3)


@pytest.mark.parametrize(
    "value",
    [
        dict(max_active_workers=0),
        dict(max_operator_calls=True),
        dict(calls=2, max_operator_calls=3),
        dict(typo=2),
    ],
)
def test_experiment_rejects_invalid_concurrency(tmp_path, value):
    import yaml

    from tests.unit_tests.run.experiment_configurations import write_config

    config = write_config(tmp_path / "invalid.yaml", benchmark="aime", mode="baseline", dataset="sampled")
    document = yaml.safe_load(config.read_text())
    document["loop"]["concurrency"] = value
    config.write_text(yaml.safe_dump(document))
    with pytest.raises(ValueError):
        load_experiment(config)
