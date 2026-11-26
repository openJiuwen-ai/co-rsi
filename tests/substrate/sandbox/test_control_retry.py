# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Only idempotent cleanup/audit requests survive transient transport failure."""

import json

import pytest

from corsi.substrate.sandbox.audit import aggregate_usage, saved_audits
from corsi.substrate.sandbox.client import BrokerClient, SandboxError, reconcile_scopes
from tests.substrate.test_sandbox_audit_recovery import BilledEngine
from tests.substrate.test_sandbox_broker import SECRET, Broker, request, service


class InterruptedDelete(BilledEngine):
    def __init__(self, persistent=False):
        super().__init__()
        self.failures = 0
        self.persistent = persistent

    def request(self, method, path, body=None, **kwargs):
        if method == "DELETE" and (self.persistent or not self.failures):
            self.failures += 1
            if not self.persistent:
                super().request(method, path, body, **kwargs)
            # The HTTP caller cannot know whether the Docker deletion succeeded.
            raise TimeoutError("Docker response timed out")
        return super().request(method, path, body, **kwargs)


@pytest.mark.parametrize("persistent", [False, True])
def test_reconcile_real_http_timeout_keeps_cleanup_and_audit_separate(
    tmp_path, monkeypatch, persistent
):
    engine = InterruptedDelete(persistent)
    broker = Broker(
        tmp_path / "broker",
        SECRET,
        {"model": dict(llm=dict(api_key="fixture"))},
        ["local:test"],
        engine=engine,
    )
    scopes = tmp_path / "scopes"
    scopes.mkdir()
    path = scopes / "scope.json"
    with service(broker) as url:
        client = BrokerClient(url, SECRET)
        monkeypatch.setattr(
            "corsi.substrate.sandbox.miniagent.client_from_environment", lambda: client
        )
        client.call("create", request())
        client.call("start", dict(run_id="run", execution_id="execution"))
        path.write_text(
            json.dumps(
                dict(run_id="run", execution_id="execution", url=url, cleanup_confirmed=False)
            )
        )
        if persistent:
            with pytest.raises(SandboxError, match="HTTP 408"):
                reconcile_scopes(scopes)
            assert engine.failures == 3
            assert not json.loads(path.read_text())["cleanup_confirmed"]
            with pytest.raises(ValueError, match="incomplete"):
                saved_audits(scopes)
        else:
            audits = reconcile_scopes(scopes)
            assert reconcile_scopes(scopes) == audits and not engine.resources
            usage = aggregate_usage(audits, provider="fixture", model="fixture")
            assert usage["complete"] and usage["call_count"] == 1
            assert usage["usage"] == dict(input_tokens=8, output_tokens=2)


@pytest.mark.parametrize("persistent", [False, True])
def test_logs_retry_after_cleanup_does_not_repeat_execution(tmp_path, monkeypatch, persistent):
    broker = Broker(
        tmp_path / "broker",
        SECRET,
        {"model": dict(llm=dict(api_key="fixture"))},
        ["local:test"],
        engine=BilledEngine(),
    )
    original = broker.logs
    attempts = []
    available = False

    def logs(*args):
        attempts.append(args)
        if not available and (persistent or len(attempts) == 1):
            raise TimeoutError("temporary audit response timeout")
        return original(*args)

    broker.logs = logs
    with service(broker) as url:
        client = BrokerClient(url, SECRET)
        client.call("create", request())
        client.call("start", dict(run_id="run", execution_id="execution"))
        scopes = tmp_path / "scopes"
        scopes.mkdir()
        path = scopes / "scope.json"
        path.write_text(
            json.dumps(
                dict(run_id="run", execution_id="execution", url=url, cleanup_confirmed=False)
            )
        )
        monkeypatch.setattr(
            "corsi.substrate.sandbox.miniagent.client_from_environment", lambda: client
        )
        if persistent:
            with pytest.raises(SandboxError, match="HTTP 408"):
                reconcile_scopes(scopes)
            assert len(attempts) == 3 and json.loads(path.read_text())["cleanup_confirmed"]
            with pytest.raises(ValueError, match="incomplete"):
                saved_audits(scopes)
            available = True
        audits = reconcile_scopes(scopes)
        assert len(attempts) == (4 if persistent else 2)
        assert aggregate_usage(audits, provider="fixture", model="fixture")["call_count"] == 1
        assert not broker.engine.resources


@pytest.mark.parametrize("operation", ["create", "start", "wait", "delete", "logs"])
def test_authentication_failure_is_never_retried(tmp_path, operation):
    broker = Broker(tmp_path / "broker", SECRET, {}, ["local:test"], engine=BilledEngine())
    with service(broker) as url:
        client = BrokerClient(url, "wrong-secret-that-is-long-enough-00000")
        original = client._call_once
        calls = []

        def once(*args):
            calls.append(args)
            return original(*args)

        client._call_once = once
        with pytest.raises(SandboxError, match="HTTP 403"):
            client.call(
                operation,
                request()
                if operation == "create"
                else dict(run_id="run", execution_id="execution"),
            )
        assert len(calls) == 1
