# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Finite Docker lifecycle operations with persistent execution ownership.

Run this trusted service inside a Linux container. Its clients use HTTP on all
host platforms; only this service is permitted to mount the Docker socket.
"""

import hashlib
import hmac
import json
import math
import os
import threading
import time
from pathlib import Path, PurePosixPath
from urllib.parse import quote, urlencode

from .docker_api import DockerAPI, DockerError
from .payload import audit_from_logs, decode_files, pack_files, relative_path, unpack_files


class BrokerUncertain(RuntimeError):
    """Ownership or termination cannot be established; do not replace execution."""


def scope_token(secret, run_id, execution_id):
    return hmac.new(secret.encode(), json.dumps([run_id, execution_id]).encode(), hashlib.sha256).hexdigest()


def validate_request(request):
    required = {
        "run_id",
        "execution_id",
        "task_id",
        "profile",
        "deadline",
        "image",
        "argv",
        "files",
        "result_paths",
        "gateway_ref",
    }
    if not isinstance(request, dict) or set(request) != required:
        raise ValueError("Invalid sandbox request fields")
    for key in ("run_id", "execution_id", "task_id", "image", "gateway_ref"):
        if not isinstance(request[key], str) or not request[key] or len(request[key]) > 512:
            raise ValueError("Invalid sandbox identity")
    if request["profile"] != "container":
        raise ValueError("Broker only accepts the container profile")
    if type(request["deadline"]) not in (int, float) or not math.isfinite(request["deadline"]):
        raise ValueError("Invalid fixed sandbox deadline")
    argv = request["argv"]
    if not isinstance(argv, list) or not 0 < len(argv) <= 256:
        raise ValueError("Invalid sandbox argv")
    if any(not isinstance(value, str) or "\x00" in value or len(value) > 65536 for value in argv):
        raise ValueError("Invalid sandbox argv")
    decode_files(request["files"])
    if not isinstance(request["result_paths"], list) or len(request["result_paths"]) > 64:
        raise ValueError("Invalid sandbox result manifest")
    for path in request["result_paths"]:
        relative_path(path)
    return request


class Broker:
    def __init__(self, directory, secret, gateways, images, *, engine=None):
        if not isinstance(secret, str) or len(secret) < 32:
            raise ValueError("Broker requires a random authentication secret")
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        (self.directory / "runs").mkdir(exist_ok=True, mode=0o700)
        self.secret, self.gateways = secret, gateways
        self.images = dict(images) if isinstance(images, dict) else dict.fromkeys(images)
        self.engine = engine if engine is not None else DockerAPI()
        self.lock = threading.RLock()
        self.execution_locks = {}

    def _lock(self, run_id, execution_id):
        with self.lock:
            return self.execution_locks.setdefault(self._key(run_id, execution_id), threading.RLock())

    @staticmethod
    def _key(run_id, execution_id):
        return hashlib.sha256(json.dumps([run_id, execution_id]).encode()).hexdigest()

    def _save(self, key, record):
        record["updated_at"] = time.time()
        target = self.directory / (key + ".json")
        temporary = target.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(record, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(target)
        descriptor = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

    def _bind_run_policy(self, request, image_id):
        key = "runs/" + hashlib.sha256(request["run_id"].encode()).hexdigest()
        path = self.directory / (key + ".json")
        gateway = self.gateways[request["gateway_ref"]]
        public_gateway = dict(gateway, llm={k: v for k, v in gateway["llm"].items() if k != "api_key"})
        fingerprint = hashlib.sha256(json.dumps(public_gateway, sort_keys=True).encode()).hexdigest()
        with self.lock:
            policy = json.loads(path.read_text()) if path.exists() else dict(images={}, gateways={})
            for section, identity, value in (
                ("images", request["image"], image_id),
                ("gateways", request["gateway_ref"], fingerprint),
            ):
                previous = policy[section].get(identity)
                if previous is not None and previous != value:
                    raise ValueError("Sandbox run policy changed; start a new run")
                policy[section][identity] = value
            self._save(key, policy)

    def _load(self, run_id, execution_id):
        key = self._key(run_id, execution_id)
        path = self.directory / (key + ".json")
        if not path.exists():
            raise ValueError("Unknown sandbox execution")
        return key, json.loads(path.read_text())

    def _owned(self, record, role, *, absent=False):
        name = record["resources"][role]
        kind = "networks" if role == "network" else "containers"
        suffix = "" if role == "network" else "/json"
        try:
            info = self.engine.json("GET", f"/{kind}/{name}{suffix}")
        except DockerError as error:
            if error.status == 404 and absent:
                return None
            raise BrokerUncertain("Managed Docker resource cannot be inspected") from error
        labels = info.get("Labels", {}) if role == "network" else info.get("Config", {}).get("Labels", {})
        expected = dict(record["labels"], **{"corsi.role": role})
        if any(labels.get(k) != v for k, v in expected.items()):
            raise BrokerUncertain("Docker resource ownership does not match")
        saved_id = record.get("resource_ids", {}).get(role)
        if saved_id is not None and info.get("Id") != saved_id:
            raise BrokerUncertain("Managed Docker resource identity changed")
        return info

    @staticmethod
    def _view(record):
        fields = (
            "run_id",
            "execution_id",
            "task_id",
            "profile",
            "status",
            "resources",
            "image_id",
            "cleanup_confirmed",
        )
        return {key: record[key] for key in fields}

    @staticmethod
    def task_mounts(request):
        return []

    def create(self, request):
        request = validate_request(request)
        with self._lock(request["run_id"], request["execution_id"]):
            key = self._key(request["run_id"], request["execution_id"])
            digest = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
            if (self.directory / (key + ".json")).exists():
                _, previous = self._load(request["run_id"], request["execution_id"])
                if previous["digest"] != digest:
                    raise ValueError("Conflicting sandbox execution payload")
                # A crashed create never restarts from scratch under the same identity.
                if previous["status"] == "creating":
                    raise BrokerUncertain("Interrupted creation requires owned-resource cleanup")
                return self._view(previous)
            if request["image"] not in self.images or request["gateway_ref"] not in self.gateways:
                raise ValueError("Sandbox image or gateway is not allowed")
            if time.time() >= request["deadline"]:
                raise TimeoutError("Sandbox deadline reached before creation")
            image_ref = self.images[request["image"]] or request["image"]
            image_path = quote(image_ref, safe="")
            image = self.engine.json("GET", f"/images/{image_path}/json")["Id"]
            mounts = self.task_mounts(request)
            self._bind_run_policy(request, image)
            name = "corsi-sb-" + key[:32]
            labels = {
                "corsi.run": request["run_id"],
                "corsi.execution": request["execution_id"],
                "corsi.task": request["task_id"],
            }
            fields = ("run_id", "execution_id", "task_id", "profile", "deadline", "result_paths", "gateway_ref")
            record = {key: request[key] for key in fields}
            record.update(
                digest=digest,
                image_id=image,
                status="creating",
                labels=labels,
                created_at=time.time(),
                resources=dict(task=name, gateway=name + "-gateway", network=name + "-network"),
                cleanup_confirmed=False,
            )
            self._save(key, record)
            resources = record["resources"]

            def created(role, path, body):
                value = self.engine.json("POST", path, body)
                record.setdefault("resource_ids", {})[role] = value["Id"]
                self._save(key, record)

            try:
                created(
                    "network",
                    "/networks/create",
                    dict(
                        Name=resources["network"],
                        Internal=True,
                        Driver="bridge",
                        Labels=dict(labels, **{"corsi.role": "network"}),
                    ),
                )
                from .gateways import chat

                code = Path(chat.__file__).read_text()
                gateway = dict(self.gateways[request["gateway_ref"]], warn_unknown_usage=True)
                base = dict(
                    Image=image,
                    Cmd=[],
                    HostConfig=dict(
                        CapDrop=["ALL"],
                        SecurityOpt=["no-new-privileges"],
                        Memory=128 * 1024**2,
                        PidsLimit=128,
                        LogConfig={
                            "Type": "json-file",
                            "Config": {"max-size": "16m", "max-file": "1"},
                        },
                        ReadonlyRootfs=True,
                        Tmpfs={"/tmp": "rw,noexec,nosuid,nodev,size=16m"},
                        NetworkMode="bridge",
                        Sysctls={"net.ipv4.ip_forward": "0", "net.ipv6.conf.all.forwarding": "0"},
                    ),
                )
                gateway_query = urlencode({"name": resources["gateway"]})
                created(
                    "gateway",
                    f"/containers/create?{gateway_query}",
                    dict(
                        base,
                        Entrypoint=["/opt/corsi-env/bin/python", "-B", "-u", "-c", code],
                        Env=[
                            "PYTHONDONTWRITEBYTECODE=1",
                            "CORSI_GATEWAY_AUDIT_STDOUT=1",
                            "CORSI_GATEWAY_CONFIG=" + json.dumps(gateway),
                        ],
                        Labels=dict(labels, **{"corsi.role": "gateway"}),
                        Healthcheck=dict(
                            Test=[
                                "CMD",
                                "/opt/corsi-env/bin/python",
                                "-c",
                                "import socket; socket.create_connection(('model-egress',8080),1).close()",
                            ],
                            Interval=200000000,
                            Timeout=1000000000,
                            Retries=10,
                        ),
                    ),
                )
                self.engine.json(
                    "POST",
                    f"/networks/{resources['network']}/connect",
                    dict(Container=resources["gateway"], EndpointConfig={"Aliases": ["model-egress"]}),
                )
                self.engine.json("POST", f"/containers/{resources['gateway']}/start")
                until = min(request["deadline"], time.time() + 10)
                while time.time() < until:
                    state = self._owned(record, "gateway")["State"]
                    if state.get("Health", {}).get("Status") == "healthy":
                        break
                    time.sleep(0.1)
                else:
                    raise TimeoutError("Sandbox gateway did not become ready")
                task_query = urlencode({"name": resources["task"]})
                created(
                    "task",
                    f"/containers/create?{task_query}",
                    dict(
                        Image=image,
                        Entrypoint=request["argv"],
                        Cmd=[],
                        WorkingDir="/tmp/task",
                        Env=[
                            "HOME=/tmp/home",
                            "PYTHONDONTWRITEBYTECODE=1",
                            "OPENAI_API_KEY=task-local-placeholder",
                            "OPENAI_BASE_URL=http://model-egress:8080/v1",
                            "CORSI_TASK_REQUEST=/tmp/task/corsi-task-request.json",
                        ],
                        HostConfig=dict(
                            NetworkMode=resources["network"],
                            CapDrop=["ALL"],
                            SecurityOpt=["no-new-privileges"],
                            Memory=2 * 1024**3,
                            PidsLimit=512,
                            Init=True,
                            **({"Mounts": mounts} if mounts else {}),
                            LogConfig={
                                "Type": "json-file",
                                "Config": {"max-size": "16m", "max-file": "1"},
                            },
                        ),
                        Labels=dict(labels, **{"corsi.role": "task"}),
                    ),
                )
                self.engine.request(
                    "PUT",
                    f"/containers/{resources['task']}/archive?path=/tmp",
                    pack_files(request["files"]),
                    archive=True,
                )
                record["status"] = "ready"
                self._save(key, record)
            except Exception:
                record["status"] = "setup_failed"
                self._save(key, record)
                raise
            return self._view(record)

    def start(self, run_id, execution_id):
        with self._lock(run_id, execution_id):
            key, record = self._load(run_id, execution_id)
            if record["status"] in ("running", "finished", "deleted"):
                return self._view(record)
            if record["status"] != "ready":
                raise BrokerUncertain("Sandbox cannot start from its recorded state")
            if time.time() >= record["deadline"]:
                raise TimeoutError("Sandbox deadline reached before start")
            self._owned(record, "task")
            if self._owned(record, "gateway")["State"].get("Health", {}).get("Status") != "healthy":
                raise BrokerUncertain("Sandbox gateway is not healthy")
            record["status"] = "starting"
            self._save(key, record)
            self.engine.json("POST", f"/containers/{record['resources']['task']}/start")
            record["status"] = "running"
            self._save(key, record)
            return self._view(record)

    def wait(self, run_id, execution_id):
        with self._lock(run_id, execution_id):
            key, record = self._load(run_id, execution_id)
            if "result" in record:
                return dict(self._view(record), result=record["result"])
            if record["status"] not in ("running", "starting"):
                raise BrokerUncertain("Sandbox has no running execution")
            info = self._owned(record, "task")
            state = info["State"]
            if state.get("Running") and time.time() >= record["deadline"]:
                record["timed_out"] = True
                self._save(key, record)
                self.engine.json("POST", f"/containers/{record['resources']['task']}/kill")
                return dict(self._view(record), timed_out=True)
            if state.get("Running"):
                gateway_state = self._owned(record, "gateway")["State"]
                if not gateway_state.get("Running") or gateway_state.get("Health", {}).get("Status") != "healthy":
                    record["gateway_failed"] = True
                    self._save(key, record)
                    self.engine.json("POST", f"/containers/{record['resources']['task']}/kill")
                return self._view(record)
            if record["status"] == "starting" and state.get("Status") == "created":
                raise BrokerUncertain("Task start was not confirmed")
            from datetime import datetime

            from .payload import MAX_BYTES

            finished_at = state.get("FinishedAt")
            if finished_at:
                finished = datetime.fromisoformat(finished_at.replace("Z", "+00:00"))
                if finished.timestamp() > record["deadline"]:
                    record["timed_out"] = True

            logs = self.engine.request(
                "GET",
                f"/containers/{record['resources']['task']}/logs?stdout=1&stderr=1&tail=10000",
            )
            if len(logs) > MAX_BYTES:
                raise ValueError("Sandbox logs exceed limit")
            import base64

            files = {}
            for path in record["result_paths"]:
                archive_path = quote(PurePosixPath("/tmp/task", relative_path(path)).as_posix(), safe="")
                raw = self.engine.request(
                    "GET",
                    f"/containers/{record['resources']['task']}/archive?path={archive_path}",
                )
                basename = path.rsplit("/", 1)[-1]
                values = unpack_files(raw, basename)
                for name, value in values.items():
                    target = path + name.removeprefix(basename)
                    if target in files:
                        raise ValueError("Overlapping sandbox result paths")
                    files[target] = value
                    if sum(len(v) for v in files.values()) > MAX_BYTES * 2:
                        raise ValueError("Combined sandbox result payload exceeds limit")
            decode_files(files)
            audit = self._gateway_audit(record)
            if record.get("gateway_failed"):
                raise BrokerUncertain("Model gateway failed during execution")
            record.update(
                status="finished",
                result=dict(
                    exit_code=state["ExitCode"],
                    logs=base64.b64encode(logs).decode(),
                    files=files,
                    audit=audit,
                    timed_out=record.get("timed_out", False),
                ),
            )
            self._save(key, record)
            return dict(self._view(record), result=record["result"])

    def logs(self, run_id, execution_id):
        with self._lock(run_id, execution_id):
            _, record = self._load(run_id, execution_id)
            return dict(
                self._view(record),
                result=record.get("result"),
                interrupted_audit=record.get("interrupted_audit"),
                audit_missing=record.get("audit_missing", False),
            )

    def _gateway_audit(self, record):
        """Read the newest audit even when Docker split it into log fragments."""
        self._owned(record, "gateway")
        name = record["resources"]["gateway"]
        for tail in (1, 8, 64, 512):
            raw = self.engine.request("GET", f"/containers/{name}/logs?stdout=1&stderr=0&tail={tail}")
            try:
                return audit_from_logs(raw, require_latest=True)
            except ValueError:
                continue
        raise ValueError("Latest gateway audit is unavailable")

    def _interrupted_gateway_audit(self, record):
        return self._gateway_audit(record)

    def _capture_interrupted_gateway_audit(self, record):
        if "result" in record or "interrupted_audit" in record:
            return False
        try:
            record["interrupted_audit"] = self._interrupted_gateway_audit(record)
        except (DockerError, BrokerUncertain, ValueError):
            record["audit_missing"] = True
        return True

    def delete(self, run_id, execution_id):
        with self._lock(run_id, execution_id):
            key = self._key(run_id, execution_id)
            if not (self.directory / (key + ".json")).exists():
                # Tombstone closes the race with a delayed create request.
                record = dict(
                    run_id=run_id,
                    execution_id=execution_id,
                    task_id="cancelled-before-create",
                    profile="container",
                    digest=None,
                    image_id=None,
                    status="deleted",
                    resources={},
                    cleanup_confirmed=True,
                    audit_missing=True,
                )
                self._save(key, record)
                return self._view(record)
            key, record = self._load(run_id, execution_id)
            if record["cleanup_confirmed"]:
                return self._view(record)
            task = self._owned(record, "task", absent=True)
            if task is not None and task["State"].get("Running"):
                self.engine.json("POST", f"/containers/{record['resources']['task']}/kill")
                cleanup_deadline = time.monotonic() + 5
                while self._owned(record, "task")["State"].get("Running"):
                    if time.monotonic() >= cleanup_deadline:
                        raise BrokerUncertain("Task termination was not confirmed")
                    time.sleep(0.05)
            if self._capture_interrupted_gateway_audit(record):
                self._save(key, record)
            for role in ("task", "gateway", "network"):
                if self._owned(record, role, absent=True) is None:
                    continue
                kind = "networks" if role == "network" else "containers"
                suffix = "" if role == "network" else "?force=1&v=1"
                self.engine.request("DELETE", f"/{kind}/{record['resources'][role]}{suffix}")
                if self._owned(record, role, absent=True) is not None:
                    raise BrokerUncertain("Sandbox deletion was not confirmed")
            record.update(status="deleted", cleanup_confirmed=True)
            self._save(key, record)
            return self._view(record)
