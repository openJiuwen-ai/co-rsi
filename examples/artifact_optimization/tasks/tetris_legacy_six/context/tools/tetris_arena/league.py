# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Paired six-player evolution with one independently owned session per lane."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
from tempfile import NamedTemporaryFile
from datetime import datetime, timezone


HERE = Path(__file__).resolve().parent
BATTLE = HERE.parent / "tetris_battle"
LANES = {
    "expectimax": "Build a chance-node lookahead based on possible future pieces.",
    "monte-carlo": "Use bounded rollouts with common future piece and garbage samples.",
    "tactics": "Use a tactical state machine with distinct placement modes.",
    "adaptive": "Adapt tactics to observable opponents and incoming garbage using per-match state.",
    "distillation": "Explore a compact policy that approximates a search teacher.",
    "self-play": "Explore policy learning from local arena outcomes and match history.",
}
RULES = {"maxTicks": 18000, "decisionMs": 100, "bedrockMs": 10000}


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def publish(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(content)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write(path, value):
    publish(path, encode(value))


def read(path):
    return json.loads(path.read_bytes())


def rotations(players):
    return [players[i:] + players[:i] for i in range(len(players))]


def standings(end, eliminations, winner):
    if type(end) is not int or not 0 <= end <= RULES["maxTicks"]:
        raise ValueError("Invalid terminal tick")
    if any(t is not None and (type(t) is not int or not 0 <= t <= end)
           for t in eliminations.values()):
        raise ValueError("Invalid elimination tick")
    if winner is not None and (winner not in eliminations or eliminations[winner] is not None):
        raise ValueError("Invalid winner")
    result = {}
    for player, eliminated in eliminations.items():
        # A real winner outranks surviving players at the safety cap.
        category = (2, end) if player == winner else (
            (1, end) if eliminated is None else (0, eliminated))
        result[player] = {"survival_ticks": end if eliminated is None else eliminated,
                          "category": category}
    for row in result.values():
        key = row["category"]
        row["rank"] = 1 + sum(p["category"] > key for p in result.values()) + (
            sum(p["category"] == key for p in result.values()) - 1) / 2
    for row in result.values():
        del row["category"]
    return result


def compare(matches, player):
    rows = [match["standings"][player] for match in matches]
    return {"rank": sum(r["rank"] for r in rows) / len(rows),
            "survival_ticks": sum(r["survival_ticks"] for r in rows) / len(rows)}


def better(new, old):
    return (new["rank"], -new["survival_ticks"]) < (old["rank"], -old["survival_ticks"])


class League:
    def __init__(self, root, state, engine, baseline, rounds, workers, mutate, round_timeout, carry_from=None):
        self.root = root
        self.state = state
        self.workers = workers
        self.mutate = mutate
        self.round_timeout = round_timeout
        self.version_root = root / "run" / "snapshots"
        self.archive = root / "run" / "archive.jsonl"
        self.runtime = state / "arena"
        self.runtime.mkdir(parents=True, exist_ok=True)
        files = {"arena.mjs": HERE / "arena.mjs", "policy-host.mjs": BATTLE / "policy-host.mjs", "engine.mjs": engine}
        identity = {"engine": digest(engine.read_bytes()), "rules": RULES, "rounds": rounds,
                    "mutate_timeout_seconds": round_timeout,
                    "lanes": list(LANES), "seed_policy": digest(baseline.read_bytes()),
                    "arena": {n: digest(p.read_bytes()) for n, p in files.items()}}
        previous = read(carry_from / "report.json") if carry_from is not None else None
        if previous is not None:
            if previous["status"] != "completed" or set(previous["lineup"]) != set(LANES):
                raise ValueError("Carry-over requires a completed arena and a full lineage")
            identity["carry_from"] = {"run_id": read(carry_from / "input" / "run-id.json")["run_id"],
                                      "lineup": previous["lineup"]}
        binding = root / "input" / "league.json"
        if binding.exists() and read(binding) != identity:
            raise ValueError("Arena configuration changed; use a new run directory")
        for name, source in files.items():
            shutil.copyfile(source, self.runtime / name)
        write(binding, identity)
        write(root / "input" / "artifact.json", {"template": "artifact:tetris_arena",
              "scenario_label": "Tetris 六人混合演进", "experiment": "artifact:" + root.name})
        # JSON is a YAML subset and is also readable by the RSI Lab run discovery.
        write(root / "input" / "recipe.yaml", {"name": root.name,
              "loop": {"max_attempts": rounds, "mutate_timeout_seconds": round_timeout},
              "evaluation": {"primary_metric": "rank"}, "operators": {"mutate": {"use": "tetris_arena"}}})
        if previous is None:
            self.parents = dict.fromkeys(LANES, self.version(baseline.read_bytes()))
            self.used_seeds = set()
        else:
            self.parents = {}
            for lane, key in previous["lineup"].items():
                source = (carry_from / "run" / "snapshots" / key / "policy.mjs").read_bytes()
                if digest(source) != key:
                    raise ValueError(f"Carry-over policy digest differs for {lane}")
                self.parents[lane] = self.version(source)
            self.used_seeds = {round_data["seed"] for round_data in previous["rounds"]}
        self.rounds = rounds
        run_identity = root / "input" / "run-id.json"
        if run_identity.is_file():
            self.run_id = read(run_identity)["run_id"]
        elif self.archive.is_file():
            first_event = json.loads(self.archive.read_bytes().splitlines()[0])["event"]
            self.run_id = first_event["run_id"]
            write(run_identity, {"run_id": self.run_id})
        else:
            self.run_id = secrets.token_hex(16)
            write(run_identity, {"run_id": self.run_id})

    def version(self, source):
        key = digest(source)
        path = self.version_root / key / "policy.mjs"
        if not path.exists():
            publish(path, source)
        return key

    def source(self, version):
        source = (self.version_root / version / "policy.mjs").read_bytes()
        if digest(source) != version:
            raise ValueError("Stored policy no longer matches its version")
        return source

    def event(self, kind, round_id, **extra):
        identity = f"{round_id}:{kind}"
        prior = self.archive.read_bytes() if self.archive.is_file() else b""
        if any(json.loads(line)["event"]["record_id"] == identity for line in prior.splitlines()):
            return
        data = dict(kind=kind, attempt_id=round_id, run_id=self.run_id, record_id=identity,
                    occurred_at=datetime.now(timezone.utc).isoformat(), **extra)
        publish(self.archive, prior + encode({"event": data}) + b"\n")

    def log(self, event, **details):
        path = self.root / "run" / "logs" / "runtime.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab") as stream:
            stream.write(encode({"event": event, "run_id": self.run_id,
                                 "time": datetime.now(timezone.utc).isoformat(), **details}) + b"\n")

    def game(self, seed, order, versions, path):
        if path.is_file():
            saved = read(path)
            if (saved["seed"], saved["order"], saved["versions"]) != (seed, order, versions):
                raise ValueError("Saved replay identity differs from the frozen match")
            return saved["summary"]
        roster = [{"id": name, "source": self.source(versions[name]).decode("utf-8")} for name in order]
        payload = encode(dict(seed=seed, roster=roster, **RULES))
        for _ in range(2):
            response = subprocess.run(["node", str(self.runtime / "arena.mjs")], input=payload,
                                      capture_output=True, check=True, timeout=180)
            game = json.loads(response.stdout)
            if "policy_timeout" not in game["invalid"].values():
                break
        record = game["record"]
        end = record["durationTicks"]
        if set(game["eliminations"]) != set(order) or not set(game["invalid"]) <= set(order):
            raise ValueError("Arena returned a different roster")
        if not game["invalid"] and not record["result"]["finished"] and end != RULES["maxTicks"]:
            raise ValueError("Unfinished game did not reach its tick limit")
        result = {"invalid": game["invalid"], "standings": None if game["invalid"] else
                  standings(end, game["eliminations"], record["result"]["winnerId"])}
        write(path, {"seed": seed, "order": order, "versions": versions,
                     "summary": result, "record": record, "decisions": game["decisions"]})
        return result

    def round(self, number, earlier):
        folder = self.root / "rounds" / f"{number:03d}"
        parents = self.parents.copy()
        candidates_path = folder / "candidates.json"
        if not candidates_path.is_file():
            with ThreadPoolExecutor(max_workers=len(LANES)) as agent_pool:
                def propose(item):
                    lane, parent = item
                    path = folder / "deliveries" / f"{lane}.json"
                    if path.is_file():
                        return lane, read(path)
                    try:
                        source, message = self.mutate(lane, number, self.source(parent), earlier, folder)
                    except Exception as exc:
                        source, message = None, f"{type(exc).__name__}: {exc}"
                    candidate = self.version(source) if source and digest(source) != parent else None
                    decision = {"version": candidate, "delivery": message}
                    write(path, decision)
                    return lane, decision
                candidates = dict(agent_pool.map(propose, parents.items()))
            write(candidates_path, candidates)
        else:
            candidates = read(candidates_path)
        plan_path = folder / "plan.json"
        if plan_path.is_file():
            plan = read(plan_path)
        else:
            used = self.used_seeds | {item["seed"] for item in earlier}
            seed = secrets.randbelow(0xffffffff) + 1
            while seed in used:
                seed = secrets.randbelow(0xffffffff) + 1
            seats = list(parents)
            secrets.SystemRandom().shuffle(seats)
            plan = {"seed": seed, "orders": rotations(seats), "parents": parents}
            write(plan_path, plan)
        if plan["parents"] != parents:
            raise ValueError("Round parent lineup drifted")

        def schedule(label, lineup):
            return [(plan["seed"], order, lineup, folder / "replays" / label / f"{i + 1}.json")
                    for i, order in enumerate(plan["orders"])]

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            base = list(pool.map(lambda args: self.game(*args), schedule("parents", parents)))
            if any(game["invalid"] for game in base):
                raise RuntimeError("The parent lineup failed runtime validation")
            matches = {}
            for lane, detail in candidates.items():
                key = detail["version"]
                if key:
                    args = schedule(lane, dict(parents, **{lane: key}))
                    matches[lane] = [pool.submit(self.game, *item) for item in args]
            decisions, next_parents = {}, parents.copy()
            for lane, detail in candidates.items():
                old = compare(base, lane)
                games = []
                for future in matches.get(lane, []):
                    try:
                        games.append(future.result())
                    except Exception as exc:
                        games.append({"invalid": {lane: f"{type(exc).__name__}: {exc}"}, "standings": None})
                errors = [game["invalid"] for game in games if game["invalid"]]
                new = compare(games, lane) if games and not errors else None
                promoted = new is not None and better(new, old)
                if promoted:
                    next_parents[lane] = detail["version"]
                decisions[lane] = dict(detail, parent=parents[lane], promoted=promoted,
                                       baseline=old, candidate=new, invalid=errors,
                                       retained=new if promoted else old,
                                       retained_version=next_parents[lane],
                                       retained_source="candidate" if promoted else "parent")
        leaderboard = [{"lane": lane, **compare(base, lane)} for lane in parents]
        leaderboard.sort(key=lambda row: (row["rank"], -row["survival_ticks"]))
        return {"round": number, "seed": plan["seed"], "decisions": decisions,
                "parent_leaderboard": leaderboard,
                "next_parents": next_parents, "matches": len(base) + sum(map(len, matches.values()))}

    def timed_round(self, number, completed):
        plan_id = f"attempt-{number - 1}"
        result_path = self.root / "rounds" / f"{number:03d}" / "result.json"
        if result_path.is_file():
            return read(result_path)
        self.event("attempt_started", plan_id)
        result = self.round(number, completed)
        write(result_path, result)
        return result

    def run(self):
        with (self.state / "run.lock").open("a+b") as lock:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            completed = []
            for i in range(1, self.rounds + 1):
                result = self.timed_round(i, completed)
                self.event("attempt_finished", f"attempt-{i - 1}", status="completed",
                           reason=f"{result['matches']} matches")
                self.parents = result["next_parents"]
                completed.append(result)
                if hasattr(self.mutate, "history"):
                    self.mutate.history(i + 1, completed)
                write(self.root / "report.json", {"status": "running", "rounds": completed, "lineup": self.parents})
                print(f"Arena round {i} complete ({result['matches']} matches)", flush=True)
            write(self.root / "report.json", {"status": "completed", "rounds": completed, "lineup": self.parents})
            write(self.root / "result.json", {"status": "stopped", "reason": "attempt_limit"})
            self.event("run_finished", f"attempt-{self.rounds - 1}", status="stopped", reason="attempt_limit")


def main():
    parser = argparse.ArgumentParser()
    for argument in ("engine", "output", "state"):
        parser.add_argument("--" + argument, required=True, type=Path)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--match-workers", type=int, default=1)
    parser.add_argument("--round-timeout", type=int, default=1800, metavar="SECONDS")
    parser.add_argument("--carry-from", type=Path)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()
    if min(args.rounds, args.match_workers, args.round_timeout) < 1:
        parser.error("rounds, match-workers and round-timeout must be positive")
    if os.getpid() != 1 and os.getppid() != 1:
        parser.error("run as the payload of a dedicated Docker container")
    args.state.mkdir(parents=True, exist_ok=True)
    if args.fixture:
        def mutate(lane, number, source, earlier, folder):
            return source + f"\n// fixture {lane} {number}\n".encode(), "offline fixture"
    else:
        from native import NativeMutator
        mutate = NativeMutator(args.output, args.state, args.carry_from, args.round_timeout)
    league = League(args.output, args.state, args.engine, BATTLE / "policy.mjs",
                    args.rounds, args.match_workers, mutate, args.round_timeout, args.carry_from)
    try:
        league.log("run_entered")
        league.run()
    except BaseException as exc:
        league.log("run_error", error=type(exc).__name__)
        write(args.output / "result.json", {"status": "failed", "reason": type(exc).__name__})
        raise
    finally:
        league.log("run_left")
        if not args.fixture:
            mutate.close()


if __name__ == "__main__":
    main()
