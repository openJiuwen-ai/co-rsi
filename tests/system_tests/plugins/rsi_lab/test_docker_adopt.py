# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise adoption, stop and cleanup against the real Docker daemon."""

import os
import subprocess
import time
import uuid

import pytest

from tests.support.rsi_lab import external


@pytest.mark.skipif(
    not os.environ.get("CORSI_LAB_ADOPT_TEST_IMAGE"),
    reason="Set CORSI_LAB_ADOPT_TEST_IMAGE for real Docker adoption",
)
def test_real_docker_adopt_stop_and_delete_preserve_external_volume(external, monkeypatch):
    core, root, source, _, _, call = external
    monkeypatch.undo()  # Real Docker observation and copying; only unrelated discovery is excluded.
    monkeypatch.setattr(core, "list_containers", lambda **kwargs: [])
    monkeypatch.setattr(core, "_volume_descriptors", lambda *args: [])
    unique = uuid.uuid4().hex[:12]
    name, volume = "external-adopt-test-" + unique, "external-adopt-volume-" + unique
    directory = "/storage/run with space'and;punctuation"
    image = os.environ["CORSI_LAB_ADOPT_TEST_IMAGE"]

    def docker(*args, check=True):
        return subprocess.run(
            [core._docker_bin(), *args], capture_output=True, text=True, check=check, timeout=50
        )

    container_id = None
    try:
        docker("volume", "create", volume)
        container_id = docker(
            "run",
            "-d",
            "--network",
            "none",
            "--name",
            name,
            "--mount",
            f"type=volume,source={volume},target=/storage",
            "--entrypoint",
            "sleep",
            image,
            "600",
        ).stdout.strip()
        docker("exec", container_id, "mkdir", "-p", directory)
        docker("cp", str(source) + "/.", container_id + ":" + directory)
        result = call(name="docker-case", container=name, run_dir=directory)
        assert result["success"], result
        assert result["container_id"] == container_id
        assert result["execution"]["status"] == "running"
        assert call("/api/runs", "GET")["runs"][0]["execution"]["status"] == "running"
        detail = call("/api/run", "GET", name="docker-case", refresh=True)
        assert detail["success"] and detail["phase"]["max_attempts"] == 7
        assert not detail["sync"].get("sync_error"), detail["sync"]
        assert call("/api/stop", name="docker-case")["status"] == "stopping"
        until = time.monotonic() + 45
        while time.monotonic() < until:
            if core.read_jobs(root)["jobs"]["docker-case"]["status"] == "stopped":
                break
            time.sleep(0.1)
        assert core.read_jobs(root)["jobs"]["docker-case"]["status"] == "stopped"
        assert (
            docker("inspect", "--format", "{{.State.Running}}", container_id).stdout.strip()
            == "false"
        )
        assert call("/api/delete", name="docker-case", confirm=True)["success"]
        assert docker("volume", "inspect", "--format", "{{.Name}}", volume).stdout.strip() == volume
    finally:
        if container_id:
            docker("rm", "-f", container_id, check=False)
        docker("volume", "rm", volume, check=False)
