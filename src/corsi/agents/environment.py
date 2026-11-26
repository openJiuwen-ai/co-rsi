# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Check the framework and the selected Harness environment."""

import importlib.metadata
import os
import sys
import tomllib

from corsi.agents.assets import asset


def check(backend="miniagent", *, environment=None, cancelled=lambda: False):
    from corsi.agents.registry import harness, resolve
    from corsi.doctor import host_checks

    selected = harness(backend)
    project = tomllib.loads(asset("framework-project").read_text(encoding="utf-8"))["project"]
    requirement = next(
        value for value in project["dependencies"] if value.startswith("openjiuwen==")
    )
    expected = requirement.split("==", 1)[1]
    try:
        actual = importlib.metadata.version("openjiuwen")
    except importlib.metadata.PackageNotFoundError:
        actual = None
    issues = [item["reason"] for item in host_checks() if item["status"] == "fail"]
    try:
        from packaging.specifiers import SpecifierSet

        if sys.version.split()[0] not in SpecifierSet(project["requires-python"]):
            issues.append("Framework Python version is outside the supported range")
    except ImportError:
        issues.append("Framework dependency metadata tools are missing")
    if actual != expected:
        issues.append("Framework openjiuwen differs from the project declaration")
    result = dict(
        backend=backend,
        python=sys.version.split()[0],
        platform=sys.platform,
        requires_python=project["requires-python"],
        framework_openjiuwen=dict(expected=expected, installed=actual),
        model_configured={
            name: bool(os.environ.get(name))
            for name in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "MODEL_NAME")
        },
        model_calls=0,
    )
    if selected.external:
        if environment is None:
            issues.append(f"{backend} requires a managed --environment")
        else:
            try:
                result["environment"] = resolve(selected.environment_check)(
                    environment, cancelled=cancelled
                )
            except (ValueError, RuntimeError, OSError) as exc:
                issues.append(str(exc))
    elif selected.source_environment_check:
        if environment is None:
            issues.append(f"{backend} requires a prepared source --environment")
        else:
            try:
                result["source_environment"] = resolve(selected.source_environment_check)(environment)
            except (ValueError, RuntimeError, OSError) as exc:
                issues.append(str(exc))
    else:
        if selected.resource_check:
            issues.extend(resolve(selected.resource_check)())
        if environment is not None:
            issues.append(
                "Bundled harness uses the main environment, not an external backend environment"
            )
    return dict(result, ready=not issues, issues=issues)
