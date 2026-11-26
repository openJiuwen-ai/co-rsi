# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare immutable Python source candidates and evaluate through the Broker."""

from corsi.adapters.targets.harness.source import SourceArtifactTarget
from corsi.agents.jiuwenswarm import materialize_benchmark
from corsi.agents.jiuwenswarm.runner import JiuwenSwarmAdapter
from corsi.agents.jiuwenswarm.source import CORE_FILE
from corsi.agents.jiuwenswarm.source.build import candidate_artifact


class JiuwenSwarmSourceAdapter(SourceArtifactTarget, JiuwenSwarmAdapter):
    name = "jiuwenswarm-source"
    core_file = CORE_FILE
    candidate_artifact = staticmethod(candidate_artifact)
    materialize_peripherals = staticmethod(materialize_benchmark)

    def __init__(self, llm_config, *, source_build_identity, **options):
        if source_build_identity.get("task_image") != options.get("container_image"):
            raise ValueError("Frozen JiuwenSwarm source Task image differs from its build identity")
        super().__init__(llm_config, source_build_identity=source_build_identity, **options)
