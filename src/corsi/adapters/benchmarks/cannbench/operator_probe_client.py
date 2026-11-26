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
    selector.add_argument("--experiment", help="ID of the A/B pair staged in PROBE EXPERIMENTS")
    selector.add_argument("--public-suite", action="store_true", help="Compile and verify all public cases without performance")
    parser.add_argument("--a-description", help="Actual mechanism implemented in arm A")
    parser.add_argument("--b-description", help="Actual mechanism implemented in arm B")
    parser.add_argument("--metric", default="timing")
    parser.add_argument("--steps", default="{}", help='JSON {"stage":["exact_kernel_name"]}')
    args = parser.parse_args()
    root = Path(__file__).parent
    token = uuid.uuid4().hex
    if args.public_suite:
        if args.metric != "timing" or args.steps != "{}" or args.a_description or args.b_description:
            parser.error("Public validation uses the fixed complete suite")
        request = dict(kind="public_correctness")
    elif args.experiment:
        if args.metric != "timing" or args.steps != "{}":
            parser.error("A/B experiments use the fixed official public suite")
        if not args.a_description or not args.b_description:
            parser.error("--experiment requires --a-description and --b-description")
        request = dict(kind="experiment", experiment=args.experiment,
                       descriptions={"A": args.a_description, "B": args.b_description})
    else:
        if args.a_description is not None or args.b_description is not None:
            parser.error("Arm descriptions require --experiment")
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
