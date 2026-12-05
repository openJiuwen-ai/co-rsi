# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Harness capability, actual Worker and frozen native configuration assembly."""

import pytest
import yaml

from corsi.run.experiment import load_experiment
from corsi.run.harness import effective_worker
from tests.unit_tests.run.experiment_configurations import write_config


@pytest.mark.parametrize("kind", ["llm", "agent", None])
def test_jiuwen_worker_rejects_the_other_harness_type_selector(tmp_path, kind):
    path = tmp_path / "invalid.yaml"
    message = r"agent\.worker\.type.*retired FlashRSI Worker"
    write_config(path, mode="evolution", harness="jiuwenswarm", dataset="sampled")
    config = yaml.safe_load(path.read_text())
    config["agent"]["worker"]["type"] = kind
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match=message):
        load_experiment(path)
    with pytest.raises(ValueError, match=message):
        effective_worker("jiuwenswarm", options=dict(type=kind))


@pytest.mark.parametrize("operation", ["add", "delete"])
def test_untyped_liteagent_worker_preserves_jiuwen_existing_file_scope(tmp_path, operation):
    import asyncio

    from corsi.adapters.workers.liteagent import LiteAgentWorker
    from corsi.adapters.workers.workspace.staging import ScopeSpec

    root = tmp_path / "files"
    prompt = root / "prompts/system.md"
    prompt.parent.mkdir(parents=True)
    prompt.write_bytes(b"initial instruction")

    class BreakingWorker(LiteAgentWorker):
        async def invoke_record(self, text, record, stage=None):
            if operation == "add":
                (stage / "unexpected.txt").write_bytes(b"outside declared existing file")
            else:
                (stage / "prompts/system.md").unlink()
            return "changed"

    worker = BreakingWorker({})
    with pytest.raises(ValueError):
        asyncio.run(
            worker.aedit(root, "edit the instruction", ScopeSpec(["prompts/system.md"], [], []))
        )
    changed = "unexpected.txt" if operation == "add" else "prompts/system.md"
    assert worker.records[-1]["staged_changed_paths"] == [changed]
    assert prompt.read_bytes() == b"initial instruction" and not (root / "unexpected.txt").exists()
