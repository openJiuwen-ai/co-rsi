# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Declared roles and editable resources in the Werewolf Recipe."""

import json

from examples.werewolf_arena.managed import TASK, recipe


def test_harness_task_declares_two_workers_per_framework_and_only_own_product():
    value = recipe(TASK)
    agents = value['orchestrator']['operators']['optimize']['config']['role_agents']
    assert len(agents) == 6
    for backend in ('jiuwenswarm', 'liteagent', 'codex'):
        assert sum(agent['args'][agent['args'].index('--backend') + 1] == backend for agent in agents.values()) == 2
    entries = json.loads((TASK / 'context/task.json').read_text())['agents']
    for entry in entries:
        assert entry['editable'] == [f"agents/{entry['id']}/harness.json"]
        assert (TASK / entry['objective_file']).is_file()
    assert value['orchestrator']['use'] == 'artifact_group'
    assert value['orchestrator']['operators']['gate']['use'] == 'group_lexicographic'
