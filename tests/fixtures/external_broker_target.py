# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""External acceptance Target and Benchmark, imported from outside the checkout."""

import base64
import json
import os
import time
from pathlib import Path

from corsi.contracts.benchmark import (
    AdapterError,
    TargetBrokerRequirements,
    Task,
    accuracy,
    prepared_benchmark,
)
from corsi.substrate.configuration import fields
from corsi.substrate.metering.external_usage import collect_usage, usage_is_complete
from corsi.substrate.sandbox.audit import decode_audit
from corsi.substrate.sandbox.client import SandboxError, client_from_environment
from corsi.substrate.sandbox.payload import stdout_bytes
from corsi.substrate.storage.archive import Archive

TASK = """
import json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

task = json.loads(sys.argv[1])
request = urllib.request.Request(
    os.environ["OPENAI_BASE_URL"] + "/chat/completions",
    json.dumps({"messages": [{"role": "user", "content": json.dumps(task)}]}).encode(),
    {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
)
with urllib.request.urlopen(request, timeout=15) as response:
    answer = json.load(response)["choices"][0]["message"]["content"]
budget_denied = False
if (task["task_id"], task["repetition"]) == ("val-a", 0):
    try:
        urllib.request.urlopen(request, timeout=15)
    except urllib.error.HTTPError as denied:
        assert denied.code == 403
        budget_denied = True
    assert budget_denied, "Broker allowed a second physical call"
if task["case"] == "slow":
    time.sleep(25)
value = {
    "answer": answer, "budget_denied": budget_denied,
    "ordinary_failure": task["case"] == "wrong" and task["repetition"] == 1,
}
Path("result.json").write_text(json.dumps(value))
print(json.dumps(value), flush=True)
if task["case"] == "facility":
    raise SystemExit(79)
"""


class Target:
    metering = "external"
    retry_safe = True
    execution_timeout = 45

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {}, required=("image",))

    @classmethod
    def broker_requirements(cls, config) -> TargetBrokerRequirements:
        return dict(
            container_image=config["image"],
            gateway_binding="external-fixture",
            max_calls=1,
            capabilities=["execution_artifacts_v1"],
            execution_artifacts={"result.json": True},
        )

    @classmethod
    def from_runtime(cls, config, runtime):
        assert "private_artifacts" not in runtime and "grading" not in runtime["conditions"]
        return cls(config, runtime)

    def __init__(self, config, runtime):
        self.config = config
        self.archive = Archive(Path(runtime["directory"]), runtime["run_id"])

    def execute(self, snapshot_id, task, *, timeout):
        start = time.monotonic()
        requirements = self.broker_requirements(self.config)
        deadline = min(time.time() + timeout, float(os.environ["CORSI_EXECUTION_DEADLINE"]))
        record = dict(
            task.public_input,
            task_id=task.task_id,
            repetition=task.repetition,
            snapshot_id=snapshot_id,
        )
        request = dict(
            run_id=self.archive.run_id,
            execution_id=os.environ["CORSI_EXECUTION_ID"],
            task_id=task.task_id,
            profile="container",
            deadline=deadline,
            image=requirements["container_image"],
            gateway_ref=requirements["gateway_binding"],
            max_calls=requirements["max_calls"],
            execution_artifacts=requirements["execution_artifacts"],
            argv=["/opt/corsi-env/bin/python", "-u", "-c", TASK, json.dumps(record)],
            files={},
            result_paths=[],
        )
        try:
            observed = client_from_environment().execute(request, artifact_archive=self.archive)
        except SandboxError as error:
            raise AdapterError(str(error), fatal=True) from error
        assert observed["cleanup_confirmed"]
        assert all(observed[key] == request[key] for key in ("run_id", "execution_id", "task_id"))
        result = observed["result"]
        usage = collect_usage(decode_audit(observed)["records"])
        published = observed["archived_execution_artifacts"]
        facts = dict(
            status="completed",
            elapsed=time.monotonic() - start,
            artifacts=published["references"],
            execution_artifacts=published["manifest"],
            broker_execution_id=observed["execution_id"],
            output=None,
            token_usage=dict(
                model=os.environ["MODEL_NAME"],
                provider="OpenAI",
                granularity="aggregate",
                complete=usage_is_complete(usage),
                call_count=usage.llm_calls,
                usage=dict(input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens),
            ),
        )
        if result["timed_out"] or result["exit_code"]:
            facts.update(status="failed", failure_kind=result.get("failure_kind"))
            raise AdapterError("External Task process failed", fatal=True, facts=facts)
        facts["output"] = json.loads(stdout_bytes(base64.b64decode(result["logs"])).splitlines()[-1])
        if facts["output"]["ordinary_failure"]:
            facts["status"] = "failed"
        return facts


class BranchOptimize:
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def optimize(self, workspace, diagnosis, context):
        content = workspace.read_bytes("solver.py")
        workspace.write_bytes("solver.py", content + f"# {diagnosis.summary}\n".encode())


class Benchmark:
    no_model = True
    retry_safe = True

    @classmethod
    def resolve_config(cls, config, *, base_dir):
        return fields(config, dict(facility=False))

    @classmethod
    def prepare(cls, config, context):
        tasks = [
            Task("val-a", "val-a/v1", "val", dict(case="ok")),
            Task("val-b", "val-b/v1", "val", dict(case="facility" if config["facility"] else "wrong")),
            Task("train-a", "train-a/v1", "train", dict(case="ok")),
            Task("train-b", "train-b/v1", "train", dict(case="slow")),
        ]
        return prepared_benchmark(
            tasks=tasks,
            public_artifacts=[],
            private_artifacts=[],
            grader_id="external-exact",
            runtime_id="external-container-v1",
            metrics={"score": accuracy()},
            execution={},
            grading={},
        )

    @classmethod
    def create(cls, prepared, context):
        return cls()

    def grade(self, task, result, *, timeout):
        payload = result["payload"]
        score = payload["answer"] == "42" and not payload["ordinary_failure"]
        return dict(scores={"score": int(score)}, artifacts=[])
