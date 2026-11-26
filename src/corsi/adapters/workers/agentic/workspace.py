# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Stage a Worker workspace and supervise source delivery."""

import os
import stat
import tempfile
import uuid
import hashlib
from contextlib import contextmanager
from pathlib import Path

from corsi.adapters.workers.agentic import cli as agentic_cli
from corsi.contracts.models import validate_relative_path
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.substrate.telemetry.log_redaction import redact_text, secrets_from


_SHARED = {}


def scan(root, max_bytes, shared=None):
    # Probe services and delivery scan the same supervisor-owned workspace.
    # Only links registered by this process's staging capability are trusted.
    if shared is None:
        shared = _SHARED.get(str(root), {})
    files, total = {}, 0
    for directory, dirs, names in os.walk(root, followlinks=False):
        for name in (*dirs, *names):
            path = Path(directory) / name
            mode = path.lstat().st_mode
            relative = path.relative_to(root).as_posix()
            if shared and relative in shared and stat.S_ISLNK(mode):
                target, data = shared[relative]
                if path.resolve() != target or target.read_bytes() != data:
                    raise InvalidOperatorOutput("Shared readonly resource changed")
                total += len(data)
                if total > max_bytes:
                    raise InvalidOperatorOutput("Agent product exceeds max_product_bytes")
                files[relative] = data
                continue
            if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise InvalidOperatorOutput("Agent delivered a symlink or special file")
            if stat.S_ISREG(mode):
                relative = path.relative_to(root).as_posix()
                validate_relative_path(relative)
                total += path.stat().st_size
                if total > max_bytes:
                    raise InvalidOperatorOutput("Agent product exceeds max_product_bytes")
                files[relative] = path.read_bytes()
    return files


@contextmanager
def staging(before, max_bytes, *, shared_readonly=()):
    if sum(map(len, before.values())) > max_bytes:
        raise InvalidOperatorOutput("Initial visible product exceeds max_product_bytes")
    with tempfile.TemporaryDirectory(prefix="corsi-agentic-") as temporary:
        root = Path(temporary)
        workspace, state = root / "workspace", root / "state"
        workspace.mkdir()
        state.mkdir()
        shared = {}
        for name, data in before.items():
            validate_relative_path(name)
            path = workspace / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name in shared_readonly:
                # Only the root supervisor publishes this cache. The isolated
                # Agent UID cannot mutate files or replace cache entries.
                cache = Path(tempfile.gettempdir()) / "corsi-root-readonly-v1"
                cache.mkdir(mode=0o755, exist_ok=True)
                info = cache.lstat()
                if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                    raise InvalidOperatorOutput("Unsafe shared readonly cache")
                # mkdir's mode is filtered by the production umask (077).
                # Publish traverse/read permission explicitly after ownership checks.
                cache.chmod(0o755)
                target = cache / hashlib.sha256(data).hexdigest()
                if not target.exists() and not target.is_symlink():
                    temporary = None
                    try:
                        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as stream:
                            temporary = Path(stream.name)
                            stream.write(data)
                        temporary.chmod(0o444)
                        try:
                            os.link(temporary, target)
                        except FileExistsError:
                            pass
                    finally:
                        if temporary is not None:
                            temporary.unlink(missing_ok=True)
                info = target.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o222 or target.read_bytes() != data:
                    raise InvalidOperatorOutput("Invalid shared readonly resource")
                path.symlink_to(target)
                shared[name] = (target, data)
            else:
                path.write_bytes(data)
        _SHARED[str(workspace)] = shared
        try:
            yield root, workspace, state
        finally:
            _SHARED.pop(str(workspace), None)


def execute(
    config,
    root,
    workspace,
    state,
    prompt_file,
    ctx,
    service,
    parent_snapshot_id,
    prepare_session,
    prompt,
    execute_container,
):
    from corsi.kernel.execution.supervisor import ProcessExecutor

    session_id = str(uuid.uuid4())
    trusted = service.trusted_directories() if service is not None and hasattr(service, "trusted_directories") else ()
    command = agentic_cli.launch(config["agent"], workspace, state, prompt_file, session_id,
                               trusted_dirs=trusted)
    # Backends may create runtime directories; transfer ownership only
    # after all of them exist, before launching the isolated UID.
    prepare_session(workspace, state, prompt_file, ctx)
    ctx.record("agentic-input", dict(prompt=prompt, backend=config["agent"]["backend"],
        objective=config["objective"], argv=command["argv"], session_id=session_id))
    # A receipt precedes dispatch so interrupted external usage is not called zero.
    ctx.record("agentic-usage", dict(backend=config["agent"]["backend"],
        model=config["agent"]["model"] or "agent-default", attempt_id=ctx.call_id,
        parent_snapshot=parent_snapshot_id, complete=False))
    log = state / "agent.log"
    request = dict(command, workspace=command["cwd"], log=str(log), env=config["agent"]["env"],
                   outer_scopes=os.environ.get("CORSI_EXECUTION_SCOPES"))
    if config["sandbox"]["profile"] == "container":
        if service is not None:
            raise InvalidOperatorOutput(
                "Host session services are not available inside a container"
            )
        result = execute_container(request, root, ctx)
    else:
        result = ProcessExecutor(root / "execution").execute("agent", dict(
            module="corsi.adapters.workers.agentic.cli", name="AgentCommand", config={}),
            "run", [request], timeout=config["timeout"], session_service=service)
    if config["agent"]["backend"] == "workswarm":
        from corsi.adapters.workers.agentic.native_usage import session_usage
        home = Path.home()
        if os.name == "posix":
            import pwd
            home = pwd.getpwuid(state.stat().st_uid).pw_dir
        ctx.record("native-usage", session_usage(session_id, home, ctx.call_id))
    secret_values = secrets_from()
    records = []
    locations = [(state, "state/")]
    if config["agent"]["backend"] == "workswarm":
        locations.append((Path.home()/".jiuwenswarm/agent/sessions"/session_id, "workswarm-session/"))
    for location, prefix in locations:
        for path in sorted(location.rglob("*")):
            if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != location.parent):
                continue
            if path.is_file():
                with path.open("rb") as stream:
                    data = stream.read(config["max_log_bytes"])
                records.append(dict(path=prefix + path.relative_to(location).as_posix(),
                    text=redact_text(data.decode("utf-8", "replace"), secret_values),
                    truncated=path.stat().st_size > len(data)))
                if len(records) == 64:
                    break
        if len(records) == 64:
            break
    ctx.record("agentic-session", dict(result=result, files=records, max_files=64))
    return result, log


def delivery(config, workspace, log, result):
    from corsi.kernel.execution.supervisor import decode

    if result["status"] != "completed":
        raise InvalidOperatorOutput("Agent delivery did not finish successfully")
    code = decode(result["value"])["code"]
    with log.open(encoding="utf-8", errors="replace") as stream:
        delivered = agentic_cli.completion(config["agent"]["backend"], code, stream)
    if not delivered:
        raise InvalidOperatorOutput("Agent reported failed delivery")
    return scan(workspace, config["max_product_bytes"], _SHARED.get(str(workspace)))

