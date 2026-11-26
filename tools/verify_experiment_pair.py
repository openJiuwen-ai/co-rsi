# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline pairing, frozen-transfer and optional reference-score verification.

Reads managed experiment directories; never runs a model or changes input/run.
The CLI writes only reports/pair-audit.json in the candidate experiment.
"""

import argparse
import json
import sys
from pathlib import Path

from corsi.reports.comparison import (
    check_actual_models,
    check_inputs,
    require,
    snapshot,
    states,
    transfer_inputs,
    tree,
)
from corsi.reports.publication import publish
from corsi.substrate.reporting import read_report


def final_report(directory, required):
    if not (directory / "run").is_dir():
        require(not required, "Completed run required")
        return None
    report = read_report(directory / "run")
    require(report["complete_read"], "Unreadable run report")
    if required:
        from corsi.reports.publication import metadata
        from corsi.run.native_methods import completed

        config = (
            metadata(directory)["experiment"]["config"]
            if (directory / "reports/experiment.json").is_file()
            else None
        )
        require(completed(report, config), "Run did not complete normally")
        test = [e for e in report["evaluations"] if e["split"] == "test"]
        require(
            len(test) == 1
            and test[0]["complete"]
            and test[0]["snapshot_id"] == report["selected_version"],
            "Missing selected-version Test evaluation",
        )
    return report


def reference_scores(directory, checkout, config):
    # Reuse the existing reference data/task/grader adapters, not another scorer.
    if __package__ in (None, ""):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tools.verify_flashrsi_baseline import native_benchmark, native_task, raw_rows

    checkout = Path(checkout).resolve()
    sys.path.insert(0, str(checkout))
    import flashrsi

    require(
        Path(flashrsi.__file__).resolve().is_relative_to(checkout),
        "Reference import differs from selected checkout",
    )
    from flashrsi.core import Trajectory

    name, scoring = config["benchmark"]["name"], config["benchmark"]["scoring"]
    rows = raw_rows(name, directory / "input/dataset/raw")
    bench = native_benchmark(name, scoring)
    bench._splits, bench._tasks_by_id = {}, {}
    checked, failures = 0, 0
    for folder in (directory / "run/evaluations").iterdir():
        facts = [
            json.loads(p.read_bytes())
            for p in sorted(folder.glob("*.json"), key=lambda p: int(p.stem))
        ]
        if not facts or facts[-1].get("kind") != "report":
            continue
        evaluation = facts[-1]["report"]
        for item in evaluation["items"]:
            if item["status"] != "graded":
                require(item["scores"]["correct"] == 0, "Failed task must retain zero score")
                failures += 1
                continue
            outputs = [
                c["result"]["output"]
                for c in item["calls"]
                if c["stage"] == "execute" and not c.get("error") and c.get("result")
            ]
            require(outputs, "Graded task lacks execution output")
            task = native_task(name, bench, rows[item["task_id"]], evaluation["split"])
            bench._tasks_by_id[task.task_id] = task
            other = bench.grade((Trajectory(task=task, output=outputs[-1]["answer"]),))[0].metrics
            key = "hard" if scoring == "skillopt_hard_f1" else "exact_match"
            expected = (
                dict(correct=other["accuracy"])
                if name == "aime"
                else {k: other[k] for k in (key, "f1")}
            )
            require(
                all(abs(item["scores"][k] - value) < 1e-12 for k, value in expected.items()),
                "Reference score differs",
            )
            checked += 1
    require(checked + failures > 0, "No completed evaluations to rescore")
    return dict(independent_score_checks=checked, failures_retained_zero=failures)


def verify(baseline, candidate, *, source_run=None, require_complete=False, flashrsi=None):
    baseline, candidate = Path(baseline).resolve(), Path(candidate).resolve()
    configs, a, b = check_inputs(baseline, candidate)
    left, right = configs
    provenance = None
    if source_run is None:
        require(
            not right.get("transfer_from"),
            "Transfer requires explicit --source-run for provenance verification",
        )
        require(a == b, "Initial paired resources differ")
    else:
        provenance, initial, _ = transfer_inputs(candidate, right, source_run=source_run)
        require(a == initial, "Baseline differs from source initial resources")
    reports = [
        final_report(p, require_complete or flashrsi is not None) for p in (baseline, candidate)
    ]
    from corsi.run.native_methods import completed

    def finished(report, config):
        if report is None or not completed(report, config):
            return False
        test = [evaluation for evaluation in report["evaluations"] if evaluation["split"] == "test"]
        return (
            len(test) == 1
            and test[0]["complete"]
            and test[0]["snapshot_id"] == report["selected_version"]
        )

    comparison_ready = all(
        finished(report, config) for report, config in zip(reports, configs, strict=True)
    )
    model_proof = dict(
        actual_model_verified=False, actual_model_status="pending_completed_evaluations"
    )
    if comparison_ready:
        experiments = list(zip((baseline, candidate), reports, strict=True))
        if source_run is not None:
            experiments.append((Path(source_run), read_report(source_run)))
        model_proof = check_actual_models(experiments)
    summaries = []
    for directory, config, report in zip((baseline, candidate), configs, reports, strict=True):
        if report is None:
            summaries.append(dict(status="prepared"))
            continue
        require(
            states(snapshot(directory / "run", report["root_id"]).files)
            == tree(directory / "input/source"),
            "Archived root differs from frozen input",
        )
        if source_run is not None:
            require(not report["attempts"], "Frozen target must not have attempts")
            require(
                not any(e["split"] == "train" for e in report["evaluations"]),
                "Frozen target must not evaluate Train",
            )
            require(
                not any((directory / "run").rglob("artifacts/resource-call-*.json")),
                "Frozen target must not call resource Worker",
            )
            require(
                report["selected_version"] == report["root_id"],
                "Frozen target selected another version",
            )
        summary = dict(
            status=report["status"],
            reason=report["reason"],
            usage=report["usage"],
            selected_version=report["selected_version"],
            selected_noninitial=report["selected_version"] != report["root_id"],
        )
        finals = [e for e in report["evaluations"] if e["split"] == "test"]
        summary["test"] = [
            {
                k: e.get(k)
                for k in (
                    "complete",
                    "metrics",
                    "valid",
                    "planned",
                    "failure_scored",
                    "denominator",
                )
            }
            for e in finals
        ]
        cost_file = directory / "reports/evolution.json"
        if cost_file.is_file():
            groups = json.loads(cost_file.read_bytes())["cost_groups"]
            for key in ("known_tokens", "known_calls"):
                require(
                    sum(g[key] for g in groups.values()) == report["usage"][key],
                    "Cost-group report is stale or inconsistent",
                )
            summary["cost_groups"] = groups
        if flashrsi is not None:
            summary.update(reference_scores(directory, flashrsi, config))
        summaries.append(summary)
    return dict(
        passed=True,
        model_calls=0,
        mode="frozen_transfer" if source_run else "evolution_pair",
        comparison_ready=comparison_ready,
        **model_proof,
        changed_input_files=sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k)),
        source_selected_version=provenance["selected_version"] if provenance else None,
        source_selected_initial=provenance["selected_version"] == provenance["root_id"]
        if provenance
        else None,
        source_historical_usage=read_report(source_run)["usage"] if provenance else None,
        experiments=summaries,
        stable_gain_demonstrated=False,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--source-run")
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument(
        "--flashrsi", help="Optional local reference checkout for independent rescoring"
    )
    args = parser.parse_args(argv)
    try:
        result = verify(
            args.baseline,
            args.candidate,
            source_run=args.source_run,
            require_complete=args.require_complete,
            flashrsi=args.flashrsi,
        )
    except (ValueError, KeyError, OSError, ImportError) as exc:
        result = dict(passed=False, model_calls=0, error=str(exc))
    if (Path(args.candidate) / "reports/experiment.json").is_file():
        publish(
            Path(args.candidate).resolve(),
            "reports/pair-audit.json",
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        )
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
