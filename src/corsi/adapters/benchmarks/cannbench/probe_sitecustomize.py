# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted probe-only import adapter; inherited by CANNBench child interpreters.

Never changes installed benchmark code. Fail closed if its profiler API changes.
Only the chosen AiCMetrics enum differs from the official profiler helper.
"""

import importlib.machinery
import os
import sys


class _ProfilerLoader(importlib.machinery.SourceFileLoader):
    def get_code(self, fullname):
        source = self.get_data(self.path).decode("utf-8")
        marker = "aic_metrics=torch_npu.profiler.AiCMetrics.AiCoreNone"
        group = os.environ["CORSI_PROFILE_GROUP"]
        allowed = {
            "PipeUtilization",
            "ArithmeticUtilization",
            "Memory",
            "MemoryL0",
            "MemoryUB",
            "L2Cache",
            "ResourceConflictRatio",
        }
        if group not in allowed or marker not in source:
            raise ImportError("Unsupported CANNBench profiler probe API")
        source = source.replace(
            marker, "aic_metrics=getattr(torch_npu.profiler.AiCMetrics, " + repr(group) + ")"
        )
        return compile(source, self.path, "exec")


class _ProfilerFinder:
    def find_spec(self, fullname, path=None, target=None):
        if fullname != "kernel_eval.eval.perf_eval":
            return None
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        if spec and isinstance(spec.loader, importlib.machinery.SourceFileLoader):
            spec.loader = _ProfilerLoader(fullname, spec.origin)
        return spec


if os.environ.get("CORSI_PROFILE_GROUP", "timing") != "timing":
    sys.meta_path.insert(0, _ProfilerFinder())
