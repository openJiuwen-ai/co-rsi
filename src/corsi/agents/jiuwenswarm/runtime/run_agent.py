# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Configure upstream logging before its CLI changes cwd to the edit workspace."""

import importlib.util
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path


def verify_origins():
    """Verify loaded execution modules before starting the upstream runtime."""
    roots = {
        "jiuwenswarm": Path(os.environ["CORSI_JIUWEN_SOURCE"]).resolve(),
        "openjiuwen.core": Path(os.environ["CORSI_CORE_SOURCE"]).resolve(),
    }
    if os.environ.get("CORSI_JIUWEN_SOURCE_ARTIFACT"):
        roots["openjiuwen"] = Path(os.environ["CORSI_CORE_SOURCE"]).resolve()
    for name, module in tuple(sys.modules.items()):
        for prefix, root in roots.items():
            if name == prefix or name.startswith(prefix + "."):
                origins = list(getattr(module, "__path__", ()))
                if getattr(module, "__file__", None):
                    origins.append(module.__file__)
                if not origins or any(not Path(origin).resolve().is_relative_to(root) for origin in origins):
                    raise RuntimeError("Unexpected upstream module origin: " + name)


def main():
    # Core imports can emit diagnostics; stdout must remain the native JSONL pipe.
    with redirect_stdout(sys.stderr):
        from openjiuwen.core.common.logging.log_config import configure_log_config

        configure_log_config(
            {
                "backend": "default",
                "level": "WARNING",
                "log_path": os.environ["CORSI_JIUWEN_LOG_DIR"],
                "output": ["console", "file"],
            }
        )
        from jiuwenswarm.channels.process_cli import machine_entry, machine_io
        from jiuwenswarm.channels.process_cli.main import main as upstream_main
        from jiuwenswarm.channels.process_cli.protocol import OneShotEvent
        from jiuwenswarm.channels.process_cli.protocol.contracts import public_event_payload
        from jiuwenswarm.channels.process_cli.protocol.jsonl import encode_jsonl_record
        from jiuwenswarm.runtime.events import RuntimeEvent

        projecting_writer = importlib.import_module(".output", __package__ or "runtime").projecting_writer
    verify_origins()
    manifest = os.environ.get("CORSI_JIUWEN_PROMPT_PROFILE_MANIFEST")
    if manifest:
        # This independent SDK guard is required even if the native optional
        # UserRail loader logs a profile-loading failure and continues.
        install_guard = importlib.import_module(".prompt_guard", __package__ or "runtime").install_guard

        install_guard(manifest, os.environ.get("CORSI_JIUWEN_PROMPT_PROFILE_AUDIT"))
        verify_origins()
    # The locked 241c9a42 Process CLI has no event-filter option. Its writer
    # binding is a deliberately pin-specific C output seam: Runtime.run,
    # summary/limits, signal handling and terminal results remain upstream.
    if machine_entry.OneShotWriter is not machine_io.OneShotWriter:
        raise RuntimeError("Unexpected pinned Process CLI writer binding")

    def measure(writer, event, sequence):
        record = OneShotEvent(
            sequence=sequence,
            request_id=writer.request_id,
            session_id=writer.session_id,
            event_type=event.event_type or "runtime.event",
            payload=public_event_payload(event.event_type or "runtime.event", event.payload),
        )
        return len(encode_jsonl_record(record).encode("utf-8"))

    def observation(writer, payload):
        return RuntimeEvent(
            request_id=writer.request_id,
            channel_id="process_cli",
            session_id=writer.session_id,
            payload=dict(payload, event_type="corsi.output_projection"),
        )

    machine_entry.OneShotWriter = projecting_writer(
        machine_io.OneShotWriter,
        measure_event=measure,
        make_observation=observation,
        compact_swebench=os.environ.get("CORSI_JIUWEN_COMPACT_OBSERVATIONS") == "1",
    )
    try:
        upstream_main()
    finally:
        # Lazy imports must satisfy the same origin constraint as startup imports.
        verify_origins()


if __name__ == "__main__":
    if not __package__:
        # Run with the backend interpreter, which does not need CO-RSI installed.
        directory = Path(__file__).resolve().parent
        if sys.path and Path(sys.path[0]).resolve() == directory:
            sys.path.pop(0)
        spec = importlib.util.spec_from_file_location(
            "runtime", directory / "__init__.py", submodule_search_locations=[str(directory)]
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load JiuwenSwarm runtime from {directory}")
        package = importlib.util.module_from_spec(spec)
        sys.modules["runtime"] = package
        spec.loader.exec_module(package)
    main()
