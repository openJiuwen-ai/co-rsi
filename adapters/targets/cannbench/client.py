# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Stage an operator project and collect the official verifier execution."""

import io
import json
import os
import shlex
import time
import uuid

from corsi.adapters.shared.project_bundle import unpack
from corsi.contracts.benchmark import AdapterError
from corsi.substrate.process.command import bash_command, run


def measure(benchmark, task, data, *, timeout, correctness_only, read_report, failure_facts):
    workspace = benchmark.directory / "grading-workspaces" / uuid.uuid4().hex
    try:
        unpack(data, workspace / "project")
    except ValueError as exc:
        raise AdapterError(f"Candidate project bundle is invalid: {exc}", fatal=True) from exc
    reports = workspace / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    from adapters.benchmarks.cannbench.device_selection import isolated_command, selected_config

    started = time.monotonic()
    config, assignment = selected_config(benchmark, timeout=timeout)
    values = dict(
        cann_bench=config["cwd"] or "",
        project=str(workspace / "project"),
        task=task.task_id,
        task_dir=f"tasks/{task.public_input['spec_dir']}",
        operator=task.public_input["official_name"],
        reports=str(reports),
        device=config["device"] or "",
        run_id=benchmark.run_id,
        nonce=uuid.uuid4().hex,
    )
    budget = min(timeout, config["timeout"]) - (time.monotonic() - started)
    if budget <= 0:
        raise AdapterError("NPU selection exhausted the evaluation timeout", retryable=True)
    if config["kind"] == "ssh":
        upload(config, workspace, values, budget)
    command = _format(config["command"], values)
    if config.get("device_selection"):
        command = isolated_command(command, values)
    if correctness_only:
        command += " --no-perf"
    if config["kind"] == "ssh":
        script = f"cd {shlex.quote(config['cwd'])} && {command}" if config["cwd"] else command
        result = dispatch_remote(
            benchmark, workspace, config, values, script, timeout=max(0.01, budget - (time.monotonic() - started))
        )
    else:
        result = run(
            bash_command(command),
            cwd=config["cwd"] or None,
            timeout=budget,
        )
    from adapters.benchmarks.cannbench.feedback import build_status, compile_log_tail

    result["device_assignment"] = assignment

    compilation_failed = build_status(result.get("stdout", "") + "\n" + result.get("stderr", "")) == "failed"
    if compilation_failed:
        result["compile_log"] = compile_log_tail(
            config, values["project"], timeout=budget - (time.monotonic() - started)
        )
    log = json.dumps(result, ensure_ascii=False).encode("utf-8")
    log_ref = benchmark.write_evidence(f"cannbench/{workspace.name}-execution.json", log)
    if compilation_failed:
        # Compilation has no final report to download. Preserve its public
        # diagnostics before the missing-report path can obscure the cause.
        raise AdapterError(
            "Official evaluation compilation failed", retryable=True, facts=failure_facts(None, task, result)
        )
    if result["timed_out"]:
        raise AdapterError("Official evaluation timed out", retryable=True, facts=failure_facts(None, task, result))
    if config["kind"] == "ssh":
        try:
            download(config, reports, values, max(0.01, budget - (time.monotonic() - started)))
        except AdapterError as exc:
            raise AdapterError(
                "Official evaluation report download failed", retryable=True, facts=failure_facts(None, task, result)
            ) from exc
    report, artifact = read_report(reports)
    if report is None:
        raise AdapterError(
            f"Official evaluation produced no report (exit {result['code']})",
            retryable=True,
            facts=failure_facts(None, task, result),
        )
    return report, artifact, log_ref, result, config


def dispatch_remote(benchmark, workspace, config, values, script, *, timeout):
    """Record a verifier dispatch and stop retries when SSH cannot establish termination."""
    dispatch_ref = benchmark.write_evidence(
        f"cannbench/{workspace.name}-remote-dispatch.json",
        json.dumps(dict(attempt_id=values["nonce"], remote_reports=values["remote_reports"])).encode("utf-8"),
    )
    try:
        result = _ssh(config, script, timeout=timeout)
    except AdapterError as exc:
        if exc.fatal:
            raise
        raise _remote_uncertain(benchmark, workspace, dispatch_ref) from exc
    if result["timed_out"] or result["code"] < 0 or result["code"] == 255:
        log_ref = benchmark.write_evidence(
            f"cannbench/{workspace.name}-execution.json",
            json.dumps(result, ensure_ascii=False).encode("utf-8"),
        )
        raise _remote_uncertain(benchmark, workspace, dispatch_ref, log_ref=log_ref)
    return result


def _remote_uncertain(benchmark, workspace, dispatch_ref, *, log_ref=None):
    state = dict(status="uncertain", dispatch=dispatch_ref, execution_log=log_ref)
    ref = benchmark.write_evidence(
        f"cannbench/{workspace.name}-remote-status.json",
        json.dumps(state).encode("utf-8"),
    )
    return AdapterError(
        "Remote evaluation completion is unconfirmed",
        fatal=True,
        facts=dict(remote_execution=dict(status="uncertain", evidence=ref)),
    )


def uncertain_session_evidence(benchmark, remote):
    """Copy temporary verifier identity into its managing stage's private evidence."""
    from corsi.substrate.storage._archive_storage import read_regular

    status = json.loads(read_regular(benchmark.directory, remote["evidence"]["path"]))
    dispatch = json.loads(read_regular(benchmark.directory, status["dispatch"]["path"]))
    log = status.get("execution_log")
    if log is not None:
        execution = json.loads(read_regular(benchmark.directory, log["path"]))
        status["execution_log"] = {key: execution[key] for key in ("code", "timed_out") if key in execution}
    status["dispatch"] = dispatch
    return status


def upload(config, workspace, values, budget):
    """Stage the candidate project and an empty report directory on the host."""
    template = config["remote_workdir"] or "/tmp/corsi-grading/{run_id}/{nonce}"
    remote = _format(template, values)
    values["remote_project"] = f"{remote}/project"
    values["remote_reports"] = f"{remote}/reports"
    values["project"] = values["remote_project"]
    values["reports"] = values["remote_reports"]
    prepare = (
        f"mkdir -p {shlex.quote(values['remote_project'])}"
        f" {shlex.quote(values['remote_reports'])}"
        f" && tar -xzf - -C {shlex.quote(values['remote_project'])}"
    )
    from corsi.adapters.shared.project_bundle import pack

    result = _ssh_binary(config, prepare, timeout=min(budget, 300), data=pack(workspace / "project"))
    if result["timed_out"] or result["code"] != 0:
        raise AdapterError(
            f"Remote project staging failed (exit {result['code']}): {result['stderr'].strip()[:300]}",
            retryable=True,
        )


def download(config, reports, values, budget):
    """Copy the host report directory back so ``_report`` can read it locally."""
    remote = shlex.quote(values["remote_reports"])
    # Raw profiler trees contain host-specific, deeply nested paths that exceed
    # Windows MAX_PATH. Keep them on the verifier; fetch reports and logs only.
    result = _ssh_binary(config, "tar --exclude=prof_data -czf - -C " + remote + " .", timeout=min(budget, 300))
    if result["timed_out"] or result["code"] != 0:
        raise AdapterError(f"Remote report download failed (exit {result['code']})", retryable=True)
    try:
        unpack(result["stdout"], reports)
    except (ValueError, EOFError) as exc:
        raise AdapterError(f"Remote report bundle is invalid: {exc}", retryable=True) from exc


def _format(template, values):
    result = template
    for key, value in values.items():
        result = result.replace("{" + key + "}", value)
    return result


def _ssh_argv(config, script):
    target = f"{config['ssh_user']}@{config['ssh_host']}" if config["ssh_user"] else config["ssh_host"]
    return [
        "ssh",
        "-T",
        "-o",
        "StrictHostKeyChecking=accept-new",
        "-o",
        "ConnectTimeout=20",
        target,
        # ssh joins its arguments into one remote command line, so the remote
        # shell must receive the quoting we build here instead of bare argv.
        "bash -lc " + shlex.quote(script),
    ]


def _ssh_text(config, script):
    """Flatten a remote command so it can be piped to or from a local process."""
    return " ".join(shlex.quote(part) for part in _ssh_argv(config, script))


def _ssh(config, script, *, timeout):
    if config.get("password_env"):
        result = _ssh_binary(config, script, timeout=timeout)
        return dict(
            result,
            stdout=result["stdout"].decode("utf-8", "replace"),
            stderr=result["stderr"].decode("utf-8", "replace"),
        )
    return run(_ssh_argv(config, script), timeout=timeout, env=_ssh_env(config))


def _ssh_binary(config, script, *, timeout, data=None):
    """Transport tar bytes without passing them through a text shell pipeline."""
    if not config.get("password_env"):
        from corsi.substrate.process.command import run_binary

        return run_binary(_ssh_argv(config, script), timeout=timeout, env=_ssh_env(config), data=data)
    try:
        import paramiko
    except ImportError as exc:
        raise AdapterError("Password SSH requires the corsi[cannbench] extra", fatal=True) from exc
    password = os.environ.get(config["password_env"])
    if not password:
        raise AdapterError("SSH password environment variable is not set", fatal=True)
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    try:
        client.connect(
            config["ssh_host"],
            username=config["ssh_user"] or None,
            password=password,
            timeout=min(timeout, 20),
            auth_timeout=min(timeout, 20),
            banner_timeout=min(timeout, 20),
            allow_agent=False,
            look_for_keys=False,
        )
        channel = client.get_transport().open_session(timeout=timeout)
        channel.settimeout(timeout)
        channel.exec_command("bash -lc " + shlex.quote(script))
        if data:
            channel.sendall(data)
        channel.shutdown_write()
        out, err = io.BytesIO(), io.BytesIO()
        deadline = time.monotonic() + timeout
        while True:
            while channel.recv_ready():
                out.write(channel.recv(65536))
            while channel.recv_stderr_ready():
                err.write(channel.recv_stderr(65536))
            exited = channel.eof_received and channel.exit_status_ready()
            if exited and not (channel.recv_ready() or channel.recv_stderr_ready()):
                break
            if time.monotonic() >= deadline:
                channel.close()
                return dict(code=-1, stdout=out.getvalue(), stderr=err.getvalue(), timed_out=True)
            time.sleep(0.01)
        return dict(
            code=channel.recv_exit_status(),
            stdout=out.getvalue(),
            stderr=err.getvalue(),
            timed_out=False,
        )
    except (OSError, paramiko.SSHException) as exc:
        raise AdapterError(f"SSH transport failed: {type(exc).__name__}", retryable=True) from exc
    finally:
        client.close()


def _ssh_env(config):
    """Password authentication without sshpass: OpenSSH asks this program."""
    askpass = config["askpass"]
    if not askpass:
        return None
    return dict(
        os.environ,
        SSH_ASKPASS=askpass,
        SSH_ASKPASS_REQUIRE="force",
        DISPLAY=os.environ.get("DISPLAY") or ":0",
    )
