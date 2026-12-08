# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Select the experiment preparation flow or the direct Recipe flow."""

from corsi.kernel.recipe import RecipeError


class RunInputError(ValueError):
    """The CLI arguments and the requested run layout do not match."""


def execute(args, cancelled):
    directory = args.output
    config = args.config
    managed = (directory / "reports/experiment.json").is_file()
    if args.command == "evaluate" and args.snapshot is not None:
        if managed:
            from corsi.reports.publication import owner

            with owner(directory, ".experiment.lock"):
                return _recipe(args, directory / "run", cancelled, experiment_root=directory)
        return _recipe(args, directory, cancelled)
    if args.resume and managed and getattr(args, "recipe", None) is not None:
        raise RunInputError("Managed experiments resume from their frozen configuration without --recipe")
    if config is not None or (args.resume and managed):
        from corsi.run.experiment_run import execute as experiment

        try:
            return experiment(
                directory,
                config=config,
                resume=args.resume,
                dataset_cache=args.dataset_cache,
                offline=args.offline,
                prepare_only=args.command == "prepare",
                audit_final=getattr(args, "audit_final", False),
                evaluate_only=True if args.command == "evaluate" else None,
                local_broker=True,
                cancelled=cancelled,
            )
        except ValueError as exc:
            raise RunInputError(str(exc)) from exc
    if args.command == "evaluate":
        raise RunInputError("Baseline evaluation requires a managed experiment or --config")
    return _recipe(args, directory, cancelled)


def _recipe(args, directory, cancelled, *, experiment_root=None):
    from functools import partial

    from corsi.kernel.recipe import load_recipe
    from corsi.run.broker_environment import connection
    from corsi.run.run_format import create_run, resume_run

    recipe_path = getattr(args, "recipe", None)
    recipe = None
    if recipe_path is not None:
        try:
            recipe = load_recipe(recipe_path, components=False, cancelled=cancelled)
        except OSError as exc:
            raise RecipeError([dict(path="recipe", reason=str(exc))]) from exc
    environment = (
        None
        if args.command == "prepare"
        else partial(
            connection,
            root=experiment_root or directory.resolve(),
            path="reports/local-broker.json" if experiment_root else "runtime/local-broker.json",
            offline=args.offline,
            cancelled=cancelled,
        )
    )
    context = (
        create_run(recipe, run_dir=directory, cancelled=cancelled, execution_environment=environment)
        if recipe is not None and not args.resume
        else resume_run(directory, recipe=recipe, cancelled=cancelled, execution_environment=environment)
    )
    import sys
    from contextlib import ExitStack

    from corsi.run.command_logging import capture_runtime_output
    from corsi.run.terminal_progress import Progress

    with ExitStack() as stack:
        # Assembly requires a pristine directory. Its own runtime log owns
        # initialization detail after validation creates the directory.
        with Progress(directory, "init", sys.stderr, run_dir=directory):
            run = stack.enter_context(context)
        if args.command == "prepare":
            return dict(
                status="prepared",
                run_id=run.run_id,
                root_id=run.root_id,
                run_dir=str(run.directory),
            ), 0
        stack.enter_context(Progress(directory, "run", sys.stderr, run_dir=directory))
        stack.enter_context(capture_runtime_output())
        if args.command == "evaluate":
            result = run.evaluate(args.snapshot, args.split, evaluation_id=args.evaluation_id)
            return result, 0 if result.get("complete") else 1

        result = run.run()
        from corsi.run.native_methods import completed as evolution_completed

        completed = evolution_completed(result, recipe={"orchestrator": {"use": run.orchestrator_use}})
        from corsi.run.game_finish import selected_game
        from corsi.run.game_finish import showcase as game_showcase

        game_selected = selected_game(directory, result)
        if not args.audit_final and not game_selected:
            return result, 0 if completed else 1
        if not completed or not result.get("selected_version"):
            return dict(result, final_audit=dict(status="not_started", reason="evolution_incomplete")), 1
        audit = run.audit(result["selected_version"])
        showcase = None
        if audit.get("complete"):
            if game_selected:
                showcase = game_showcase(directory, result["selected_version"])
        from corsi.views.reporting import read_report

        # Audit usage is committed separately from the immutable evolution result.
        payload = dict(result, final_audit=audit, usage=read_report(run.directory)["usage"])
        if showcase is not None:
            payload["game_showcase"] = showcase
        return payload, 0 if audit.get("complete") else 1
