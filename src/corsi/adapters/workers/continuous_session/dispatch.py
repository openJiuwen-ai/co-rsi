# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted subprocess entry; works from both a source tree and an installed wheel."""

import argparse
import json
import sys
from pathlib import Path

# The upstream command backend deliberately does not propagate PYTHONPATH.
# Add only this distribution's package root, never the editable workspace.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from corsi.adapters.workers.continuous_session.drivers.registry import resolve_driver
from corsi.adapters.workers.continuous_session.manager import read_json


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
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
