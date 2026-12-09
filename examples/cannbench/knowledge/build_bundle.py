# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Build a reproducible 950DT/Ascend C reading scope; preserve upstream trees."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

from corsi.adapters.shared.project_bundle import tree_digest

ASSETS = Path(__file__).with_name("assets")
SKILLS = (
    "npu-arch",
    "ascendc-api-best-practices",
    "ascendc-direct-invoke-template",
    "ascendc-docs-search",
    "ascendc-performance-best-practices",
    "ascendc-precision-debug",
    "ascendc-runtime-debug",
    "ascendc-regbase-best-practice",
    "ascendc-blaze-best-practice",
    "ascendc-tensor-api-best-practice",
    "ascendc-simt-best-practices",
    "ascendc-simt-tiling-design",
    "ascendc-tiling-design",
    "ops-profiling",
    "ascendc-perf-optimize",
    "ascendc-sync-audit",
    "ascendc-crash-debug",
)
OLD_PLATFORM_PATH = re.compile(
    r"(?:^|[/_.-])(?:a2|a3|910b?|910c|arch22|dav_2201)(?:[/_.-]|$)", re.I
)
OTHER_BACKEND_PATH = re.compile(r"triton|pypto|tilelang|cannbot[-_]dsl", re.I)


def metadata(text):
    if not text.startswith("---\n"):
        return {}
    try:
        result = yaml.safe_load(text.split("---", 2)[1])
    except yaml.YAMLError:
        return {}
    return result if isinstance(result, dict) else {}


def build_bundle(destination, *, local_skills, upstream_skills, knowledge, legacy_kb):
    destination = Path(destination).resolve()
    if destination.exists():
        raise FileExistsError("Use a new bundle directory; existing runs pin resource contents")
    roots = [Path(p).resolve() for p in (local_skills, upstream_skills, knowledge, legacy_kb)]
    local_skills, upstream_skills, knowledge, legacy_kb = roots
    sources = {}
    for name in SKILLS:
        sources[name] = next(
            (
                p
                for p in (upstream_skills / "ops" / name, local_skills / name)
                if (p / "SKILL.md").is_file()
            ),
            None,
        )
        if sources[name] is None:
            raise ValueError(f"Required skill missing: {name}")
    if not (knowledge / "knowledge/ops/ascendc").is_dir():
        raise ValueError("Expected a cannbot-knowledge checkout with Ascend C cards")
    for name in ("arch-950", "memory-copy", "pipeline", "precision", "ub"):
        if not (legacy_kb / f"{name}.md").is_file():
            raise ValueError(f"Required hardware card missing: {name}")
    destination.mkdir(parents=True)
    excluded = []
    # Only useful reading resources are exposed. No simulator, benchmark, installer,
    # calibration constants (950PR != 950DT), other backend, or old platform subtree.
    for name, source in sources.items():
        for path in sorted(source.rglob("*")):
            relative = path.relative_to(source)
            if not path.is_file() or path.is_symlink():
                continue
            old_index = name == "ascendc-tiling-design" and relative.parts[:2] == (
                "references",
                "index",
            )
            relative_name = relative.as_posix()
            excluded_dir = any(
                p in {"tests", "evals", "scripts", "assets", "examples", "__pycache__"}
                for p in relative.parts
            )
            excluded_platform = OLD_PLATFORM_PATH.search(relative_name) or OTHER_BACKEND_PATH.search(relative_name)
            if old_index or excluded_dir or excluded_platform:
                excluded.append(f"skills/{name}/{relative_name}")
                continue
            if path.suffix.lower() not in {".md", ".json", ".yaml", ".yml", ".ini", ".csv"}:
                continue
            target = destination / "skills" / name / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    for label, source in (
        ("cannbot-knowledge", knowledge),
        ("cannbot-skills", upstream_skills),
        ("local-skills", local_skills),
    ):
        if (source / "LICENSE").is_file():
            target = destination / "licenses" / f"{label}.txt"
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(source / "LICENSE", target)
    for path in ASSETS.rglob("*"):
        if path.is_file():
            target = destination / path.relative_to(ASSETS)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    kb = destination / "kb"
    kb.mkdir(exist_ok=True)
    for name in ("arch-950", "memory-copy", "pipeline", "precision", "ub"):
        shutil.copyfile(legacy_kb / f"{name}.md", kb / f"{name}.md")
    # Remove the imported instruction that treats UB occupancy as the objective.
    for path in (destination / "skills").rglob("*.md"):
        content = path.read_text(encoding="utf-8")
        lines = content.splitlines()
        content = (
            "\n".join(
                "资源目标是端到端收益。按目标平台核算容量、并行度和生命周期，不以用满 UB 为目标。"
                if any(term in line for term in ("UB 复用与扩满", "接近 100%"))
                else line
                for line in lines
            )
            + "\n"
        )
        content = content.replace(
            "**当前环境**：A3 服务器，CANN 8.5.0",
            "目标为 Ascend950DT；SDK/API 版本以平台环境清单为准。",
        )
        content = content.replace(
            "推荐版本：8.5.0（与当前环境一致）", "文档版本必须匹配平台提供的 SDK 环境清单。"
        )
        path.write_text(content, encoding="utf-8")
    cards = []
    # Keep original paths/frontmatter/source attribution for selected cards.
    # Draft and unlocated material is absent from the production reading scope.
    for branch in ("ops/ascendc", "common", "tools"):
        for path in sorted((knowledge / "knowledge" / branch).rglob("*.md")):
            text = path.read_text(encoding="utf-8-sig")
            meta = metadata(text)
            platforms = {str(p).lower() for p in (meta.get("platforms") or [])}
            relative = path.relative_to(knowledge)
            if meta.get("status") != "stable" or not platforms.intersection({"950", "agnostic"}):
                excluded.append(relative.as_posix())
                continue
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            cards.append(
                dict(
                    path=relative.as_posix(),
                    title=meta.get("title", path.stem),
                    description=meta.get("description", ""),
                    platforms=sorted(platforms),
                    tags=meta.get("tags", []),
                    status="stable",
                )
            )
    if not cards:
        raise ValueError("No stable 950/agnostic knowledge cards found")
    (destination / "knowledge-catalog.json").write_text(
        json.dumps(cards, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # Query is our small, read-only adapter; it does not build/write an index at runtime.
    shutil.copyfile(
        Path(__file__).with_name("knowledge_query.py"), destination / "knowledge_query.py"
    )
    manifest = dict(
        schema_version=1,
        target="Ascend950DT",
        backend="Ascend C",
        cards=len(cards),
        excluded=excluded,
        sources={},
        skill_names=list(SKILLS),
    )
    # Source provenance uses the system Git, independent of the caller's PATH.
    git = shutil.which("git", path="/usr/bin:/bin")
    if git is None:
        raise FileNotFoundError("git executable not found in /usr/bin or /bin")
    for root in roots:
        revision = subprocess.run(
            [git, "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        manifest["sources"][str(root)] = dict(
            commit=revision.stdout.strip() if revision.returncode == 0 else None
        )
    # All delivered bytes, including overrides, get a second runtime identity check.
    manifest["content_sha256"] = tree_digest(destination)
    (destination / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("destination", "local-skills", "upstream-skills", "knowledge", "legacy-kb"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = vars(parser.parse_args())
    manifest = build_bundle(args.pop("destination"), **args)
    sys.stdout.write(
        json.dumps(
            {key: manifest[key] for key in ("target", "backend", "cards", "content_sha256")},
            ensure_ascii=False,
        ) + "\n"
    )


def normalize_bundle(config, base_dir, *implementation_files, tree_identity=None):
    """Pin the prepared bundle and the files used by the requested phase."""
    name = config["resource_root"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("resource_root is required")
    root = Path(name)
    if not root.is_absolute():
        if base_dir is None:
            raise ValueError("resource_root must be absolute")
        root = Path(base_dir) / root
    root = root.resolve(strict=True)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("target") != "Ascend950DT" or manifest.get("backend") != "Ascend C":
        raise ValueError("Expected Ascend950DT / Ascend C resources")
    for name in ("ROUTING.md", "skills/ascendc-perf-optimize/SKILL.md"):
        if not (root / name).is_file():
            raise ValueError(f"Required CANN resource missing: {name}")
    if any(path.is_symlink() for path in root.rglob("*")):
        raise ValueError("Prepared CANN resources must not contain symlinks")
    identity = hashlib.sha256(tree_digest(root).encode())
    for path in (Path(__file__), *implementation_files):
        identity.update(path.name.encode())
        identity.update(path.read_bytes())
    if tree_identity is not None:
        identity.update(tree_digest(tree_identity).encode())
    digest = identity.hexdigest()
    if config["resource_digest"] and config["resource_digest"] != digest:
        raise ValueError("CANN resources or phase implementation changed; start a new run")
    return dict(resource_root=str(root), resource_digest=digest)


if __name__ == "__main__":
    main()
