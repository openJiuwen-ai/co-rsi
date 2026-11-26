# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Collect real round facts for manual direction review; never award compliance by keywords."""

import argparse
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from examples.artifact_optimization.tetris_task import LANES, learning_evidence


def audit(root, output):
    run = root / "run"
    output.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line)["event"] for line in (run / "archive.jsonl").read_bytes().splitlines()]
    terminals = {row["attempt_id"]: row for row in rows if row["kind"] == "attempt_finished"}
    run_id = next(row["run_id"] for row in rows)
    result = dict(
        run_id=run_id,
        observed_at=datetime.now(UTC).isoformat(),
        agents={},
        evaluations=[],
        terminal=None,
    )
    for row in rows:
        if row["kind"] == "evaluation_recorded":
            result["evaluations"].append(
                {k: v for k, v in row.items() if k not in ("occurred_at", "record_id")}
            )
        if row["kind"] == "run_finished":
            result["terminal"] = row
        if row.get("record_id") == "runtime:run:finished":
            ref = row["artifacts"][0]
            data = (run / ref["path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != ref["sha256"]:
                raise ValueError("Final runtime record digest mismatch")
            result["terminal"] = json.loads(data)
    for role in LANES:
        identity = hashlib.sha256((run_id + ":" + role).encode()).hexdigest()
        session = root / "sessions" / identity
        folder = output / role
        folder.mkdir(exist_ok=True)
        state = (
            json.loads((session / "session.json").read_bytes())
            if (session / "session.json").exists()
            else {}
        )
        tools = []
        for history in session.glob("native/data/agent/sessions/*/history.jsonl"):
            for line in history.read_bytes().splitlines():
                row = json.loads(line)
                if row.get("event_type") in ("chat.tool_call", "chat.tool_result", "chat.answer"):
                    tools.append(
                        {
                            key: row[key]
                            for key in (
                                "timestamp",
                                "event_type",
                                "tool_name",
                                "tool_calls",
                                "arguments",
                                "success",
                                "rendered_result",
                                "content",
                            )
                            if key in row
                        }
                    )
        (folder / "tool-evidence.json").write_text(json.dumps(tools, indent=2, ensure_ascii=False))
        policy = session / "native/workspace/agents" / role / "policy.mjs"
        initial = root / "task/agents" / role / "policy.mjs"
        if policy.exists():
            shutil.copyfile(policy, folder / "candidate.mjs")
        shutil.copyfile(initial, folder / "parent.mjs")
        jobs = session / "native/state/jobs" / role
        evidence = learning_evidence(jobs, role)
        reports = []
        if jobs.exists():
            shutil.copytree(
                jobs,
                folder / "jobs",
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("replay-*.json", "*.log", "*.tmp", "__pycache__"),
            )
            for report in jobs.rglob("report.json"):
                try:
                    value = json.loads(report.read_bytes())
                    reports.append(dict(path=str(report.relative_to(jobs)), **value))
                except (OSError, ValueError):
                    continue
        checkpoint = None
        if evidence.get("passed") and evidence.get("checkpoint"):
            import torch

            saved = torch.load(evidence["checkpoint"], map_location="cpu", weights_only=True)
            weights = saved.get("weights", saved.get("state_dict", {}))
            checkpoint = dict(
                keys=list(saved),
                tensors={
                    key: dict(
                        shape=list(value.shape),
                        finite=bool(torch.isfinite(value).all()),
                        norm=float(value.float().norm()),
                    )
                    for key, value in weights.items()
                    if torch.is_tensor(value)
                },
                optimizer_present=bool(saved.get("optimizer")),
                optimizer_steps=[
                    int(state["step"])
                    for state in saved.get("optimizer", {}).get("state", {}).values()
                    if "step" in state
                ],
            )
        result["agents"][role] = dict(
            session_status=state.get("status"),
            decision=terminals.get("attempt-0-agent-" + role),
            training=evidence,
            checkpoint=checkpoint,
            reports=reports,
            changed=policy.exists() and policy.read_bytes() != initial.read_bytes(),
            candidate_sha256=hashlib.sha256(policy.read_bytes()).hexdigest()
            if policy.exists()
            else None,
            session_directory=str(session),
        )
    (output / "audit.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(
        json.dumps(
            dict(
                run_id=run_id,
                agents={
                    role: dict(
                        status=row["session_status"],
                        changed=row["changed"],
                        training=row["training"],
                        decision=(row["decision"] or {}).get("status"),
                    )
                    for role, row in result["agents"].items()
                },
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("/work/experiment"))
    parser.add_argument("--output", type=Path, default=Path("/out/audit"))
    args = parser.parse_args()
    audit(args.root, args.output)
