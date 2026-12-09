# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Local stand-in for the cannforge command shared by Target and scenario tests."""

import argparse
import json
import shlex
import sys
from pathlib import Path


def write_fake_cannforge(rsi_root: Path) -> Path:
    """Return an executable shim for the Target's `node` configuration."""
    rsi_root = rsi_root.resolve()
    entry = rsi_root / "src" / "cli.ts"
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text("// cannforge fixture\n", encoding="utf-8")
    shim = rsi_root / "node"
    command = shlex.join([sys.executable, str(Path(__file__).resolve())])
    shim.write_text(f'#!/bin/sh\nexec {command} "$@"\n', encoding="utf-8")
    shim.chmod(0o755)
    return shim


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    entry_arguments = sys.argv[1:4]
    if entry_arguments != ["--experimental-strip-types", "src/cli.ts", "cannforge"]:
        parser.error("Expected the RSIagent cannforge entry point")
    if not Path(entry_arguments[1]).is_file():
        parser.error("Expected the cannforge checkout as the working directory")
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--rounds", type=int, required=True)
    parser.add_argument("--attempts", type=int, required=True)
    parser.add_argument("--agent-mode", choices=("single", "dual"), required=True)
    parser.add_argument("--docker-image", required=True)
    parser.add_argument("--json-out", type=Path, required=True)
    args = parser.parse_args(sys.argv[4:])

    task_dir = args.workspace / "cann-bench" / "tasks" / args.task
    if not task_dir.is_dir():
        parser.error("Expected the shadow task directory")
    template_path = args.workspace / ".rsi" / "templates" / "liteagent.json"
    template = json.loads(template_path.read_text(encoding="utf-8"))
    if template["docker"]["image"] != args.docker_image:
        parser.error("The shadow template and CLI must use the same image")

    experiment_id = "exp-1"
    slug = args.task.replace("/", "-")
    project = args.workspace / ".rsi" / "experiments" / experiment_id / "artifacts" / experiment_id / slug
    sources = project / "cann_bench"
    sources.mkdir(parents=True)
    (sources / "__init__.py").write_text('"""Synthetic operator source."""\n', encoding="utf-8")
    build = project / "build.sh"
    build.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    build.chmod(0o755)
    (project / "setup.py").write_text(
        'from setuptools import setup\n'
        'setup(name="cann-bench-fixture", version="0.0.1", packages=["cann_bench"])\n',
        encoding="utf-8",
    )
    (project / "README.md").write_text(template["objective"], encoding="utf-8")
    args.json_out.write_text(
        json.dumps(
            dict(
                experimentId=experiment_id,
                note=json.dumps(
                    dict(agent_mode=args.agent_mode, rounds=args.rounds,
                         attempts=args.attempts, image=args.docker_image)
                ),
                slots=[dict(task=args.task, passed=["M0"])],
            )
        ),
        encoding="utf-8",
    )
    print(f"EXPERIMENT_ID={experiment_id}")


if __name__ == "__main__":
    main()
