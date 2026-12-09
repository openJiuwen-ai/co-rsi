"""Local model and Broker setup shared by JEV integration tests."""

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


@contextmanager
def hybrid_liteagent_llm_server(*, answer_map: dict[str, str], host: str = "127.0.0.1"):
    """Mock OpenAI Chat Completions server reflecting system prompt & jev_gate `continue` turns."""
    requests_log: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
            requests_log.append(body)
            messages = body.get("messages") or []
            system_text = next((m.get("content", "") for m in messages if m.get("role") == "system"), "")
            user_text = next((m.get("content", "") for m in messages if m.get("role") == "user"), "")
            has_verify_rule = "VERIFY_ENTITIES" in system_text
            has_jev_continue = any(
                m.get("role") == "user" and "System-1 verification gate" in str(m.get("content", ""))
                for m in messages
            )

            gold = "unknown"
            is_multihop = False
            for q_key, ans in answer_map.items():
                if q_key in user_text:
                    gold = ans
                    is_multihop = "multihop" in q_key.lower()
                    break

            if is_multihop:
                # Multi-hop questions require BOTH `VERIFY_ENTITIES` in Harness AND `jev_gate` continue from M1!
                if has_verify_rule and has_jev_continue:
                    content = f"<answer>{gold}</answer>"
                else:
                    content = "<answer>unverified_draft_guess</answer>"
            else:
                # Single-hop questions succeed once Harness has `VERIFY_ENTITIES`.
                if has_verify_rule:
                    content = f"<answer>{gold}</answer>"
                else:
                    content = "<answer>unverified_draft_guess</answer>"

            payload = json.dumps(
                {
                    "id": "hybrid-m2-mock",
                    "object": "chat.completion",
                    "created": 1,
                    "model": "hybrid-m2-mock",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": content},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 6, "total_tokens": 18},
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer((host, 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    try:
        yield (
            {
                "api_key": "offline-m2-key",
                "base_url": f"http://127.0.0.1:{server.server_port}/v1",
                "model_name": "hybrid-m2-mock",
            },
            requests_log,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


def hybrid_broker_options(stack, tmp_path, monkeypatch, image, llm_cfg):
    if not image:
        return {}
    from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
    from tests.support.container_resources import address
    from tests.support.sandbox_broker import SECRET, service
    upstream = address(llm_cfg)
    broker = ExperimentBroker(tmp_path / "broker", SECRET, {
        llm_cfg["model_name"]: dict(llm=upstream, max_calls=10, timeout=10),
    }, [image])
    monkeypatch.setenv("CORSI_BROKER_JEV_HOST", urlsplit(upstream["base_url"]).hostname)
    monkeypatch.setenv("CORSI_BROKER_URL", stack.enter_context(service(broker)))
    secret = tmp_path / "auth"
    secret.write_text(SECRET)
    monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret))
    return dict(
        container_image=image, model_only_network=True, trusted_model_gateway=True,
        reasoning_effort="high", jev_bind_host="0.0.0.0",
    )
