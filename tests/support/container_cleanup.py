# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Owned task cleanup after interruption of a supervised worker."""

import json
import time


class ContainerWorker:
    def run(self, payload):
        from corsi.substrate.sandbox.miniagent import client_from_environment

        return client_from_environment().execute(payload)


def assert_outer_timeout_cleanup(tmp_path, monkeypatch, *, broker_type, image):
    from corsi.kernel.execution.supervisor import ProcessExecutor
    from tests.support.sandbox_broker import service

    secret = "acceptance-timeout-secret-" * 2
    secret_file = tmp_path / "auth"
    secret_file.write_text(secret)
    broker = broker_type(
        tmp_path / "broker",
        secret,
        {
            "fixture": dict(
                llm=dict(
                    api_key="synthetic",
                    base_url="http://127.0.0.1:9/v1",
                    model_name="fixture",
                    max_tokens=16,
                ),
                max_calls=2,
                timeout=1,
            )
        },
        [image],
    )
    payload = dict(
        run_id="timeout-test",
        execution_id="task",
        task_id="one",
        profile="container",
        deadline=time.time() + 30,
        image=image,
        argv=["/opt/corsi-env/bin/python", "-c", "import time; time.sleep(60)"],
        files={},
        result_paths=[],
        gateway_ref="fixture",
    )
    try:
        with service(broker) as url:
            monkeypatch.setenv("CORSI_BROKER_URL", url)
            monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret_file))
            executor = ProcessExecutor(tmp_path / "executions")
            result = executor.execute(
                "outer",
                dict(module="tests.support.container_cleanup", name="ContainerWorker"),
                "run",
                [payload],
                timeout=3,
            )
            assert result["reason"] == "timeout"
            assert broker.logs("timeout-test", "task")["cleanup_confirmed"]
            for path in (tmp_path / "executions").glob("*/sandbox-scopes/*.json"):
                assert json.loads(path.read_text())["cleanup_confirmed"]
    finally:
        for path in (tmp_path / "broker").glob("*.json"):
            record = json.loads(path.read_text())
            broker.delete(record["run_id"], record["execution_id"])
