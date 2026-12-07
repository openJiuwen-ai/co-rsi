# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted subprocess entry; works from both a source tree and an installed wheel."""

import argparse
import importlib.util
import json
import sys
from pathlib import Path


def _load_package(directory):
    spec = importlib.util.spec_from_file_location(
        directory.name, directory / "__init__.py", submodule_search_locations=[str(directory)]
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load package from {directory}")
    package = importlib.util.module_from_spec(spec)
    sys.modules[directory.name] = package
    spec.loader.exec_module(package)


# The command backend omits PYTHONPATH. Bind built-ins to this installation;
# other configured driver modules keep normal import precedence.
if __package__ in (None, ""):
    package_dir = Path(__file__).resolve().parents[3]
    distribution = package_dir.parent
    if distribution.name == "src":
        distribution = distribution.parent
    _load_package(package_dir)
    _load_package(distribution / "adapters")
    if str(distribution) not in sys.path:
        sys.path.append(str(distribution))

from corsi.adapters.workers.continuous_session.drivers.registry import resolve_driver
from corsi.adapters.workers.continuous_session.manager import read_json
from corsi.substrate.json_io import write_json_record


def dispatch_turn(turn, workspace, prompt_file, state_dir):
    driver, _ = resolve_driver(turn["backend"], turn.get("adapter"))
    driver.capabilities.validate_policy(turn.get("history_policy", "best_effort"))
    return driver.run_turn(
        turn, Path(workspace).resolve(), Path(prompt_file).resolve(), Path(state_dir).resolve()
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--prompt-file", required=True)
    parser.add_argument("--state-dir", required=True)
    args = parser.parse_args()
    turn = read_json(Path(args.state_dir) / "session-turn.json")
    result = dispatch_turn(turn, args.workspace, args.prompt_file, args.state_dir)
    write_json_record(sys.stdout, result, ensure_ascii=False)


if __name__ == "__main__":
    main()
