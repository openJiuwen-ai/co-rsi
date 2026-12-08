# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Translate the configured default model into the platform's metered client."""

import os
import sys
from pathlib import Path

import yaml


def main():
    args = [sys.executable, "-m", "examples.cannbench_operator.cannbench_product", *sys.argv[1:]]
    if os.environ.get("CORSI_EXPERIENCE_ENABLED", "0") == "1" and "--experience-config" not in args:
        config = yaml.safe_load(Path("/run/corsi-private/model-config/config.yaml").read_text())
        models = config["models"]["defaults"]
        selected = next((m for m in models if m.get("is_default")), models[0])["model_client_config"]
        from dotenv import dotenv_values

        values = {**dotenv_values("/run/corsi-private/model-config/.env"), **os.environ}
        key = selected["api_key"]
        if key.startswith("${") and key.endswith("}"):
            variable = key[2:-1]
            if variable not in values:
                raise KeyError(variable)
            key = values.get(variable)
        os.environ["CORSI_EXPERIENCE_API_KEY"] = key
        client = dict(
            module="corsi.substrate.metering.model_client",
            name="AgentCoreClient",
            config=dict(
                model=selected["model_name"],
                client_provider=selected["client_provider"],
                api_base=selected["api_base"],
                api_key_env="CORSI_EXPERIENCE_API_KEY",
                timeout=45,
                max_tokens=1024,
            ),
        )
        experience = dict(
            operator=dict(use="model_summary"),
            timeout=60,
            model=dict(
                client=client,
                provider=selected["client_provider"],
                model_name=selected["model_name"],
                normalization=dict(absent_cache_is_zero=True),
            ),
        )
        path = Path("/run/corsi-private/experience.yaml")
        path.write_text(yaml.safe_dump(experience))
        path.chmod(0o600)
        args += ["--experience-config", str(path)]
    os.execv(sys.executable, args)


if __name__ == "__main__":
    main()
