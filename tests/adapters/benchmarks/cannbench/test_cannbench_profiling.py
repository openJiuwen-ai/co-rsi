# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Targeted probe projection, request boundaries and trusted profiler adapter."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from corsi.adapters.benchmarks.cannbench.profile_summary import (
    public_measurement,
    select_representatives,
    summarize,
)
from corsi.adapters.benchmarks.cannbench.profiling import validate_request


def test_metric_projection_step_timing_and_request_boundaries(tmp_path, monkeypatch):
    case = dict(
        case_id="level1/exp_1", elapsed_us=7, op_times=dict(device_kernels=dict(load=2, reduce=5))
    )
    (tmp_path / "cann_final_eval_test.json").write_text(
        json.dumps(
            dict(result_stage="final", operators=[dict(rel_path="level1/exp", cases=[case])])
        )
    )
    (tmp_path / "zz_correctness_eval_test.json").write_text(
        json.dumps(
            dict(
                result_stage="correctness",
                operators=[
                    dict(rel_path="level1/exp", cases=[dict(case_id="level1/exp_1", op_times={})])
                ],
            )
        )
    )
    original_glob = Path.rglob

    def ordered_glob(path, pattern):
        values = original_glob(path, pattern)
        return iter(sorted(values)) if pattern == "*_eval_*.json" else values

    monkeypatch.setattr(Path, "rglob", ordered_glob)
    (tmp_path / "kernel_details.csv").write_text(
        "Name,vec_ratio,mte2_ratio,Input Shapes,Address,Secret\n"
        "load,0.2,0.8,SECRET_SHAPE,123,SECRET\n"
        "reduce,0.9,0.1,SECRET_SHAPE,123,SECRET\n"
        "golden,1,1,SECRET_SHAPE,123,SECRET\n"
    )
    request = validate_request(
        dict(
            case_id="1",
            metric_group="PipeUtilization",
            steps=dict(main=["load", "reduce"], unknown=["not_present"]),
        ),
        {"1": "level1/exp_1"},
    )
    value = summarize(tmp_path, "level1/exp", "level1/exp_1", "PipeUtilization", request["steps"])
    value["raw_log"] = "SERVER_SECRET"
    result = public_measurement(value, request, "level1/exp_1")
    assert result["steps"][0]["summed_kernel_us"] == 7
    assert (
        result["steps"][1]["available"] is False and result["steps"][1]["summed_kernel_us"] is None
    )
    assert {r["kernel"] for r in result["counters"]} == {"load", "reduce"}
    assert not any(
        s in json.dumps(result) for s in ("SECRET", "golden", "Address", "Input Shapes", "raw_log")
    )
    assert not public_measurement(value, request, "level1/other_1")["available"]
    for bad in (
        {"case_id": "2"},
        {"case_id": "../1"},
        {"case_id": "1", "command": "ssh"},
        {"case_id": "1", "metric_group": "unknown"},
        {"case_id": "1", "steps": {"bad": ["load", "load"]}},
    ):
        with pytest.raises(ValueError):
            validate_request(bad, {"1": "level1/exp_1"})
    assert select_representatives(
        [
            dict(case_id="small", status="success", elapsed_us=1, inputs=dict(dtype="fp16")),
            dict(case_id="large", status="success", elapsed_us=9, inputs=dict(dtype="fp32")),
            dict(case_id="failed", status="failed", elapsed_us=99),
        ]
    ) == ["large", "small"]


def test_probe_import_adapter_changes_only_probe_profiler_enum(tmp_path):
    from corsi.adapters.benchmarks.cannbench import probe_sitecustomize

    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "sitecustomize.py").write_bytes(Path(probe_sitecustomize.__file__).read_bytes())
    package = tmp_path / "kernel_eval/eval"
    package.mkdir(parents=True)
    (package.parent / "__init__.py").write_text("")
    (package / "__init__.py").write_text("")
    (package / "perf_eval.py").write_text("""from types import SimpleNamespace
torch_npu=SimpleNamespace(profiler=SimpleNamespace(AiCMetrics=SimpleNamespace(AiCoreNone=0,PipeUtilization=1)))
def chosen(aic_metrics): return aic_metrics
value=chosen(aic_metrics=torch_npu.profiler.AiCMetrics.AiCoreNone)
""")
    env = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join((str(tools), str(tmp_path))),
        CORSI_PROFILE_GROUP="PipeUtilization",
    )
    command = [sys.executable, "-c", "from kernel_eval.eval.perf_eval import value; print(value)"]
    assert subprocess.check_output(command, env=env, text=True).strip() == "1"
    env["CORSI_PROFILE_GROUP"] = "timing"
    assert subprocess.check_output(command, env=env, text=True).strip() == "0"


@pytest.mark.parametrize("runtime,device_log", [(False, False), (True, False), (True, True)])
def test_failed_probe_summary_carries_filtered_log_through_platform(tmp_path, runtime, device_log):
    case = dict(case_id="level1/exp_1", status="failed", error_msg=(
        'Traceback (most recent call last):\n  File "/work/user/launch.py", line 9, in run\n'
        'RuntimeError: launch failed\noutput=tensor([123456])' if runtime
        else '精度不达标: MARE(0.2) >= mare_threshold(0.01)\nexpected=[123456]'))
    if not runtime:
        case["accuracy"] = dict(passed=False, metadata=dict(mismatch_count=4, total_count=32, max_diff=0.2))
    (tmp_path / "cann_correctness_eval_test.json").write_text(json.dumps(dict(
        result_stage="correctness", operators=[dict(rel_path="level1/exp", cases=[case])])), encoding="utf-8")
    if device_log:
        logs = tmp_path / 'device-logs'
        logs.mkdir()
        (logs / 'device.log').write_text('fault kernel_name=exp_kernel\nerrcode:(32) errorStr: vector MTE failure subErrType: 0x800000\n')
    value = summarize(tmp_path, "level1/exp", "level1/exp_1")
    result = public_measurement(value, dict(metric_group="timing"), "level1/exp_1")
    assert result["correctness_status"] == "failed"
    assert result["failure_log"]["available"]
    assert result["failure_log"]["stage"] == ("runtime" if runtime else "correctness")
    assert ("launch failed" if runtime else "MARE(0.2)") in result["failure_log"]["text"]
    assert "123456" not in json.dumps(result) and "/work/user" not in json.dumps(result)


def test_failure_log_reports_truncation_and_keeps_recent_failure():
    from corsi.adapters.benchmarks.cannbench.profile_summary import failure_log, FAILURE_LOG_BYTES
    result = failure_log("RuntimeError: earlier context\n" * 10000 + "RuntimeError: final failure", "runtime")
    assert result["truncated"] is True
    assert len(result["text"].encode()) <= FAILURE_LOG_BYTES
    assert result["text"].endswith("RuntimeError: final failure")
