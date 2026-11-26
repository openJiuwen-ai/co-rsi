# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned verification code participates in frozen component identity."""
import importlib.util
import sys
from pathlib import Path
import pytest
from corsi.kernel.component_identity import component_digest
from library.operators.filter.task_function import TaskFunctionFilter
from library.operators.gate.task_function import TaskFunctionGate
from library.operators.select.batch_function import BatchFunctionSelector


@pytest.mark.parametrize('component', [TaskFunctionFilter, TaskFunctionGate, BatchFunctionSelector])
def test_task_verification_source_changes_component_identity(tmp_path, monkeypatch, component):
    source = tmp_path / 'task_checks.py'
    source.write_text('def verify(*args, **kwargs): return None\n')
    spec = importlib.util.spec_from_file_location('task_checks_identity', source)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    config = component.normalize_config(dict(function=dict(module=spec.name, name='verify')), base_dir=tmp_path)
    implementation = Path(sys.modules[component.__module__].__file__)
    before = component_digest(component, implementation, config)
    source.write_text('def verify(*args, **kwargs): return False\n')
    assert component_digest(component, implementation, config) != before
