# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read historical operator and run identities without rewriting them."""

import hashlib
import json

import pytest

from tests.unit_tests.kernel.runtime_scenarios import make_kernel
from tests.support.recipe import journal


@pytest.mark.parametrize("key", ["recipe:identity", "run"])
def test_journal_reuses_pre_move_epoch_identity(tmp_path, key):
    previous = dict(module="corsi.adapters.operators.epoch_batch", name="EpochBatchSampler")
    current = dict(previous, module="library.common.operators.rollout.epoch_batch")
    if key == "recipe:identity":

        def identity(binding):
            return dict(
                config=dict(
                    schema_version=1,
                    target={},
                    scope={},
                    orchestrator=dict(operators={"rollout": binding}),
                )
            )
    else:

        def identity(binding):
            return dict(config=dict(implementation_id="recipe-v1", operators={"rollout": binding}))

    payload = json.dumps(identity(previous))
    path = tmp_path / "runtime" / (hashlib.sha256(key.encode()).hexdigest() + ".json")
    path.parent.mkdir()
    path.write_text(payload)
    restored = journal(tmp_path, "before-operator-move")
    assert restored.get(key) == identity(current)
    assert restored.put(key, identity(current)) == identity(current)
    assert path.read_text() == payload
    with pytest.raises(ValueError, match="Runtime identity conflict"):
        restored.put(key, identity(dict(current, name="OtherSampler")))


def test_saved_historical_concurrency_identity_resumes_with_new_names(tmp_path):
    import copy

    old, root = make_kernel(
        tmp_path, max_attempts=0, concurrency=dict(max_operator_calls=2, max_active_workers=2)
    )
    old.config["concurrency"] = dict(calls=2, executions=2)
    old.run(root)
    before = copy.deepcopy(old.journal.get("run"))
    resumed, root = make_kernel(
        tmp_path, max_attempts=0, concurrency=dict(max_operator_calls=2, max_active_workers=2)
    )
    resumed.run(root)
    assert resumed.journal.get("run") == before
    for max_attempts, max_operator_calls in ((0, 3), (1, 2)):
        changed, root = make_kernel(
            tmp_path, max_attempts=max_attempts,
            concurrency=dict(max_operator_calls=max_operator_calls, max_active_workers=2),
        )
        with pytest.raises(ValueError, match="identity changed"):
            changed.run(root)
        assert changed.journal.get("run") == before
        assert not (tmp_path / "ops.log").exists()
