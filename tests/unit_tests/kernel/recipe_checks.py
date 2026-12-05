# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recipe component whose required capability is intentionally unavailable."""

from corsi.substrate.configuration import fields


class UnsupportedDiagnose:
    required_capabilities = ("ask",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def diagnose(self, parent, rollout, ctx):
        raise AssertionError("Unsupported capabilities must be rejected during loading")
