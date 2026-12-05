# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public run entrypoints retain logs while formal records stay idempotent."""

from tests.unit_tests.kernel.runtime_scenarios import make_kernel


def test_runtime_log_open_failure_does_not_change_run_result(tmp_path):
    kernel, root = make_kernel(tmp_path)
    path = kernel.archive.directory / "logs/runtime.log"
    path.mkdir(parents=True)
    result = kernel.run(root)
    assert len(result["versions"]) == 2
    assert kernel.run(root) == result
