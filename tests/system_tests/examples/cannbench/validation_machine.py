# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Local stand-in for the validation machine's official evaluation command."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=("valid", "incomplete", "wrong-operator"), required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--task-dir", type=Path, required=True)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--brief", type=Path, required=True)
    args = parser.parse_args()

    expected_brief = args.brief.read_bytes()
    assert (args.project / "README.md").read_bytes() == expected_brief
    assert (args.project / "build.sh").is_file()
    assert (args.project / "setup.py").is_file()
    assert (args.project / "cann_bench/__init__.py").is_file()
    assert (args.task_dir / "proto.yaml").is_file()
    task = args.task_dir.relative_to("tasks").as_posix()
    operator, score, passed, total = {
        "level1/exp": ("Exp", 137.25, 3, 4),
        "level1/swi_glu": ("Swi_glu", 51.5, 2, 2),
    }[task]
    assert args.operator == operator
    if args.scenario == "wrong-operator":
        task, operator = "level1/gcd", "Gcd"
    is_final = args.scenario != "incomplete"
    report = dict(
        result_stage="final" if is_final else "correctness",
        contains_performance=is_final,
        overall_score=score,
        total_cases=total,
        passed_cases=passed,
        failed_cases=total - passed,
        operators=[dict(operator=operator, rel_path=task)],
    )
    (args.reports / "cann_final_eval_fixture.json").write_text(json.dumps(report), encoding="utf-8")
    print("Validation fixture received the generated project")


if __name__ == "__main__":
    main()
