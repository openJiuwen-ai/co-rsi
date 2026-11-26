# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reuse CO-RSI's verified JiuwenSwarm turn driver for each arena lane."""

import os
from pathlib import Path
from threading import Lock

from dotenv import dotenv_values

from league import LANES, digest, encode, publish, read, write
from task_policy import instructions, learning_evidence


class NativeMutator:
    def __init__(self, output, state, carry_from=None, mutate_timeout=1800):
        from corsi.adapters.operators.continuous_session.model_relay import start
        from corsi.adapters.operators.continuous_session.drivers.jiuwenswarm import JiuwenSwarmSessionDriver
        from corsi.adapters.operators.continuous_session.manager import SessionManager

        settings = dotenv_values("/model.env")
        if settings["OPENAI_BASE_URL"] != os.environ["CORSI_ARENA_ENDPOINT"]:
            raise ValueError("Unexpected model endpoint")
        self.output, self.state, self.model = output, state, settings["MODEL_NAME"]
        self.driver, self.session_manager = JiuwenSwarmSessionDriver(), SessionManager
        native = Path("/opt/corsi-backends/jiuwenswarm")
        self.config = dict(source_dir=str(native / "sources/jiuwenswarm"),
                           core_source_dir=str(native / "sources/agent-core"),
                           python_executable=str(native / "venv/bin/python"),
                           api_key_env="CORSI_MODEL_API_KEY", base_url_env="CORSI_MODEL_BASE_URL",
                           max_tokens=None, max_turns=None, timeout=mutate_timeout,
                           allow_local_execution=True,
                           shell_type="bash",
                           tools=["read_file", "write_file", "list_files", "bash"],
                           trusted_dirs=[str(output / "history"), str(output / "jobs"),
                                         str(Path(__file__).resolve().parent), "/game"])
        if carry_from:
            self.config['trusted_dirs'].append(str(carry_from))
        (output / "jobs").mkdir(parents=True, exist_ok=True)
        self.relay, self.thread = start(settings["OPENAI_BASE_URL"], settings["OPENAI_API_KEY"],
                                       output / "request-audit.jsonl")
        os.environ.update(CORSI_MODEL_API_KEY=settings["OPENAI_API_KEY"],
                          CORSI_MODEL_BASE_URL=f"http://127.0.0.1:{self.relay.server_port}/v1")
        self.history_lock = Lock()
        self.carry_from = carry_from

    def close(self):
        self.relay.shutdown()
        self.thread.join()
        self.relay.server_close()
        self.relay.client.close()

    def history(self, number, earlier):
        directory = self.output / "history"
        with self.history_lock:
            if getattr(self, "_history_generation", None) == number:
                return directory
            lines = ["# Six-player Tetris", "Ranks are primary, then survival time."]
            previous = read(self.carry_from / "report.json")["rounds"] if self.carry_from else []
            if self.carry_from and (self.carry_from / 'history/INDEX.md').is_file():
                lines.append(f"- Prior experiment history (read-only): {self.carry_from / 'history/INDEX.md'}")
                lines.append(f"- Prior training, models and scripts (read-only): {self.carry_from / 'jobs'}")
                history = []
            else:
                history = [(self.carry_from, "previous-run", r) for r in previous]
            history.extend((self.output, "current-run", r) for r in earlier)
            versions = {}
            for run_root, prefix, result in history:
                key = f"{result['round']:03d}"
                name = f"{prefix}/round-{key}/summary.json"
                lines.append(f"- {name}")
                for detail in result["decisions"].values():
                    versions[detail["parent"]] = run_root
                    if detail["version"]:
                        versions[detail["version"]] = run_root
                delta = directory / prefix / f"round-{key}" / "INDEX.md"
                if not delta.is_file():
                    write(directory / name, result)
                    entries = [f"# {prefix} round {key}", "summary.json"]
                    for path in sorted((run_root / "rounds" / key / "replays").glob("*/*.json")):
                        loc = project_replay(path, directory, f"{prefix}/round-{key}/{path.parent.name}/{path.stem}")
                        entries.append(loc)
                    publish(delta, ("\n".join(entries) + "\n").encode())
                lines.append(f"  - {delta.relative_to(directory).as_posix()}")
            for version in sorted(versions):
                file = f"versions/{version}/policy.mjs"
                if not (directory / file).is_file():
                    publish(directory / file, (versions[version] / "run" / "snapshots" / version / "policy.mjs").read_bytes())
                lines.append(f"- {file}")
            publish(directory / "INDEX.md", ("\n".join(lines) + "\n").encode())
            publish(directory / f"index-{number:03d}.md", ("\n".join(lines) + "\n").encode())
            self._history_generation = number
        return directory

    def __call__(self, lane, number, source, earlier, folder):
        from corsi.adapters.operators.agentic import scan

        artifact = folder / "agent" / f"{lane}.json"
        write(artifact, {"status": "preparing", "receipt": None})
        session = self.state / "sessions" / lane
        root = self.state / "turns" / f"{number:03d}" / lane
        workspace, logs = root / "workspace", root / "logs"
        root.mkdir(parents=True, exist_ok=True)
        before = self.history(number, earlier)
        parent_path = before / "parents" / f"{number:03d}" / f"{lane}.mjs"
        publish(parent_path, source)
        jobdir = self.output / "jobs" / f"{number:03d}" / lane
        jobdir.mkdir(parents=True, exist_ok=True)
        binding = digest(encode([str(self.output), lane, LANES[lane], self.model, self.config]))
        manager = self.session_manager(str(session), scope_id=binding[:32], binding=binding, backend="jiuwenswarm")
        receipt = None
        try:
            with manager.turn(attempt_id=f"attempt-{number - 1}", parent_snapshot=digest(source)) as lease:
                workspace.mkdir()
                logs.mkdir()
                publish(workspace / "policy.mjs", source)
                prompt = root / "TASK.md"
                continuation = (f"CONTINUATION: Start from the supplied final accepted policy. Previous run training, "
                    f"models, scripts and evidence are at {self.carry_from / 'jobs'}. Read the matching lane's numbered "
                    "round directories by path; copy any files you want to modify into your own job directory. "
                    "A verified previous training/probe cycle satisfies the initial learning requirement; "
                    "continue improving rather than rerunning the bootstrap solely for acceptance.\n") if self.carry_from else ""
                prompt.write_text(
                    continuation + instructions(lane, jobdir, Path(__file__).resolve().parent / 'learning.py')
                    + f"Six-player Tetris. You own the {lane} policy. {LANES[lane]}\n"
                    f"WORKSPACE: {workspace}\n"
                    f"Shared history INDEX: {before / 'INDEX.md'}. Read policy.mjs and that index with file tools. The latter points to historical "
                    "round standings, policy versions and replays. Treat the current policy as authoritative. "
                    f"Your product directory must contain only policy.mjs. Scratch, training and probe outputs go in {jobdir}. "
                    f"Frozen parent policies for local opponents: {before / 'parents' / f'{number:03d}'}. "
                    "Save an executable first improvement early; then alternate small local probes, diagnosis and checkpoints. "
                    "You may deliver policy.mjs repeatedly before finishing: later complete writes replace earlier ones. "
                    "Keep intermediate versions in your job directory; publish only complete runnable code to policy.mjs. "
                    "At the mutation deadline the current policy is collected even if the conversation has not finished. "
                    "Shared history is read-only evidence: never edit it. Export synchronous decide(snapshot, legalActions), returning an integer "
                    "index. Rank first, then maximize survival time. The next piece and opponent boards are unavailable. "
                    "The policy VM exposes Date.now() for optional timing. Imports and filesystem access are unavailable. "
                    "The host enforces a 100ms decision "
                    "limit. A timed-out decision leaves that piece to gravity. Policies can use fixed "
                    "operation counts for reproducible search. Bedrock rises "
                    "every 10 seconds and attacks go to a random survivor. "
                    f"Local tools via bash: /opt/corsi-env/bin/python {Path(__file__).resolve().parent / 'learning.py'} "
                    f"MODE --policy policy.mjs --engine /game/engine.js --output {jobdir}/UNIQUE_JOB "
                    "[--opponents PATH ...] [--episodes 2] [--seed INTEGER]. "
                    "MODE=probe plays six seats against the supplied opponents (default copies of policy), saves report.json and full replays. "
                    "Always probe your candidate before delivery. Use historical policy paths as opponents for useful comparisons. "
                    "MODE=distill additionally requires --teacher PATH: collects teacher action labels and trains a CPU 7-16-1 tanh network with linear skip. "
                    "MODE=self-play trains a CPU stochastic action scorer by rank reward against a rolling pool; "
                    "--checkpoint PATH resumes model.pt. Both export model.pt and standalone policy.mjs. "
                    "Copy exported policy.mjs into the product if adopting it. Put teacher sources and any scripts in your scratch directory. "
                    "Distillation lane: actually run distill with your search teacher, inspect loss and probe the export. "
                    "Self-play lane: actually run self-play, inspect rewards and probe the export. "
                    "Other lanes may freely rewrite their algorithms. No token or interaction limit; mutation time limit still applies. "
                    "Summarize diagnosis, changes, and absolute job report paths when done.",
                    encoding="utf-8")
                turn = dict(lease.turn, directory=str(session), model=self.model, driver=self.config,
                            history_policy="best_effort", max_product_bytes=512 * 1024 * 1024)
                write(artifact, {"status": "running", "receipt": None})
                self.driver.run_turn(turn, workspace, prompt, logs)
                receipt = lease.validate_delivery()
                delivered = scan(workspace, turn["max_product_bytes"])
                candidate = delivered.pop("policy.mjs", None)
                if delivered or not candidate or len(candidate) > 1024 * 1024:
                    raise ValueError("Invalid policy delivery surface")
                candidate.decode("utf-8")
            status = "completed_at_timeout" if receipt.get("stop_reason") == "mutation_timeout" else "completed"
        except (ValueError, RuntimeError, OSError) as exc:
            candidate, status = None, f"{type(exc).__name__}: {exc}"
        if receipt is None and "lease" in locals():
            receipt = lease.load_receipt()
        saved = logs / "stopped-policy.mjs"
        if candidate is None and saved.is_file() and receipt and receipt.get("safe_to_resume"):
            draft = saved.read_bytes()
            if 0 < len(draft) <= 1024 * 1024:
                draft.decode("utf-8")
                candidate = draft
                status += "; evaluating saved policy"
        final = logs / "jiuwen-turn-output.txt"
        prior_jobs = ([p / lane for p in sorted((self.carry_from / 'jobs').iterdir(), reverse=True)
                       if p.is_dir() and p.name.isdigit()] if self.carry_from and
                      (self.carry_from / 'jobs').is_dir() else [])
        training = learning_evidence(lane, jobdir, prior_jobdirs=prior_jobs)
        if candidate is not None and not training['passed']:
            candidate = None
            status += "; training requirement unmet; retaining parent"
        reports = []
        for path in sorted(jobdir.rglob("report.json")):
            try:
                report = read(path)
                if not isinstance(report, dict):
                    continue
                reports.append({"path": str(path), "mode": report.get("mode"),
                                "complete": report.get("complete"),
                                "episodes": report.get("episodes"), "losses": report.get("losses")})
            except (OSError, ValueError):
                continue
        write(artifact, {"status": status, "receipt": receipt,
                         "learning_requirement": training,
                         "learning_reports": reports,
                         "summary": final.read_text(encoding="utf-8") if final.is_file() else None})
        return candidate, str(artifact.relative_to(self.output))


def project_replay(path, directory, relative):
    replay = read(path)
    record = replay["record"]
    sequences = {kind: record.pop(kind) for kind in ("actions", "events", "snapshots")}
    sequences["decisions"] = replay.pop("decisions")
    files = {}
    for kind, rows in sequences.items():
        files[kind] = []
        for index in range(0, len(rows), 32):
            name = f"{relative}/{kind}-{index // 32 + 1:03d}.jsonl"
            publish(directory / name, b"".join(encode(row) + b"\n" for row in rows[index:index + 32]))
            files[kind].append(name)
    index = f"{relative}/index.json"
    write(directory / index, {**replay, "files": files})
    return index
