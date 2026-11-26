# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One fixed operator, measured on its public suite throughout product tuning."""

import copy

from corsi.adapters.benchmarks.cannbench.benchmark import CannBenchOperators
from corsi.substrate.configuration import ConfigurationError


class CannBenchProductBenchmark(CannBenchOperators):
    def measure_experiment(self, project_bundle, manifest, *, timeout):
        """Run a source-only microprobe in the platform-selected verifier sandbox."""
        from corsi.adapters.benchmarks.cannbench.experiment import measure_experiment

        return measure_experiment(self, project_bundle, manifest, timeout=timeout)

    def measure_probe(self, project_bundle, request, *, timeout):
        """Diagnostic subset measurements; never produces a formal score."""
        from corsi.adapters.benchmarks.cannbench.profiling import measure

        return measure(self, project_bundle, request, timeout=timeout)

    def _official(self, task, data, project, *, timeout):
        import time
        from corsi.adapters.benchmarks.cannbench.profile_summary import select_representatives
        started = time.monotonic()
        result = super()._official(task, data, project, timeout=timeout)
        limits = self.config["profiling"]
        feedback = result.get("public_feedback", {})
        profiling = self
        if self.config["eval"].get("device_selection"):
            profiling = copy.copy(self)
            profiling.evaluation_dispatch = dict(device=feedback["device_assignment"]["device"],policy="paired-profiler")
        if limits["enabled"] and limits["automatic"] and task.split == "train":
            measurements = []
            probe_started = time.monotonic()
            selected = select_representatives(feedback.get("cases", []), limits["representative_cases"])
            for case_id in selected:
                remaining = min(limits["timeout"], limits["total_timeout"] - (time.monotonic() - probe_started),
                                timeout - (time.monotonic() - started))
                if remaining <= 0:
                    measurements.append(dict(available=False, case_id=case_id, reason="probe_time_budget_exhausted"))
                    break
                try:
                    value = profiling.measure_probe(data, dict(case_id=case_id.rsplit("_", 1)[-1],
                        metric_group="PipeUtilization"), timeout=remaining)
                except Exception:
                    value = dict(available=False, case_id=case_id, reason="representative_profile_unavailable")
                measurements.append(value)
            feedback["profiler"] = dict(available=any(v.get("available") for v in measurements),
                selection="slowest successful public case, then distinct shape/dtype/attrs",
                diagnostic_only=True, representative_cases=selected, measurements=measurements)
        return result

    def _feedback_facts(self, report, task, execution):
        import yaml

        from corsi.adapters.benchmarks.cannbench.benchmark import locate_tasks
        from corsi.adapters.benchmarks.cannbench.feedback import public_feedback

        # Specs, not report payloads, are the source of shape/dtype/attribute data.
        path = (
            locate_tasks(self.config["dataset_root"]) / task.public_input["spec_dir"] / "cases.yaml"
        )
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
        if report and not any(
            isinstance(op, dict)
            and op.get("rel_path") == task.public_input["spec_dir"]
            and op.get("operator") == task.public_input["official_name"]
            for op in report.get("operators", [])
        ):
            return {}
        public_cases = {}
        for case in raw.get("cases", []) if isinstance(raw, dict) else []:
            if isinstance(case, dict) and type(case.get("case_id")) in (str, int):
                key = f"{task.public_input['spec_dir']}_{case['case_id']}"
                public_cases[key] = {
                    k: case[k] for k in ("input_shape", "dtype", "attrs") if k in case
                }
        feedback = public_feedback(report, task, execution, public_cases)
        if execution.get("device_assignment"):
            feedback["device_assignment"] = execution["device_assignment"]
        return dict(public_feedback=feedback)
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.adapters.benchmarks.cannbench.profiling import normalize

        config = dict(config)
        profiling = normalize(config.pop("profiling", None))
        result = super().normalize_config(config, base_dir=base_dir)
        result["profiling"] = profiling
        if len(result["operators"]) != 1:
            raise ConfigurationError(
                "operators", "Product tuning requires exactly one fixed operator"
            )
        if (result["train"], result["val"], result["test"]) != (1, 1, 0):
            raise ConfigurationError("counts", "Product tuning requires train=1, val=1, test=0")
        if result["mode"] != "official":
            raise ConfigurationError("mode", "Product tuning requires official verification")
        return result

    @classmethod
    def prepare(cls, config, context):
        # Both independent executions intentionally use the same public suite.
        # This is benchmark optimization, not a held-out generalization claim.
        prepared = super().prepare(dict(config, train=0, val=1), context)
        original = prepared["tasks"][0]
        prepared["tasks"] = []
        for split in ("train", "val"):
            task = copy.deepcopy(original)
            task.update(task_id=f"{original['task_id']}::{split}", split=split)
            prepared["tasks"].append(task)
        prepared["conditions"]["execution"]["adapter"] = "cannbench-source-product-v1"
        prepared["conditions"]["execution"]["fixed_operator"] = config["operators"][0]
        prepared["conditions"]["grading"]["suite_policy"] = "shared-public-suite"
        prepared["conditions"]["grading"]["feedback_policy"] = "cannbench-public-v1"
        prepared["conditions"]["grading"]["profiling"] = config["profiling"]
        # Include suite semantics in the persisted runtime identity.
        import hashlib
        import json

        prepared["conditions"]["runtime_id"] = hashlib.sha256(
            json.dumps(prepared["conditions"], sort_keys=True).encode()
        ).hexdigest()
        return prepared

    @classmethod
    def from_runtime(cls, config, runtime):
        from corsi.adapters.benchmarks.cannbench.benchmark import _grading_identity

        normalized = cls.normalize_config(config, base_dir=None)
        expected = dict(
            _grading_identity(normalized),
            suite_policy="shared-public-suite",
            feedback_policy="cannbench-public-v1",
            profiling=normalized["profiling"],
        )
        if runtime["conditions"].get("grading") != expected:
            raise ValueError("Product grading conditions changed")
        # The parent checks its own grading identity; suite policy is checked above.
        compatible = dict(
            runtime, conditions=dict(runtime["conditions"], grading=_grading_identity(normalized))
        )
        return super().from_runtime(normalized, compatible)

