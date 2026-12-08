# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Checkpoint an existing native conversation between owned Broker turns."""

import hashlib
import math
import os
import posixpath
import shutil
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from filelock import FileLock

from corsi.adapters.workers.continuous_session.manager import read_json, write_json
from corsi.substrate.sandbox.agentic import execute_edit
from corsi.substrate.sandbox.client import client_from_environment


def validate_container_session(normalized):
    sandbox, session = normalized["sandbox"], normalized["session"]
    if sandbox["profile"] != "container" or sandbox["gateway_ref"] != session["model"]:
        raise ValueError("Container session requires a Broker image and the session model gateway")
    if session["backend"] == "jiuwenswarm":
        managed = "/opt/corsi-backends/jiuwenswarm"
        expected = dict(
            source_dir=posixpath.join(managed, "sources/jiuwenswarm"),
            core_source_dir=posixpath.join(managed, "sources/agent-core"),
            python_executable=posixpath.join(managed, "venv/bin/python"),
        )
        if any(session["driver"][key] != path for key, path in expected.items()):
            raise ValueError("JiuwenSwarm container session must use the image's pinned runtime")


class ContainerSession:
    def __init__(self, session, config):
        self.session = session
        self.config = config

    @property
    def checkpoint_root(self):
        return Path(self.session["directory"]) / "broker-checkpoints"

    @contextmanager
    def ownership(self, ctx, binding):
        root = self.checkpoint_root
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if root.is_symlink():
            raise ValueError("Session checkpoints cannot use a symlink")
        with FileLock(root / "owner.lock", timeout=0):
            self.recover_abandoned_turn(ctx, binding)
            if hasattr(ctx.record, "previous_execution_result"):
                ctx.record.allow_crash_retry()
            yield
            if not hasattr(ctx.record, "previous_execution_result"):
                (root / "pending.json").unlink(missing_ok=True)

    def recover_abandoned_turn(self, ctx, binding):
        root = self.checkpoint_root
        pending = root / "pending.json"
        state_path = root.parent / "session.json"
        if not state_path.exists() and not pending.exists():
            return
        state = read_json(state_path)
        if state["binding"] != binding or state["scope_id"] != self.session["scope_id"]:
            raise ValueError("Container checkpoints belong to a different session")
        if not pending.exists():
            # A turn cannot contact the Broker before the host claim is durable.
            if state["status"] == "active":
                state.pop("active_turn")
                state["status"] = "ready"
                write_json(state_path, state)
            return
        claim = read_json(pending)
        if claim["run_id"] != ctx.config["run_id"] or claim["binding"] != binding:
            raise ValueError("Pending container turn belongs to a different session")
        # The host lease has ended. Delete also fences a delayed Broker create.
        broker = client_from_environment()
        if broker.url.geturl() != claim["url"]:
            raise ValueError("Session recovery requires the original Broker endpoint")
        owned = {key: claim[key] for key in ("run_id", "execution_id")}
        if not broker.call("delete", owned).get("cleanup_confirmed"):
            raise ValueError("Previous container session execution is still uncertain")
        previous = claim["previous_state"]
        if state != previous:
            turn = state.get("active_turn", state.get("last_turn", {}))
            if turn.get("attempt_id") != claim["attempt_id"]:
                raise ValueError("Pending container turn differs from the active session")
        committed = None
        if claim["managed"]:
            committed = ctx.record.previous_execution_result(claim["outer_execution_id"])
            if committed is None:
                raise ValueError("Previous outer execution cannot be located")
        if committed and committed["status"] == "completed":
            if state["status"] != "ready" or state["sequence"] != previous["sequence"] + 1:
                raise ValueError("Completed execution is missing its session checkpoint")
        else:
            # Discard even a ready checkpoint if its Optimize result was not admitted.
            orphan = root / str(previous["sequence"] + 1)
            if orphan.exists():
                shutil.rmtree(orphan)
            token = hashlib.sha256((self.session["scope_id"] + "\0" + claim["attempt_id"]).encode()).hexdigest()
            (root.parent / "receipts" / (token + ".json")).unlink(missing_ok=True)
            write_json(state_path, previous)
        pending.unlink()

    def prepare_session(self, lease, state, ctx):
        turn = lease.turn
        root = self.checkpoint_root
        if turn["previous_session_id"] is not None:
            shutil.copytree(root / str(turn["sequence"] - 1), state / "conversation", symlinks=True)
        else:
            (state / "conversation").mkdir()
            (state / "conversation/.initial").touch()
        broker = client_from_environment()
        outer_execution_id = os.environ["CORSI_EXECUTION_ID"]
        managed = hasattr(ctx.record, "previous_execution_result")
        write_json(
            root / "pending.json",
            dict(
                binding=turn["binding"],
                attempt_id=turn["attempt_id"],
                run_id=ctx.config["run_id"],
                execution_id=outer_execution_id + ":edit",
                outer_execution_id=outer_execution_id,
                managed=managed,
                previous_state=lease.state,
                url=broker.url.geturl(),
                deadline=min(
                    time.time() + self.config["timeout"],
                    float(os.environ.get("CORSI_EXECUTION_DEADLINE", "inf")),
                ),
            ),
        )
        payload = {key: value for key, value in turn.items() if key != "receipt_path"}
        for key in ("model", "driver", "adapter", "history_policy"):
            payload[key] = self.session[key]
        if payload["adapter"] == {
            "module": "adapters.workers.continuous_session.drivers.jiuwenswarm",
            "name": "JiuwenSwarmSessionDriver",
        }:
            # Published images before the relocation only import the old path.
            payload["adapter"] = dict(payload["adapter"], module="corsi." + payload["adapter"]["module"])
        payload["max_product_bytes"] = self.config["max_product_bytes"]
        write_json(state / "broker-session.json", payload)

    def execute(self, command, root, ctx):
        broker = client_from_environment()
        if "native_session_v1" not in broker.health().get("capabilities", ()):
            raise ValueError("Upgrade the Broker to support native container sessions")
        task = None
        if self.session["backend"] == "jiuwenswarm":
            driver = self.session["driver"]
            task = dict(
                backend="jiuwenswarm",
                worker=True,
                native_session=True,
                config=dict(model_name=self.session["model"], max_tokens=driver["max_tokens"]),
                max_turns=driver["max_turns"],
                upstream_stream=True,
            )
        command = dict(
            command,
            workspace="/tmp/task",
            stdin=None,
            argv=["/opt/corsi-env/bin/python", "-B", "-m", "corsi.substrate.sandbox.session"],
        )
        result = execute_edit(self.config, command, root, ctx, client=broker, task=task, record_result=False)
        if result["status"] == "completed":
            # Keep private conversation bytes outside ordinary execution artifacts.
            (root / "state/conversation").rename(root / "conversation")
        return result

    def prepare_delivery(self, lease, state):
        turn = lease.turn
        receipt = read_json(state / "broker-session-receipt.json")
        for key in ("schema", "scope_id", "binding", "backend", "attempt_id", "sequence", "parent_snapshot"):
            if receipt.get(key) != turn[key]:
                raise ValueError("Container session receipt does not match the leased turn")
        session = receipt.get("native_session_id")
        finished_at = receipt.get("finished_at")
        claim = read_json(self.checkpoint_root / "pending.json")
        if type(finished_at) not in (int, float) or not math.isfinite(finished_at) or finished_at > claim["deadline"]:
            raise ValueError("Container session delivery exceeded its deadline")
        invalid = "Container turn did not return a verified native checkpoint"
        if receipt.get("status") != "completed" or receipt.get("safe_to_resume") is not True:
            raise ValueError(invalid)
        if not isinstance(session, str) or not session or turn["previous_session_id"] not in (None, session):
            raise ValueError(invalid)
        root = self.checkpoint_root
        with TemporaryDirectory(dir=root, prefix=".staging-") as staging:
            checkpoint = Path(staging) / "checkpoint"
            shutil.copytree(state.parent / "conversation", checkpoint)
            checkpoint.rename(root / str(turn["sequence"]))
        write_json(Path(turn["receipt_path"]), receipt)
