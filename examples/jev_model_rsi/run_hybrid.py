"""Run the public joint example on a local Docker Broker with a synthetic model."""

import argparse
import json
import os
import secrets
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import load_recipe
from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
from corsi.substrate.sandbox.service import handler

from .hybrid_support import hybrid_liteagent_llm_server
from .prepare_hybrid import prepare_example


def run(directory, *, task_image, docker_host):
    recipe, answers = prepare_example(directory, container_options=dict(
        container_image=task_image, model_only_network=True, trusted_model_gateway=True,
        reasoning_effort="high", jev_bind_host="0.0.0.0",
    ))
    with ExitStack() as stack:
        model, _ = stack.enter_context(hybrid_liteagent_llm_server(
            answer_map=answers, host="0.0.0.0",
        ))
        upstream = dict(model, base_url=model["base_url"].replace("127.0.0.1", docker_host),
                        max_tokens=128, reasoning_effort="high")
        secret_file = directory / "broker.secret"
        descriptor = os.open(secret_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            secret = secrets.token_urlsafe(32)
            stream.write(secret)
        broker = ExperimentBroker(directory / "broker", secret, {
            model["model_name"]: dict(llm=upstream, max_calls=10, timeout=10),
        }, [task_image])
        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), handler(broker)))
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        stack.callback(worker.join)
        stack.callback(server.shutdown)
        env = dict(
            CORSI_BROKER_URL=f"http://127.0.0.1:{server.server_port}",
            CORSI_BROKER_SECRET_FILE=str(secret_file),
            CORSI_BROKER_JEV_HOST=docker_host,
            CORSI_EXAMPLE_API_KEY=model["api_key"],
            CORSI_EXAMPLE_BASE_URL=model["base_url"],
            CORSI_EXAMPLE_MODEL=model["model_name"],
        )
        previous = {key: os.environ.get(key) for key in env}
        os.environ.update(env)
        try:
            with create_run(load_recipe(recipe), run_dir=directory / "run") as prepared:
                result = prepared.run()
                audit = prepared.audit(result["selected_version"])
                outcomes = [
                    row["event"]["status"]
                    for row in prepared._kernel.archive.query(kind="attempt_finished")
                ]
                summary = dict(outcomes=outcomes, test=audit["metrics"]["correct"],
                               selected_version=result["selected_version"])
                if (
                    outcomes != ["promoted", "promoted", "rejected_gate"]
                    or not audit["complete"]
                    or summary["test"] != 1.0
                ):
                    raise RuntimeError(f"Unexpected joint example outcome: {summary}")
                return summary
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--task-image", required=True)
    parser.add_argument("--docker-host", default="host.docker.internal")
    args = parser.parse_args()
    print(json.dumps(run(args.directory.resolve(), task_image=args.task_image,
                         docker_host=args.docker_host)))
