# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Execute Target and grading calls under the same process owner as operators."""

import importlib

from corsi.kernel.execution.supervisor import decode
from corsi.substrate.evaluation.evaluator import AdapterError


def construct(spec):
    cls = importlib.import_module(spec["module"])
    for part in spec["name"].split("."):
        cls = getattr(cls, part)
    if "runtime" in spec:
        instance = cls.from_runtime(spec.get("config", {}), spec["runtime"])
    else:
        instance = cls(**spec.get("config", {}))
    metering = spec.get("metering", getattr(instance, "metering", "none"))
    if metering not in ("gateway", "external", "none"):
        raise ValueError("Invalid metering declaration")
    instance.metering = metering
    return instance


def plan_dispatch(kernel, requests):
    """Optional Benchmark-owned batch assignment; the kernel only schedules waves.

    Plans are journaled before target execution, so recovery never reassigns an
    already-started measurement to a different device or comparison phase.
    """
    import hashlib
    import json
    from corsi.kernel.batching import _policy
    from corsi.kernel.execution.supervisor import encode
    cls = importlib.import_module(kernel.benchmark["module"])
    for part in kernel.benchmark["name"].split("."):
        cls = getattr(cls,part)
    enabled = getattr(cls,"batch_dispatch_enabled",None)
    if enabled is None or not enabled(kernel.benchmark.get("config",{})):
        return None
    identity = encode(requests)
    key = "evaluation-dispatch:" + hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    def validate(value):
        if (not isinstance(value,list) or len(value) != len(requests)
                or any(not isinstance(v,dict) or any(type(v.get(k)) is not int or v[k] < 0
                    for k in ("wave","phase")) for v in value)):
            raise ValueError("Benchmark dispatch requires one JSON assignment with nonnegative wave/phase per evaluation")
    return _policy(kernel,key,kernel.benchmark,"plan_evaluations",[requests],validate)

def recipe_bindings(config, prepared, directory, run_id, root_id):
    public = dict(
        directory=str(directory), run_id=run_id, root_id=root_id,
        public_artifacts=prepared["public_artifacts"],
        conditions=prepared["conditions"]["execution"],
    )
    private = dict(
        public, private_artifacts=prepared["private_artifacts"], conditions=prepared["conditions"],
    )
    return (
        dict(config["target"]["adapter"], runtime=public),
        dict(config["evaluation"]["benchmark"], runtime=private),
    )


def changed_preparation(benchmark, prepared):
    return next((
        key for key in ("grader_id", "runtime_id", "metrics", "failure_scores")
        if getattr(benchmark, key) != prepared["conditions"][key]
    ), None)


class ManagedEvaluation:
    # ProcessExecutor enforces the persisted execution deadline and confirms exit.
    enforces_timeout = True

    def __init__(self, executor, target, benchmark, cancelled=lambda: False):
        self.last_execution = None
        self.cancelled = cancelled
        self.executor, self.target_spec, self.benchmark_spec = executor, target, benchmark
        self.target, self.benchmark = construct(target), construct(benchmark)

    def _value(self, result):
        self.last_execution = result.get("execution") if result is not None else None
        if result is None:
            raise AdapterError("Launch was not confirmed before interruption", retryable=True)
        if result["status"] != "completed":
            bounded_timeout = (
                getattr(self.target, "allow_failure_scores", False)
                and (result.get("execution") or {}).get("termination_reason") == "timeout"
            )
            facts = dict(result.get("facts") or {})
            if result.get("sandbox_audits"):
                from corsi.substrate.sandbox.audit import aggregate_usage

                # Failed business execution does not erase a completed model bill.
                component = (
                    self.benchmark
                    if (self.last_execution or {}).get("method") == "grade"
                    else self.target
                )
                facts["token_usage"] = aggregate_usage(
                    result["sandbox_audits"],
                    provider=getattr(component, "usage_provider", ""),
                    model=getattr(component, "usage_model", ""),
                )
                facts["sandbox_audits"] = result["sandbox_audits"]
            raise AdapterError(
                result.get("reason", "execution failed"),
                retryable=result.get("retryable", False) or bounded_timeout,
                fatal=result.get("fatal", False),
                cancelled=result.get("cancelled", False),
                facts=facts,
            )
        return decode(result["value"])

    def recover(self, execution_id):
        return self._value(self.executor.recover(execution_id))

    def run(
        self,
        stage,
        task,
        output,
        snapshot_id,
        timeout,
        execution_id,
        *,
        deadline=None,
        previous_failures=None,
    ):
        args = [snapshot_id, task] if stage == "execute" else [task, output]
        spec = self.target_spec if stage == "execute" else self.benchmark_spec
        return self._value(
            self.executor.execute(
                execution_id,
                spec,
                ("execute_with_recovery" if previous_failures is not None else "execute")
                if stage == "execute"
                else "grade",
                args,
                timeout=timeout,
                deadline=deadline,
                kwargs=dict(
                    timeout=timeout,
                    **(
                        {"previous_failures": previous_failures}
                        if previous_failures is not None
                        else {}
                    ),
                ),
                cancelled=self.cancelled,
            )
        )


    def iterate(self, stage, task, output, snapshot_id, timeout, execution_id, *,
                deadline=None, previous_failures=None, cancelled=lambda: False):
        """Yield execution to the single-writer coordinator, without worker threads."""
        from corsi.kernel.scheduling import ExecutionRequest
        args = [snapshot_id, task] if stage == 'execute' else [task, output]
        spec = self.target_spec if stage == 'execute' else self.benchmark_spec
        result = yield ExecutionRequest((execution_id, spec,
            ('execute_with_recovery' if previous_failures is not None else 'execute')
                if stage == 'execute' else 'grade', args),
            dict(timeout=timeout, deadline=deadline,
                 kwargs=dict(timeout=timeout, **({'previous_failures': previous_failures}
                             if previous_failures is not None else {})),
                 cancelled=lambda: self.cancelled() or cancelled()))
        return self._value(result)
