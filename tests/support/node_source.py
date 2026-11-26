# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Isolated loss and replacement test of a published Node artifact."""

import json
import shutil

import pytest

from corsi.agents import node_source
from corsi.substrate.evaluation.evaluator import AdapterError


def assert_source_publication_recovery(
    tmp_path, monkeypatch, managed, descriptor, target, snapshot, task, broker,
    set_gateway, provider, reply, artifact_env,
):
    key = descriptor["key"]
    clone = tmp_path / "restore"
    clone.mkdir(mode=0o700)
    shutil.copyfile(managed / "environment.json", clone / "environment.json")
    for name in ("upstream", "prepared", "store", "artifacts"):
        (clone / name).mkdir()
    receipt, artifact = (clone / "artifacts" / (key + ext) for ext in (".json", ".tar.gz"))
    for path in (receipt, artifact):
        shutil.copyfile(managed / "artifacts" / path.name, path)
    # Keep the independent identity and omit all ancillary build evidence.
    identities = clone / "artifact-identities"
    identities.mkdir()
    shutil.copyfile(managed / identities.name / receipt.name, identities / receipt.name)
    restored = type(target)(target.directory, target.run_id + "-restore", dict(
        target.config, source_environment=str(clone),
    ))
    monkeypatch.setenv(artifact_env, str(clone / "artifacts"))

    async def unexpected_build(*args, **kwargs):
        pytest.fail("A previously published candidate was rebuilt")

    monkeypatch.setattr(node_source, "_build", unexpected_build)
    with provider([reply("restored")], host="0.0.0.0") as (url, requests):
        set_gateway(broker, url)
        receipt.unlink()
        artifact.unlink()
        with pytest.raises(AdapterError, match="Previously published .+ source artifact is missing"):
            restored.execute(snapshot.snapshot_id, task, timeout=90)
        assert not requests and not receipt.exists() and not artifact.exists()

        # A pair with a new, internally consistent digest must also be refused.
        artifact.write_bytes(b"replacement")
        receipt.write_text(json.dumps(dict(descriptor, sha256=node_source.sha256_file(artifact))))
        with pytest.raises(AdapterError, match="differs from recorded publication identity"):
            restored.execute(snapshot.snapshot_id, task, timeout=90)
        assert not requests

        for path in (receipt, artifact):
            shutil.copyfile(managed / "artifacts" / path.name, path)
        outcome = restored.execute(snapshot.snapshot_id, task, timeout=90)
        assert len(requests) == 1
        assert outcome["output"]["answer"] == "restored"
        identity = next(row for row in outcome["output"]["trace"] if row["type"] == "runtime_identity")
        assert identity["artifact"] == descriptor
