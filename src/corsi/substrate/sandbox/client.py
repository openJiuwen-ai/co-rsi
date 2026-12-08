# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Portable Broker client: no Docker transport or host process APIs."""

import hashlib
import hmac
import http.client
import json
import os
import posixpath
import time
from pathlib import Path
from urllib.parse import urlsplit

from .payload import MAX_BYTES


class SandboxError(RuntimeError):
    pass


class _TransientBrokerError(SandboxError):
    pass


class _HealthUnsupported(SandboxError):
    pass


class BrokerClient:
    def __init__(self, url, secret):
        parsed = urlsplit(url)
        url_error = "Invalid Broker service URL"
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError(url_error)
        if parsed.username or parsed.password:
            raise ValueError(url_error)
        if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            raise ValueError(url_error)
        if not isinstance(secret, str) or len(secret) < 32:
            raise ValueError("Broker authentication secret is required")
        self.url, self.secret = parsed, secret

    def health(self):
        """Return readiness metadata when the server supports the health operation."""
        try:
            return self.call("health", dict(run_id="cli-preflight", execution_id="health"))
        except _HealthUnsupported:
            return {}

    def call(self, operation, request):
        # Only idempotent recovery operations may be repeated after an ambiguous
        # transport failure. Each request has a 15s socket timeout; at most 3
        # attempts are made. Authentication/ownership errors are never retried.
        attempts = 3 if operation in {"delete", "logs"} else 1
        attempt = 1
        while True:
            try:
                return self._call_once(operation, request)
            except (
                _TransientBrokerError,
                TimeoutError,
                ConnectionError,
                http.client.HTTPException,
            ) as exc:
                if attempt == attempts:
                    if isinstance(exc, _TransientBrokerError):
                        raise SandboxError(str(exc)) from exc
                    raise
                time.sleep(0.2 * attempt)
                attempt += 1

    def _call_once(self, operation, request):
        if operation not in {"create", "start", "wait", "logs", "delete", "health"}:
            raise ValueError("Unsupported Broker operation")
        token = hmac.new(
            self.secret.encode(),
            json.dumps([request["run_id"], request["execution_id"]]).encode(),
            hashlib.sha256,
        ).hexdigest()
        connection_type = http.client.HTTPSConnection if self.url.scheme == "https" else http.client.HTTPConnection
        connection = connection_type(self.url.hostname, self.url.port, timeout=15)
        try:
            connection.request(
                "POST",
                posixpath.join("/v1", operation),
                json.dumps(request).encode(),
                {"Content-Type": "application/json", "Authorization": "Bearer " + token},
            )
            response = connection.getresponse()
            raw = response.read(MAX_BYTES * 4 + 1)
            if len(raw) > MAX_BYTES * 4:
                raise SandboxError("Broker response exceeds limit")
            if response.status != 200:
                if operation == "health" and response.status in (400, 404, 405, 501):
                    raise _HealthUnsupported("Broker health operation is unavailable")
                error = _TransientBrokerError if response.status in (408, 429, 500, 502, 503, 504) else SandboxError
                raise error(f"Broker {operation} failed (HTTP {response.status}); retain execution identity")
            return json.loads(raw)
        finally:
            connection.close()

    def execute(self, request, *, cancelled=lambda: False):
        scope = {k: request[k] for k in ("run_id", "execution_id")}
        receipt = None
        scope_directory = os.environ.get("CORSI_SANDBOX_SCOPES")
        if scope_directory:
            directory = Path(scope_directory)
            directory.mkdir(parents=True, exist_ok=True)
            receipt = directory / (hashlib.sha256(json.dumps(scope).encode()).hexdigest() + ".json")
            save_scope(receipt, dict(scope, url=self.url.geturl(), cleanup_confirmed=False))
        result = None
        try:
            self.call("create", request)
            self.call("start", scope)
            while True:
                if cancelled():
                    raise SandboxError("Sandbox execution cancelled")
                result = self.call("wait", scope)
                if "result" in result:
                    break
                if time.time() >= request["deadline"]:
                    raise SandboxError("Sandbox execution deadline reached")
                time.sleep(0.1)
        finally:
            cleanup = self.call("delete", scope)
            if not cleanup.get("cleanup_confirmed"):
                raise SandboxError("Sandbox cleanup is not confirmed")
            if receipt is not None:
                record = dict(scope, url=self.url.geturl(), cleanup_confirmed=True)
                save_scope(receipt, record)
                capture_audit(self, scope, receipt, record)
        return dict(result, cleanup_confirmed=True)


def save_scope(path, record):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w") as stream:
        json.dump(record, stream)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)
    if os.name == "posix":
        descriptor = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def capture_audit(client, scope, path, record):
    from .audit import decode_audit

    observation = client.call("logs", scope)
    deleted_before_create = (
        observation.get("task_id") == "cancelled-before-create"
        and observation.get("status") == "deleted"
        and observation.get("cleanup_confirmed") is True
    )
    if deleted_before_create and observation.get("resources") == {} and observation.get("image_id") is None:
        # The broker's tombstone prevents a delayed create from admitting this scope.
        record = dict(record, not_admitted=True)
        audit = {"records": []}
    else:
        audit = decode_audit(observation)
    save_scope(path, dict(record, audit=audit, audit_saved=True))


def reconcile_scopes(directory):
    """Called only after the owning Worker has positively terminated."""
    for path in sorted(Path(directory).glob("*.json")):
        record = json.loads(path.read_text())
        if record["cleanup_confirmed"] and record.get("audit_saved"):
            continue
        client = client_from_environment()
        if client.url.geturl() != record["url"]:
            raise SandboxError("Broker endpoint changed during execution recovery")
        scope = {key: record[key] for key in ("run_id", "execution_id")}
        if not record["cleanup_confirmed"]:
            result = client.call("delete", scope)
            if not result.get("cleanup_confirmed"):
                raise SandboxError("Sandbox cleanup is not confirmed")
            record = dict(record, cleanup_confirmed=True)
            save_scope(path, record)
        capture_audit(client, scope, path, record)
    from .audit import saved_audits

    return saved_audits(directory)


def client_from_environment():
    return BrokerClient(
        os.environ["CORSI_BROKER_URL"],
        Path(os.environ["CORSI_BROKER_SECRET_FILE"]).read_text().strip(),
    )
