"""CANNBench verifier protocols and their packaged execution resources."""

from pathlib import Path


def measurement_sources():
    from corsi.adapters.shared import project_bundle
    from corsi.adapters.workers.agentic import workspace

    measurements = Path(__file__).parent
    root = measurements.parent
    platform = ("benchmark", "client", "device_selection", "feedback", "tools")
    sources = [root / f"{name}.py" for name in platform]
    sources.extend(sorted(measurements.glob("*.py")))
    sources.extend(
        (
            measurements / "scripts" / "run_kernel_experiment.py",
            measurements / "scripts" / "run_profiled_evaluation.py",
        )
    )
    sources.extend((Path(project_bundle.__file__), Path(workspace.__file__)))
    execution = root.parent.parent / "targets" / "cannbench"
    sources.extend(execution / f"{name}.py" for name in ("execution", "client", "product", "cannforge"))
    return tuple(sources)
