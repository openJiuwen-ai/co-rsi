# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Production reading scope, public evidence and resource identity boundaries."""

import os
import subprocess

import pytest

from examples.cannbench_operator.knowledge.build_bundle import SKILLS, build_bundle
from examples.cannbench_operator.knowledge.knowledge_query import read, search


def test_bundle_filters_platform_status_backend_and_adapts_skills(tmp_path):
    local, upstream, knowledge, legacy = [
        tmp_path / p for p in ("local", "upstream", "knowledge", "legacy")
    ]
    for name in SKILLS:
        path = local / name
        path.mkdir(parents=True)
        (path / "SKILL.md").write_text(
            "# skill\n**当前环境**：A3 服务器，CANN 8.5.0\nUB 复用与扩满\n", encoding="utf-8"
        )
        (path / "a3").mkdir()
        (path / "a3/legacy.md").write_text("old")
        (path / "scripts").mkdir()
        (path / "scripts/benchmark.py").write_text("never expose executable experiments")
    legacy.mkdir()
    for name in ("arch-950", "memory-copy", "pipeline", "precision", "ub"):
        (legacy / f"{name}.md").write_text("# hardware")
    for name, branch, platform, status in (
        ("valid", "ops/ascendc", "950", "stable"),
        ("common", "common", "agnostic", "stable"),
        ("old", "ops/ascendc", "A3", "stable"),
        ("draft", "ops/ascendc", "950", "draft"),
        ("other", "ops/triton", "950", "stable"),
    ):
        path = knowledge / "knowledge" / branch / f"{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"---\ntitle: {name}\nstatus: {status}\nplatforms: [{platform}]\n---\nDataCopyPad signature",
            encoding="utf-8",
        )
    output = tmp_path / "bundle"
    manifest = build_bundle(
        output, local_skills=local, upstream_skills=upstream, knowledge=knowledge, legacy_kb=legacy
    )
    assert manifest["cards"] == 2
    assert not (output / "knowledge/ops/triton").exists()
    assert not list(output.rglob("legacy.md")) and not list(output.rglob("benchmark.py"))
    assert not (output / "kb/frameworks.md").exists()
    assert "用满 UB 为目标" in (output / "skills/ascendc-tiling-design/SKILL.md").read_text(
        encoding="utf-8"
    )
    results = search(output, "DataCopyPad")
    assert results["matches"] == 2
    assert all(r["status"] == "stable" for r in results["results"])
    card = results["results"][0]["path"]
    assert read(output, card).encode("utf-8") == (knowledge / card).read_bytes()
    with pytest.raises(ValueError, match="bundle-relative"):
        read(output, "../private.md")
    assert "完整工程重构" in (output / "skills/ascendc-perf-optimize/SKILL.md").read_text(
        encoding="utf-8"
    )
    with pytest.raises(FileExistsError):
        build_bundle(
            output,
            local_skills=local,
            upstream_skills=upstream,
            knowledge=knowledge,
            legacy_kb=legacy,
        )


@pytest.mark.skipif(not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected")
def test_installed_cannbench_exposes_official_entry_and_knowledge(tmp_path):
    python = os.environ["CORSI_INSTALLED_PYTHON"]
    environment = dict(os.environ, PYTHONPATH="")
    environment.pop("PYTHONHOME", None)
    for module in ("examples.cannbench_operator.cannbench_product",
                   "examples.cannbench_operator.knowledge.build_bundle"):
        output = subprocess.check_output([python, "-m", module, "--help"],
                                         cwd=tmp_path, env=environment, text=True, timeout=30)
        assert "usage:" in output
    subprocess.run([python, "-c", """
from examples.cannbench_operator.knowledge.build_bundle import ASSETS
from corsi.adapters.benchmarks.cannbench.probe_service import measurement_sources
from corsi.agents.miniagent import RESOURCES
from examples.cannbench_operator import cannbench_product, checks, gate
from pathlib import Path
task = Path(cannbench_product.__file__).with_name('task')
assert all((task / name).is_file() for name in ('operators.yaml', 'task.json', 'DIAGNOSIS.md', 'IMPLEMENT.md', 'KNOWLEDGE.md'))
assert callable(checks.check_artifact) and callable(gate.admit)
from corsi.agents.miniagent.runner import validate_directory
from corsi.agents.miniagent.resources.runtime.workspace import selected_tools
assert 'site-packages' in str(ASSETS)
assert (ASSETS / 'ROUTING.md').is_file()
assert (ASSETS / 'skills/ascendc-perf-optimize/SKILL.md').is_file()
validate_directory(RESOURCES)
tools = RESOURCES / 'tools'
names = ['shell', 'web_search', 'web_fetch']
entries = selected_tools(lambda path: (RESOURCES / path).read_bytes(),
                         [f'tools/{path.name}' for path in tools.glob('*.py')], names)
assert [path for path, _ in entries] == ['tools/shell.py', 'tools/web.py', 'tools/web.py']
assert [schema['name'] for _, schema in entries] == names
assert all(path.is_file() for path in measurement_sources())
"""], check=True, cwd=tmp_path, env=environment, timeout=30)

