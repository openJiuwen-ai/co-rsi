# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline worker model for the paper recipe e2e: answers the diagnose and mutate calls deterministically."""

import json
from types import SimpleNamespace

from corsi.substrate.configuration import fields

CONCL = "sections/conclusion.tex"
OLD = "$1.3\\times$ speedup"
NEW = "$1.8\\times$ speedup"


class Usage:
    @staticmethod
    def model_dump(**kwargs):
        return dict(input_tokens=100, output_tokens=50)


class PaperWorker:
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    async def invoke(self, *, messages):
        data = json.loads(messages[-1]["content"])
        if "objective" in data:  # mutate
            response = dict(operations=[dict(op="replace", path=CONCL, old_text=OLD, new_text=NEW)])
        else:  # diagnose
            task_ids = [
                i["task_id"] for i in data["rollout"]["items"] if i["task_id"] == "train:" + CONCL
            ]
            response = dict(
                summary="Make the conclusion consistent with the abstract.\n\nAcceptance checks:\n"
                "- the conclusion reports the same speedup as the abstract\n",
                findings=[
                    dict(
                        observation="conclusion reports 1.3x while the abstract reports 1.8x",
                        hypothesis="stale number; edit one sentence of the conclusion",
                        task_ids=task_ids,
                        paths=[CONCL],
                        components=["soundness"],
                        insufficient_evidence="",
                    )
                ],
            )
        return SimpleNamespace(
            content=json.dumps(response), usage_metadata=Usage(), response_model="offline"
        )
