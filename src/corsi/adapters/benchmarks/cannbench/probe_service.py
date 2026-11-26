# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Restricted CLI mailbox, serviced by the Agent's platform supervisor."""

import hashlib
import json
import os
import time
from pathlib import Path

from corsi.adapters.benchmarks.cannbench.profile_summary import GROUPS
from corsi.adapters.benchmarks.cannbench.profiling import public_case_ids, validate_request
from corsi.adapters.shared.project_bundle import pack
from corsi.adapters.workers.agentic.workspace import scan
from corsi.contracts.models import validate_relative_path
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.substrate.evaluation.evaluator import AdapterError


class ProfileService:
    def __init__(self, workspace, state, candidate, ctx, config, *, timeout, uid, max_bytes):
        from corsi.adapters.benchmarks.cannbench.product import CannBenchProductBenchmark

        self.workspace, self.ctx, self.candidate = workspace, ctx, candidate
        self.original = {p: candidate.read_bytes(p) for p in candidate.list_paths()}
        self.limits = config["profiling"]
        self.max_bytes = max_bytes
        self.uid = uid
        self.deadline = time.time() + timeout
        self.calls, self.spent = 0, 0.0
        self.cache = {}
        self.experiments = state.parent / "probe-experiments"
        self.experiments.mkdir(mode=0o700)
        if uid is not None:
            os.chown(self.experiments, uid, uid)
        private = state.parent / "private-profiling"
        private.mkdir(mode=0o700)
        self.benchmark = CannBenchProductBenchmark(
            private, ctx.call_id, config, "probe", "probe", "probe"
        )
        self.cases = public_case_ids(config)

    def instructions(self, invocation, experiment_invocation, *, file_submission=False):
        return (
            "\nPLATFORM PROFILING API:\n"
            f"{invocation}\n"
            f"Public case IDs: {json.dumps(sorted(self.cases))}\n"
            f"Groups: {', '.join(GROUPS)}. Default timing; one group and one case per call. "
            f"At most {self.limits['max_calls']} calls, {self.limits['timeout']}s per call, "
            f"{self.limits['total_timeout']}s total; build/setup are included. warmup=1, repeat=3.\n"
            "The script blocks and prints a JSON result: available/reason, case_id, kernels[].name/median_us, "
            "steps[].summed_kernel_us, counters[].kernel/metric/median, pipeline_times[].busy_time_us "
            "when exported, source digest and measurement cost. "
            "Exact names for --steps come from the timing response. Steps are sums of per-kernel medians, "
            "not non-overlapping wall time. Same-name repeated launches are aggregated per iteration. "
            "For internal phases or ablations, use the independent experiment entry below. "
            "Counters use their exported column units; busy ratios overlap and are not stage time. Unsupported "
            "SDK/device metrics or timeout return unavailable, never an estimated zero.\n"
            "Results are diagnostic evidence, not full correctness or formal scores. "
            "No shell command, remote path, task override, server credential or SSH is accepted. "
            "Use this API only; all other direct profiling/build/test/server access remains prohibited.\n"
            + (
                "Submit an independent minimal Ascend C project as relative text files. "
                if file_submission
                else f"PROBE EXPERIMENTS: {self.experiments}\n"
                "Write an independent minimal Ascend C project under PROBE EXPERIMENTS/<id>/. "
            )
            + "Required: build.sh, run.py, experiment.json. "
            "No binary artifacts or symlinks. Copy only the source needed for one hypothesis. "
            'experiment.json example: {"schema_version":1,"hypothesis":"Does buffering overlap copy and compute?",'
            '"metrics":{"baseline.total":"cycles","candidate.total":"cycles","copy_in":"cycles"}}. '
            "Allowed units: us, ns, cycles, bytes, fraction, count; at most 16 metrics. "
            "build.sh builds the minimal NPU extension. run.py defines run(device:int), returning exactly "
            '{"passed":true,"metrics":{"baseline.total":100,"candidate.total":80,"copy_in":30}}. '
            "Use the supplied device (logical 0 in the sandbox), tiny self-generated inputs, and synchronize device "
            "work before returning. run(device) is invoked once for warmup, then three times; report actual "
            "synchronized durations/cycles, not host enqueue latency. For paired ablations run both variants "
            "within each run() and preserve inputs/work conditions. Internal timestamps require target-SDK-supported "
            "timing APIs and explicit completion boundaries; synchronization/instrumentation may change overlap, "
            "so describe that effect in the hypothesis. Never interpret probe timing as uninstrumented critical-path time. "
            f"Submit: {experiment_invocation} (ID only, no path). "
            "The platform freezes and archives the probe source, builds/runs it in an isolated NPU container "
            "with no network or server data/credential mounts (only its own files and read-only NPU driver), "
            "and returns declared numeric medians/ranges plus PASS/FAIL/NO_VERDICT "
            "and source_sha256. Assertions/timings are Agent-authored evidence, not official correctness or scores. "
            "These calls share the same call/time budget. Missing sandbox image/device/toolchain returns unavailable. "
            "Probe projects are not imported into candidate source.\n"
        )

    def query(self, request, *, experiment_files=None):
        self.calls += 1
        started = time.monotonic()
        try:
            if self.calls > self.limits["max_calls"]:
                raise _ProbeBudgetError("probe_call_budget_exhausted")
            request = validate_request(request, self.cases)
            remaining = min(
                self.limits["timeout"],
                self.limits["total_timeout"] - self.spent,
                self.deadline - time.time(),
            )
            if remaining <= 0:
                raise _ProbeBudgetError("probe_time_budget_exhausted")
            files = scan(self.workspace, self.max_bytes)
            for path in self.original.keys() | files.keys():
                if self.candidate.access(path) != "editable" and self.original.get(
                    path
                ) != files.get(path):
                    raise ValueError("Non-editable source changed")
                if (
                    path != "delivery.json"
                    and not path.startswith("project/")
                    and self.original.get(path) != files.get(path)
                ):
                    raise ValueError("Non-project source changed")
            if request.get("kind") == "experiment":
                value = self._experiment(request, remaining, experiment_files)
                return value
            if experiment_files is not None:
                raise ValueError("Source files are only allowed for an experiment")
            if "project/sitecustomize.py" in files:
                raise ValueError("Project conflicts with trusted profiler bootstrap")
            # Snapshot exactly what is measured, outside the Agent-writable tree.
            import tempfile

            with tempfile.TemporaryDirectory(dir=self.benchmark.directory) as temporary:
                project = Path(temporary)
                for path, data in files.items():
                    if path.startswith("project/"):
                        target = project / path[len("project/") :]
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(data)
                bundle = pack(project)
                from corsi.adapters.shared.project_bundle import tree_digest

                source_id = tree_digest(project)
            key = hashlib.sha256(
                (source_id + json.dumps(request, sort_keys=True)).encode()
            ).hexdigest()
            if key not in self.cache:
                self.cache[key] = self.benchmark.measure_probe(bundle, request, timeout=remaining)
            value = self.cache[key]
        except _ProbeBudgetError as exc:
            value = dict(available=False, reason=str(exc))
        except (
            ValueError,
            OSError,
            RuntimeError,
            TimeoutError,
            KeyError,
            TypeError,
            AdapterError,
            InvalidOperatorOutput,
        ):
            # No exception text: it can contain server paths, credentials or raw logs.
            value = dict(available=False, reason="invalid_request_or_measurement_unavailable")
        finally:
            self.spent += time.monotonic() - started
            if "value" in locals():
                self.ctx.record(
                    f"profiling-probe-{self.calls}",
                    dict(
                        request=request,
                        result=value,
                        call=self.calls,
                        spent_seconds=round(self.spent, 3),
                    ),
                )
        return value

    def _experiment(self, request, remaining, supplied_files):
        import tempfile

        from corsi.adapters.benchmarks.cannbench.experiment_runner import validate_manifest

        limit = min(self.max_bytes, 4 * 1024 * 1024)
        if supplied_files is None:
            root = self.experiments / request["experiment"]
            if root.is_symlink() or not root.is_dir():
                raise ValueError("Unknown probe project")
            files = scan(root, limit)
        else:
            if not isinstance(supplied_files, dict):
                raise ValueError("Experiment source files must be an object")
            files = {}
            for name, content in supplied_files.items():
                validate_relative_path(name)
                if not isinstance(content, str):
                    raise ValueError("Experiment files must contain text")
                files[name] = content.encode("utf-8")
            if sum(map(len, files.values())) > limit:
                raise ValueError("Experiment source exceeds size limit")
        if any(
            Path(p).suffix.lower() in {".so", ".o", ".a", ".whl", ".run", ".pyc", ".bin"}
            for p in files
        ):
            raise ValueError("Source-only probe projects required")
        if any(not files.get(p) for p in ("build.sh", "run.py", "experiment.json")):
            raise ValueError("Incomplete probe project")
        manifest = validate_manifest(json.loads(files["experiment.json"]))
        with tempfile.TemporaryDirectory(dir=self.benchmark.directory) as temporary:
            frozen = Path(temporary)
            for name, data in files.items():
                target = frozen / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            bundle = pack(frozen)
            from corsi.adapters.shared.project_bundle import tree_digest

            source_id = tree_digest(frozen)
        key = "experiment:" + source_id
        if key not in self.cache:
            # Source is retained as a private artifact for reproducibility, not injected into history.
            self.ctx.record(
                f"profiling-experiment-source-{self.calls}",
                dict(
                    experiment=request["experiment"],
                    source_sha256=source_id,
                    files={p: b.decode("utf-8") for p, b in files.items()},
                ),
            )
            self.cache[key] = self.benchmark.measure_experiment(bundle, manifest, timeout=remaining)
        return self.cache[key]


class _ProbeBudgetError(Exception):
    pass


def measurement_sources():
    """Files that define the case protocol, measurement, projection and source identity."""
    from corsi.adapters.shared import project_bundle

    names = ("benchmark", "product", "device_selection", "feedback", "profiling", "profile_summary",
             "probe_sitecustomize", "probe_service", "experiment", "experiment_runner")
    return (*[Path(__file__).with_name(name + ".py") for name in names], Path(project_bundle.__file__))


def probe_config(ctx):
    """Use the run's normalized Benchmark configuration for both phase entry points."""
    encoded = ctx.config.get("benchmark")
    if encoded is None:
        return None
    benchmark = json.loads(encoded)
    if (benchmark.get("module"), benchmark.get("name")) != (
        "corsi.adapters.benchmarks.cannbench.product",
        "CannBenchProductBenchmark",
    ):
        return None
    config = benchmark["config"]
    return config if config["profiling"]["enabled"] else None

