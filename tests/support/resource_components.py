# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Components whose input semantics deliberately differ from field-name guesses."""

from corsi.substrate.configuration import fields

from .recipe_components import Target


class DeclaredTarget(Target):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, dict(train="subset-name", kind="file"), ("dataset_path",))
        result["dataset_path"] = str((base_dir / result["dataset_path"]).resolve())
        return result

    @classmethod
    def input_resources(cls, config):
        return [dict(field="dataset_path", path=config["dataset_path"], kind=config["kind"])]


class NoInputs(Target):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(
            config,
            dict(
                train="subset-name",
                manifest="logical-name",
                environment="production",
                source_dir="logical-dataset",
                python_executable="runtime-label",
            ),
        )

    @classmethod
    def input_resources(cls, config):
        return []


class BadDeclaration(Target):
    @classmethod
    def input_resources(cls, config):
        return [dict(field="dataset", path="relative.json", kind="file")]
