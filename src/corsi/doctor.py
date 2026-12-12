# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared read-only diagnostics and explicitly authorized probes (S_20)."""

import os
import re
import shutil
import sys
from pathlib import Path

from corsi.agents.registry import load_managed_environment
from corsi.substrate.configuration import active_reference


class PreflightError(RuntimeError):
    def __init__(self, checks):
        self.checks = checks
        super().__init__("; ".join(f"{c['id']}: {c['reason']}" for c in checks if c["status"] in ("fail", "blocked")))


def check(
    identifier,
    status,
    reason,
    *,
    required=True,
    remediation="",
    blocked_by=(),
    evidence=None,
    kind="environment",
    mode="static",
):
    return dict(
        id=identifier,
        status=status,
        required=required,
        reason=reason,
        remediation=remediation,
        blocked_by=list(blocked_by),
        evidence=evidence or {},
        kind=kind,
        mode=mode,
    )


def failed(checks):
    return any(c["status"] == "fail" or (c["required"] and c["status"] == "blocked") for c in checks)


def nodes(value, path=""):
    if isinstance(value, dict):
        yield path, value
        for key, child in value.items():
            yield from nodes(child, f"{path}.{key}".strip("."))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from nodes(child, f"{path}.{index}")


_DRVFS_PATH_RE = re.compile(r"^/mnt/[A-Za-z](?:/|$)")
_EOL_SCAN_DIRS = ("containers", "src", "adapters")
_EOL_SKIP_PARTS = frozenset({".git", "__pycache__", ".venv", "node_modules"})


def is_wsl2(env=None, proc_version_path=Path("/proc/version")):
    """Return True when running inside WSL2 based on env markers or /proc/version."""
    active_env = os.environ if env is None else env
    if active_env.get("WSL_DISTRO_NAME") or active_env.get("WSL_INTEROP"):
        return True
    if proc_version_path is None:
        return False
    try:
        if proc_version_path.is_file():
            return "microsoft" in proc_version_path.read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return False
    return False


def wsl2_filesystem_check(paths=None, *, env=None, proc_version_path=Path("/proc/version")):
    """Verify WSL2 workspaces reside on native Linux filesystem instead of Windows DrvFs (/mnt/<drive>)."""
    if not is_wsl2(env=env, proc_version_path=proc_version_path):
        return check(
            "wsl.filesystem",
            "skip",
            "Not running under WSL2",
            required=False,
        )
    if paths is None:
        targets = [Path.cwd()]
    elif isinstance(paths, (str, Path)):
        targets = [Path(paths)]
    else:
        targets = [Path(p) for p in paths]
    resolved_paths = [str(target.resolve()) for target in targets]
    offending_paths = [resolved for resolved in resolved_paths if _DRVFS_PATH_RE.match(resolved)]
    if offending_paths:
        return check(
            "wsl.filesystem",
            "fail",
            "Workspace resides on Windows DrvFs (/mnt/<drive>); move into native WSL2 Linux filesystem",
            remediation=(
                "Move repository and run directories under ~/ in the WSL2 ext4 filesystem "
                "for POSIX permissions and IO performance"
            ),
            evidence={"paths": offending_paths},
        )
    return check(
        "wsl.filesystem",
        "pass",
        "Workspace resides on native WSL2 Linux filesystem",
        evidence={"paths": resolved_paths},
    )


def _iter_eol_candidates(root: Path, sample_extensions: tuple[str, ...], max_per_dir: int = 500):
    top_count = 0
    try:
        top_entries = sorted(root.iterdir())
    except OSError:
        top_entries = []
    for entry in top_entries:
        if top_count >= max_per_dir:
            break
        if entry.is_file() and entry.suffix in sample_extensions:
            top_count += 1
            yield entry
    codex_seed = root / "src" / "corsi" / "agents" / "codex" / "seed"
    for subdir in _EOL_SCAN_DIRS:
        base = root / subdir
        if not base.is_dir():
            continue
        dir_count = 0
        for current_root, dirs, files in os.walk(base):
            current_path = Path(current_root)
            dirs[:] = sorted(
                d for d in dirs if d not in _EOL_SKIP_PARTS and (current_path / d) != codex_seed
            )
            for name in sorted(files):
                if dir_count >= max_per_dir:
                    break
                candidate = current_path / name
                if candidate.suffix in sample_extensions:
                    dir_count += 1
                    yield candidate
            if dir_count >= max_per_dir:
                break


def workspace_eol_check(root: Path, *, sample_extensions=(".sh", ".py")) -> dict:
    """Check that root/.gitattributes enforces eol=lf and scanned files use LF line endings."""
    root_path = Path(root)
    gitattributes = root_path / ".gitattributes"
    if not gitattributes.is_file():
        return check(
            "workspace.eol",
            "fail",
            "Missing .gitattributes with eol=lf rules",
            remediation="Add .gitattributes with explicit text eol=lf rules and renormalize checkout",
            evidence={"gitattributes": str(gitattributes)},
        )
    try:
        attrs_text = gitattributes.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return check(
            "workspace.eol",
            "fail",
            f"Unable to read .gitattributes ({type(exc).__name__})",
            remediation="Ensure .gitattributes is readable and specifies text eol=lf",
            evidence={"gitattributes": str(gitattributes)},
        )
    if "eol=lf" not in attrs_text:
        return check(
            "workspace.eol",
            "fail",
            ".gitattributes does not enforce eol=lf",
            remediation="Add explicit text eol=lf rules to .gitattributes and renormalize checkout",
            evidence={"gitattributes": str(gitattributes)},
        )
    crlf_files = []
    checked_count = 0
    for candidate in _iter_eol_candidates(root_path, tuple(sample_extensions)):
        checked_count += 1
        try:
            if b"\r\n" in candidate.read_bytes():
                crlf_files.append(str(candidate.relative_to(root_path)))
                if len(crlf_files) >= 20:
                    break
        except OSError:
            continue
    if crlf_files:
        return check(
            "workspace.eol",
            "fail",
            "CRLF line endings detected in workspace files",
            remediation="Convert CRLF files to LF (e.g. git add --renormalize . or dos2unix)",
            evidence={"crlf_files": crlf_files, "checked_files": checked_count},
        )
    return check(
        "workspace.eol",
        "pass",
        "Workspace .gitattributes enforces eol=lf and scanned files use LF",
        evidence={"checked_files": checked_count},
    )


def host_checks():
    if sys.platform == "win32":
        python_check = check(
            "host.python",
            "fail",
            "Pure native Windows is unsupported; run CO-RSI inside WSL2 + Docker.",
            remediation=(
                "Install WSL2 (Ubuntu) with Docker Desktop WSL2 backend and move your "
                "workspace into the Linux filesystem (~/)"
            ),
        )
    else:
        supported_host = sys.platform in ("linux", "darwin") and (3, 11) <= sys.version_info[:2] < (3, 14)
        python_check = check(
            "host.python",
            "pass" if supported_host else "fail",
            "Requires Linux or macOS and Python >=3.11,<3.14",
            remediation="Use a supported interpreter or Linux container",
        )
    results = [python_check]
    if sys.platform == "win32":
        results.append(
            check(
                "process.scope",
                "fail",
                "Pure native Windows is unsupported; run CO-RSI inside WSL2 + Docker.",
                remediation="Run CO-RSI inside WSL2 + Docker for POSIX process supervision",
            )
        )
    else:
        try:
            from corsi.substrate.process.process_scope import ProcessProbe

            backend = ProcessProbe().backend
            results.append(
                check(
                    "process.scope",
                    "pass",
                    "Observation backend available; active self-check is separate",
                    evidence=dict(backend=backend),
                )
            )
        except Exception as exc:
            results.append(
                check(
                    "process.scope",
                    "fail",
                    f"Observation backend unavailable ({type(exc).__name__})",
                    remediation="Restore process observation permissions",
                )
            )
    results.append(wsl2_filesystem_check())
    return results


def input_resource_checks(config, resources, *, generated=(), resume=False):
    """Inspect only declared inputs; generated paths come from the preparation plan."""
    if resume:
        return [
            check(
                "input.resources",
                "skip",
                "Resume uses frozen prepared resources; original inputs are not rechecked",
                required=False,
            )
        ]
    groups = dict(resources or {})
    source = config.get("target", {}).get("source")
    if source is not None:
        groups["target"] = [dict(field="source", path=source, kind="directory")]
    context = config.get("target", {}).get("context")
    if context is not None:
        groups.setdefault("target", []).append(dict(field="context", path=context, kind="directory"))
    results = []
    if resources is None:
        results.append(
            check(
                "input.resources",
                "skip",
                "Component input resources have not been declared or checked",
                required=False,
                remediation="Use --components to collect supported declarations",
            )
        )
    planned = {(item["field"], str(Path(item["path"]).resolve()), item["kind"]) for item in generated}
    for component, items in groups.items():
        if not active_reference(config, component):
            continue
        if items is None:
            results.append(
                check(
                    "input.resources",
                    "skip",
                    f"{component}: component does not declare input resources",
                    required=False,
                    evidence=dict(component=component),
                    remediation="Implement input_resources(config) for resource preflight",
                )
            )
            continue
        failures, checked, deferred = [], [], []
        for item in items:
            field = component + ("." if component == "target" else ".config.") + item["field"]
            path = Path(item["path"])
            identity = (field, str(path.resolve()), item["kind"])
            if identity in planned:
                deferred.append(field)
                continue
            reason = None
            try:
                if not path.exists():
                    reason = "Required input does not exist"
                elif item["kind"] == "file" and not path.is_file():
                    reason = "Expected a regular file"
                elif item["kind"] == "directory" and not path.is_dir():
                    reason = "Expected a directory"
                elif not os.access(path, os.R_OK | (os.X_OK if item["kind"] == "directory" else 0)):
                    reason = "Required input is not readable or accessible"
            except OSError:
                reason = "Unable to inspect required input"
            if reason:
                failures.append(dict(field=field, kind=item["kind"], reason=reason))
            else:
                checked.append(field)
        status = "fail" if failures else "skip" if deferred and not checked else "pass"
        results.append(
            check(
                "input.resources",
                status,
                "; ".join(f"{item['field']}: {item['reason']}" for item in failures)
                if failures
                else f"{component}: inputs will be checked after preparation"
                if status == "skip"
                else f"{component}: declared existing inputs checked",
                required=bool(failures or checked),
                evidence=dict(component=component, checked=checked, deferred=deferred, failures=failures),
                remediation="Correct the declared input resources" if failures else "",
            )
        )
    return results


def environment_checks(
    config,
    *,
    run_dir=None,
    resume=False,
    planned=False,
    offline=False,
    dataset_cache=None,
    data_plan=None,
    base_dir=None,
    include_host=True,
    input_resources=None,
    generated_resources=(),
):
    results = host_checks() if include_host else []
    variables, backends, images, runtimes = set(), set(), set(), []
    local_images, process_backends = set(), set()
    from corsi.adapters.workers.client import AgentClient
    from corsi.agents.registry import HARNESSES
    from corsi.run.broker_environment import NATIVE_TYPES, WORKER_TYPE, container_sessions

    broker_backends = {name for name, entry in HARNESSES.items() if entry.container_entry}
    # Only these known native adapters define backend/path fields. Arbitrary
    # plugin config dictionaries may use the same names for non-path values.
    native_configs = {}
    for path, item in nodes(config):
        module, name = item.get("module"), item.get("name")
        if not isinstance(module, str) or not isinstance(name, str):
            continue
        if (module, name) in NATIVE_TYPES:
            native_configs[path + ".config"] = (module, name)
    session_drivers = set()
    for role, session_container in container_sessions(config):
        session_drivers.add(f"orchestrator.operators.{role}.config.session.driver")
        session_image = session_container["sandbox"].get("image")
        if isinstance(session_image, str):
            images.add(session_image)
    for path, item in nodes(config):
        if not active_reference(config, path):
            continue
        if path in session_drivers:
            continue  # Provider credentials belong to the Broker gateway.
        if native_configs.get(path) == WORKER_TYPE:
            try:
                item = AgentClient.normalize_config(item, base_dir=base_dir or Path.cwd())
            except (TypeError, ValueError):
                continue  # Component checks and Broker readiness report invalid options.
        for key, value in item.items():
            if key in ("api_key_env", "base_url_env", "model_env") and isinstance(value, str):
                if path in native_configs and item.get("backend") in broker_backends:
                    if item.get("container_image") and key != "model_env":
                        continue  # Provider credentials belong to the Broker gateway.
                variables.add(value)
        if path not in native_configs:
            continue
        backend = item.get("backend")
        if isinstance(backend, str):
            backends.add(backend)
        broker_task = backend in broker_backends and bool(item.get("container_image"))
        if isinstance(item.get("container_image"), str):
            images.add(item["container_image"])
            if item.get("backend") not in broker_backends:
                local_images.add(item["container_image"])
        if not broker_task:
            process_backends.add(backend)
            for key in ("python_executable", "source_dir", "environment"):
                if isinstance(item.get(key), str) and item[key]:
                    runtimes.append((backend, key, Path(item[key])))
    missing = sorted(v for v in variables if not os.environ.get(v))
    results.append(
        check(
            "model.credentials",
            "fail" if missing else "pass" if variables else "skip",
            "Required environment variables are missing"
            if missing
            else "Credential references checked; no model request",
            required=bool(variables),
            remediation="Set the listed environment variables",
            evidence={v: bool(os.environ.get(v)) for v in sorted(variables)},
        )
    )
    bad_runtime = [
        key
        for _, key, path in runtimes
        if not path.exists() or (key == "python_executable" and not os.access(path, os.X_OK))
    ]
    if "liteagent" in backends:
        resources = Path(__file__).parent / "agents/liteagent"
        for name in ("resources/runtime/agent.py", "resources/agent.yaml", "resources.yaml"):
            if not (resources / name).is_file():
                bad_runtime.append("liteagent/" + name)
    if "jiuwenswarm" in process_backends:
        import platform

        if sys.platform != "linux" or platform.machine() != "x86_64":
            bad_runtime.append("jiuwenswarm requires Linux x86_64")
    for backend, kind, directory in runtimes:
        if kind == "environment":
            try:
                load_managed_environment(backend, directory)
            except (OSError, ValueError):
                bad_runtime.append("managed backend metadata")
    results.append(
        check(
            "agent.backend",
            "fail" if bad_runtime else "pass" if backends else "skip",
            "Required backend paths are missing"
            if bad_runtime
            else "Selected backend paths checked without executing programs",
            required=bool(backends),
            evidence=dict(backends=sorted(backends), missing=bad_runtime),
            remediation="Prepare the selected backend environment",
        )
    )
    results.append(
        check(
            "container.runtime",
            "fail" if local_images and not shutil.which("docker") else "warn" if images else "skip",
            (
                "Local container availability requires explicit --deep"
                if local_images
                else "Broker connection and image availability are not verified"
            )
            if images
            else "No container selected",
            required=bool(images),
            evidence=dict(images=sorted(images)),
            remediation="Prepare the local Docker image; use --deep explicitly"
            if local_images
            else "Verify the configured Broker and its gateway/image allowlists",
        )
    )
    missing_inputs = []
    results.extend(input_resource_checks(config, input_resources, generated=generated_resources, resume=resume))
    if planned and (data_plan or {}).get("kind") in ("qa_splits", "local_manifest"):
        status, reason = "pass", "Local dataset inputs verified during planning"
    elif planned:
        import hashlib

        cache = (
            Path(dataset_cache)
            if dataset_cache
            else Path.home() / ".cache/corsi" / (data_plan or {}).get("benchmark", "unknown")
        )
        source = data_plan or {}
        raw = cache / source.get("cache_key", "")
        missing, invalid = [], []
        for name, entry in source.get("files", {}).items():
            path = raw / name
            if Path(name).name != name or path.is_symlink() or raw.is_symlink():
                invalid.append(name)
            elif not path.is_file():
                missing.append(name)
            else:
                try:
                    if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
                        invalid.append(name)
                except OSError:
                    invalid.append(name)
        status = (
            "fail" if invalid or (offline and (missing or not source)) else "warn" if missing or not source else "pass"
        )
        reason = "Planned dataset cache checked against source manifest"
        missing_inputs = missing + invalid
    else:
        status, reason = (
            "skip",
            "No Experiment source-cache plan; declared inputs are checked separately",
        )
    results.append(
        check(
            "data.cache",
            status,
            reason,
            required=planned,
            evidence=dict(missing=missing_inputs),
            remediation="Prepare the selected dataset cache or correct input paths",
        )
    )
    budget = config.get("loop", {}).get("budget", {})
    try:
        from corsi.substrate.metering.pricing import PriceCatalog

        catalog = PriceCatalog(budget.get("price_file"))
        catalog.get(("", ""))
        price_missing = []
        identities = set()
        for path, item in nodes(config):
            if not active_reference(config, path):
                continue
            if item.get("provider") and item.get("model_name"):
                client = item.get("client", {}).get("config", {})
                model = os.environ.get(client["model_env"]) if client.get("model_env") else item["model_name"]
                if model:
                    identities.add((item["provider"], model))
            elif item.get("provider") and item.get("model_env") and os.environ.get(item["model_env"]):
                identities.add((item["provider"], os.environ[item["model_env"]]))
        for provider, model in sorted(identities):
            if catalog.get((provider, model)) is None:
                price_missing.append(model)
        status = "warn" if price_missing else "pass"
        results.append(
            check(
                "model.prices",
                status,
                "Price data checked",
                evidence=dict(missing_models=price_missing),
                remediation="Supply pricing for models used by a cost budget",
            )
        )
    except Exception as exc:
        results.append(
            check(
                "model.prices",
                "fail",
                f"Price data unavailable at {catalog.path} ({type(exc).__name__})",
                remediation="Correct the configured price file",
            )
        )
    path = Path(run_dir).absolute() if run_dir is not None else None
    if path is None:
        results.append(check("run.directory", "skip", "No destination supplied", required=False))
    else:
        parent = path
        while not parent.exists() and parent != parent.parent:
            parent = parent.parent
        try:
            conflict = path.exists() and (not path.is_dir() or (not resume and any(path.iterdir())))
        except OSError:
            conflict = True
        invalid = conflict or not os.access(parent, os.W_OK | os.X_OK) or (resume and not path.is_dir())
        results.append(
            check(
                "run.directory",
                "fail" if invalid else "pass",
                "Directory conflicts or is unavailable"
                if invalid
                else "Directory preconditions checked without writing",
                remediation="Choose an empty writable destination or the original managed run",
            )
        )
    if not planned and not resume:
        source = config.get("target", {}).get("source")
        if source and not Path(source).is_dir():
            results.append(
                check(
                    "config.data",
                    "fail",
                    "Target source directory does not exist",
                    kind="configuration",
                    remediation="Provide the existing source directory",
                )
            )
    return results


def diagnose(
    *,
    recipe=None,
    experiment=None,
    active=False,
    components=False,
    deep=False,
    probe_model=False,
    image=None,
    model_ref=None,
    run_dir=None,
    offline=False,
    dataset_cache=None,
    cancelled=lambda: False,
):
    checks = host_checks()
    if (Path.cwd() / ".gitattributes").is_file():
        checks.append(workspace_eol_check(Path.cwd()))
    config = resolved = None
    plan = None
    base_dir = Path(recipe).resolve().parent if recipe else Path.cwd()
    try:
        if recipe:
            from corsi.kernel.recipe import load_recipe

            resolved = load_recipe(recipe, components=False)
        elif experiment:
            from corsi.run.experiment import plan_experiment

            plan = plan_experiment(experiment, Path(run_dir or Path.cwd() / "doctor-plan") / "input")
            base_dir = Path(plan["base_dir"])
            from corsi.kernel.recipe import normalize_recipe

            resolved = normalize_recipe(plan["recipe"], base_dir=plan["base_dir"], components=False)
        if resolved is not None:
            config = resolved.config
            checks.append(
                check(
                    "config.data",
                    "pass",
                    "Input structure and resource plan are valid",
                    kind="configuration",
                )
            )
        else:
            checks.append(
                check(
                    "config.data",
                    "skip",
                    "Supply --recipe or --experiment for configuration checks",
                    required=False,
                )
            )
    except Exception as exc:
        from corsi.kernel.recipe import RecipeError
        from corsi.run.experiment import MissingManagedEnvironment

        reason = (
            str(exc)
            if isinstance(exc, (RecipeError, MissingManagedEnvironment))
            else f"Invalid input ({type(exc).__name__})"
        )
        checks.append(
            check(
                "config.data",
                "fail",
                reason,
                kind="configuration",
                remediation="Correct the input fields",
            )
        )
    scope_ok = not failed(checks[:2])
    if active or components:
        missing_config = (recipe or experiment) and config is None
        if not scope_ok or missing_config:
            checks.append(
                check(
                    "process.scope",
                    "blocked",
                    "Self-check prerequisites failed",
                    blocked_by=["config.data" if config is None and (recipe or experiment) else "host.python"],
                    mode="active",
                )
            )
            scope_ok = False
        elif components and config is not None:
            # normalize_recipe performs the self-check directly before imports.
            try:
                from corsi.kernel.recipe import normalize_recipe

                # The static pass already resolved method-owned bindings. Recheck
                # that frozen configuration rather than treating its fixed Gate
                # as a user override on this second normalization pass.
                resolved = normalize_recipe(config, base_dir=base_dir, cancelled=cancelled, frozen=True)
                config = resolved.config
                checks.append(check("process.scope", "pass", "Active scope self-check completed", mode="active"))
                checks.append(
                    check(
                        "config.components",
                        "pass",
                        "Selected component contracts checked",
                        kind="configuration",
                    )
                )
            except Exception as exc:
                from corsi.kernel.recipe import RecipeError

                is_config = isinstance(exc, RecipeError)
                checks.append(
                    check(
                        "process.scope",
                        "pass" if is_config else "skip" if isinstance(exc, InterruptedError) else "fail",
                        "Self-check completed" if is_config else f"Scope check failed ({type(exc).__name__})",
                        mode="active",
                    )
                )
                checks.append(
                    check(
                        "config.components",
                        "fail" if is_config else "skip" if isinstance(exc, InterruptedError) else "blocked",
                        str(exc),
                        kind="configuration" if is_config else "environment",
                        blocked_by=[] if is_config or isinstance(exc, InterruptedError) else ["process.scope"],
                    )
                )
                scope_ok = False
        else:
            try:
                from corsi.kernel.execution.preflight import scope_self_check

                evidence = scope_self_check(cancelled=cancelled)
                checks.append(
                    check(
                        "process.scope",
                        "pass",
                        "Active scope self-check completed",
                        mode="active",
                        evidence=evidence,
                    )
                )
            except Exception as exc:
                checks.append(
                    check(
                        "process.scope",
                        "skip" if isinstance(exc, InterruptedError) else "fail",
                        str(exc),
                        mode="active",
                        remediation="Inspect retained scope evidence before retrying",
                    )
                )
                scope_ok = False
    else:
        checks.append(
            check(
                "process.scope",
                "skip",
                "Active self-check not requested",
                required=False,
                mode="active",
            )
        )
    if not any(c["id"] == "config.components" for c in checks):
        checks.append(
            check(
                "config.components",
                "blocked" if components and config is not None and not scope_ok else "skip",
                "Component checks not performed",
                required=components and config is not None,
                blocked_by=["process.scope"] if components and not scope_ok else [],
            )
        )
    if config is not None:
        checks.extend(
            environment_checks(
                config,
                run_dir=run_dir,
                planned=bool(experiment),
                offline=offline,
                dataset_cache=dataset_cache,
                data_plan=plan["data_plan"] if plan else None,
                base_dir=base_dir,
                include_host=False,
                input_resources=resolved.input_resources,
                generated_resources=plan.get("generated_resources", ()) if plan else (),
            )
        )
        from corsi.run.broker_environment import model_call_cap, readiness

        experiment_config = plan["resolved"]["config"] if plan else {}
        broker_config = experiment_config.get("broker", {})
        with model_call_cap(broker_config.get("max_calls")):
            broker = (
                readiness(
                    resolved.execution_config,
                    offline=offline,
                    cancelled=cancelled,
                    experiment=experiment_config,
                    dataset_cache=dataset_cache,
                )
                if scope_ok
                else []
            )
        if broker:
            for item in checks:
                if item["id"] == "container.runtime" and item["reason"] == (
                    "Broker connection and image availability are not verified"
                ):
                    item.update(status="skip", required=False, reason="See broker.readiness", remediation="")
            checks.extend(broker)
        if plan is not None and scope_ok:
            from corsi.run.swebench_reference import broker_readiness

            checks.extend(broker_readiness(plan["resolved"]["config"]))
    else:
        for name in (
            "container.runtime",
            "data.cache",
            "input.resources",
            "model.credentials",
            "model.prices",
            "run.directory",
            "agent.backend",
        ):
            checks.append(
                check(
                    name,
                    "blocked" if recipe or experiment else "skip",
                    "Configuration unavailable",
                    required=bool(recipe or experiment),
                    blocked_by=["config.data"] if recipe or experiment else [],
                )
            )
    from corsi.doctor_probes import active_probes

    checks.extend(
        active_probes(
            config,
            deep=deep,
            probe_model=probe_model,
            image=image,
            model_ref=model_ref,
            cancelled=cancelled,
        )
    )
    return dict(schema_version=1, operation="doctor", checks=checks, cancelled=cancelled())
