# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Worker file capabilities require the Worker-specific protocol."""

import pytest

from corsi.adapters.workers.client import AgentClient


def test_generic_worker_rejects_target_file_tools():
    with pytest.raises(ValueError, match="Worker"):
        AgentClient(container_image="example", backend="liteagent", enable_file_tools=True)
