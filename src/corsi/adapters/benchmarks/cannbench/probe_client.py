# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Agent-facing synchronous numeric probe client. No host, credentials or commands."""
import argparse
import json
import os
import time
import uuid
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selector = parser.add_mutually_exclusive_group(required=True)
    selector.add_argument("--case", help="Public numeric case ID")
    selector.add_argument("--experiment", help="Name of a minimal project in PROBE EXPERIMENTS")
    parser.add_argument("--metric", default="timing")
    parser.add_argument("--steps", default="{}", help='JSON {"stage":["exact_kernel_name"]}')
    args = parser.parse_args()
    root = Path(__file__).parent
    token = uuid.uuid4().hex
    if args.experiment:
        if args.metric != "timing" or args.steps != "{}":
            parser.error("experiment metrics are declared in experiment.json")
        request = dict(kind="experiment", experiment=args.experiment)
    else:
        request = dict(case_id=args.case, metric_group=args.metric, steps=json.loads(args.steps))
    temporary = root / (token + ".tmp")
    temporary.write_text(json.dumps(request))
    os.replace(temporary, root / (token + ".request.json"))
    response = root / (token + ".response.json")
    deadline = float((root / "deadline").read_text())
    while not response.exists():
        if time.time() >= deadline:
            raise SystemExit("Platform probe stage deadline expired")
        time.sleep(0.05)
    print(response.read_text())


if __name__ == "__main__":
    main()
