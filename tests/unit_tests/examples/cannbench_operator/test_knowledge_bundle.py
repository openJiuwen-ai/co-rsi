# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Production reading scope, public evidence and resource identity boundaries."""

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
            f"---\ntitle: {name}\nstatus: {status}\nplatforms"
            f": [{platform}]\n---\nDataCopyPad signature",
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
