# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Harness capability, actual Worker and frozen native configuration assembly."""

import pytest

from corsi.run.experiment import load_experiment
from corsi.run.harness import effective_worker
from tests.support.experiment_configs import write_config


@pytest.mark.parametrize("kind", ["llm", "agent", None])
def test_jiuwen_worker_rejects_the_other_harness_type_selector(tmp_path, kind):
    path = tmp_path / "invalid.yaml"
    message = r"agent\.worker\.type.*retired FlashRSI Worker"
    with pytest.raises(ValueError, match=message):
        write_config(
            path,
            mode="baseline",
            harness="jiuwenswarm",
            dataset="sampled",
            overrides=dict(agent=dict(worker=dict(type=kind))),
        )
        load_experiment(path)
    with pytest.raises(ValueError, match=message):
        effective_worker("jiuwenswarm", options=dict(type=kind))


@pytest.mark.parametrize("operation", ["add", "delete"])
def test_untyped_miniagent_worker_preserves_jiuwen_existing_file_scope(tmp_path, operation):
    import asyncio

    from corsi.adapters.workers.miniagent import MiniAgentWorker
    from corsi.adapters.workers.workspace.staging import ScopeSpec

    root = tmp_path / "files"
    prompt = root / "prompts/system.md"
    prompt.parent.mkdir(parents=True)
    prompt.write_bytes(b"initial instruction")

    class BreakingWorker(MiniAgentWorker):
        async def _invoke(self, text, record, stage=None):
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
    assert prompt.read_bytes() == b"initial instruction" and not (root / "unexpected.txt").exists()
