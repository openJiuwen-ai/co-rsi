# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for task container."""

import json
import os
import socket
from pathlib import Path

import pytest

from corsi.substrate.sandbox.docker_api import DockerAPI, DockerError

request = DockerAPI().request


def address(config):
    host = os.environ.get("CORSI_TEST_MODEL_HOST") or socket.gethostbyname(socket.gethostname())
    return dict(
        config,
        base_url=config["base_url"].replace("127.0.0.1", host),
        max_tokens=16384,
        reasoning_effort="high",
        llm_max_retries=1,
    )


def assert_owned_removed(trace):
    row = next(row for row in trace if row.get("type") == "task_container")
    for role, name in row["resources"].items():
        path = f"/networks/{name}" if role == "network" else f"/containers/{name}/json"
        with pytest.raises(RuntimeError, match="HTTP 404"):
            request("GET", path)


def assert_clean():
    for path in Path(os.environ["CORSI_TEST_BROKER_STATE"]).glob("*.json"):
        record = json.loads(path.read_text())
        if not (record["cleanup_confirmed"]):
            raise AssertionError
        assert_owned_removed([dict(type="task_container", resources=record["resources"])])


def assert_removed(engine, resources):
    for role, name in resources.items():
        with pytest.raises(DockerError) as error:
            engine.json(
                "GET", f"/networks/{name}" if role == "network" else f"/containers/{name}/json"
            )
        assert error.value.status == 404
