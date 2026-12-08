# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Load-aware NPU dispatch without reservations or occupancy locks."""

import re
import shlex

from corsi.contracts.benchmark import AdapterError
from corsi.substrate.configuration import ConfigurationError, fields, number


def normalize(value):
    if value is None:
        return None
    value = fields(value, dict(devices="auto", query_timeout=10), ("policy",))
    if value["policy"] != "least_busy":
        raise ConfigurationError("eval.device_selection.policy", "Expected least_busy")
    devices = value["devices"]
    if devices != "auto":
        invalid = "Expected unique nonnegative numeric device IDs"
        if not isinstance(devices, list) or not devices:
            raise ConfigurationError("eval.device_selection.devices", invalid)
        normalized = [str(device) for device in devices]
        if len(set(normalized)) != len(devices):
            raise ConfigurationError("eval.device_selection.devices", invalid)
        for raw, device in zip(devices, normalized, strict=True):
            if type(raw) not in (str, int) or not re.fullmatch(r"[0-9]{1,4}", device):
                raise ConfigurationError("eval.device_selection.devices", invalid)
        value["devices"] = normalized
    number(value["query_timeout"], "eval.device_selection.query_timeout")
    return value


def parse_status(text):
    """Read the two-line NPU/HBM table; ignore the later process table."""
    rows, current = [], None
    memory_row = (
        r"([0-9]+(?:\.[0-9]+)?)\s+([0-9]+)\s*/\s*([0-9]+)"
        r"\s+([0-9]+)\s*/\s*([0-9]+)"
    )
    for line in text.splitlines():
        columns = [s.strip() for s in line.split("|")[1:-1]]
        if len(columns) != 4:
            continue
        if columns[0].isdigit() and columns[1] and columns[2]:
            current = columns[0] if columns[2] == "OK" else None
            continue
        if current is None or not columns[2]:
            continue
        if columns[0] or columns[1]:
            continue
        values = re.fullmatch(memory_row, columns[3])
        if values:
            utilization, _, _, used, total = map(float, values.groups())
            if 0 <= utilization <= 100 and 0 <= used <= total and total > 0:
                rows.append(dict(device=current, utilization=utilization, free_memory_mb=total - used))
        current = None
    if not rows:
        raise AdapterError("NPU status has no usable utilization/HBM rows", fatal=True)
    return rows


def query_status(config, *, timeout):
    from adapters.benchmarks.cannbench.client import _ssh
    from corsi.substrate.process.command import bash_command, run

    command = "npu-smi info"
    if config["kind"] == "ssh":
        result = _ssh(config, command, timeout=timeout)
    else:
        result = run(bash_command(command), timeout=timeout)
    if result.get("timed_out") or result.get("code") != 0:
        raise AdapterError("NPU load query failed or timed out", retryable=True)
    return parse_status(result.get("stdout", ""))


def dispatch_plan(config, requests, *, timeout):
    policy = config["device_selection"]
    observed = query_status(config, timeout=min(timeout, policy["query_timeout"]))
    available = sorted(
        (r for r in observed if policy["devices"] == "auto" or r["device"] in policy["devices"]),
        key=lambda r: (r["utilization"], -r["free_memory_mb"], int(r["device"])),
    )
    if not available:
        raise AdapterError("No healthy allowed NPU has usable load data", fatal=True)
    groups, occurrence, result = {}, {}, []
    for row in requests:
        group = row.get("dispatch_group") or row["evaluation_id"]
        slot = groups.setdefault(group, len(groups))
        phase = occurrence.get(group, 0)
        occurrence[group] = phase + 1
        device = available[slot % len(available)]
        result.append(
            dict(
                device=device["device"],
                wave=slot // len(available),
                phase=phase,
                policy="least_busy",
                observed_load=device,
                group=group,
            )
        )
    return result


def selected_config(benchmark, *, timeout):
    config = benchmark.config["eval"]
    policy = config.get("device_selection")
    hint = getattr(benchmark, "evaluation_dispatch", None)
    if not policy:
        return config, dict(device=config["device"], policy="fixed")
    if hint is None:
        hint = dispatch_plan(config, [dict(evaluation_id="independent-call")], timeout=timeout)[0]
    device = hint.get("device")
    invalid = "Assigned NPU is outside the allowed pool"
    if not isinstance(device, str) or not re.fullmatch(r"[0-9]{1,4}", device):
        raise AdapterError(invalid, fatal=True)
    if policy["devices"] != "auto" and device not in policy["devices"]:
        raise AdapterError(invalid, fatal=True)
    return dict(config, device=device), dict(hint)


def isolated_command(command, values):
    """Keep the official entry; isolate candidate installations per workspace."""
    entry = "bash scripts/run_evaluation.sh"
    if entry not in command:
        raise ValueError("Dynamic CANN grading requires bash scripts/run_evaluation.sh")
    # An administrator's global grading lock would serialize all cards. Only
    # remove the known evaluator-lock wrapper; other commands remain intact.
    evaluator_lock = (
        r"""\bflock\s+-w\s+[0-9]+\s+(?:'[^']*evaluation\.lock'|"""
        r""""[^"]*evaluation\.lock"|[^\s;&|]*evaluation\.lock)\s+"""
    )
    command = re.sub(evaluator_lock, "", command)
    project = shlex.quote(values["project"])
    bootstrap = (
        f"python3 -m venv --system-site-packages {project}/.corsi-eval-venv && "
        f"python3 -c {shlex.quote(_VENV_SETUP)} {project}/.corsi-eval-venv && "
        f"source {project}/.corsi-eval-venv/bin/activate && "
        f"python3 -c {shlex.quote(_OPP_SETUP)} {project}/.corsi-opp && "
        f"export ASCEND_OPP_PATH={project}/.corsi-opp && unset ASCEND_CUSTOM_OPP_PATH && "
    )
    return command.replace(entry, bootstrap + entry, 1)


_OPP_SETUP = """import os,sys,pathlib
base=pathlib.Path(os.environ['ASCEND_OPP_PATH']).resolve()
target=pathlib.Path(sys.argv[1]); target.mkdir(exist_ok=True)
for entry in base.iterdir():
    if entry.name != 'vendors':
        dest=target/entry.name
        if not dest.exists(): dest.symlink_to(entry, target_is_directory=entry.is_dir())
(target/'vendors').mkdir(exist_ok=True)
"""


_VENV_SETUP = """import site,sys,pathlib
root=pathlib.Path(sys.argv[1])
dest=root/'lib'/('python%d.%d'%sys.version_info[:2])/'site-packages'/'corsi-base-runtime.pth'
dest.write_text('\\n'.join(site.getsitepackages())+'\\n')
"""
