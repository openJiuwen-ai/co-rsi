"""Single-turn real-model Target; prompt is read from the requested snapshot."""
import json
import os
import time
import urllib.request

from corsi.substrate.configuration import fields, integer, text
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore


class PromptTarget:
    metering = "external"
    retry_safe = False
    execution_timeout = 120

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, dict(max_tokens=2048), ("api_base", "api_key_env", "model"))
        for key in ("api_base", "api_key_env", "model"):
            text(result[key], key)
        integer(result["max_tokens"], "max_tokens", 1)
        return result

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls(config, runtime["directory"])

    def __init__(self, config, directory):
        self.config, self.directory = config, directory

    @property
    def usage_provider(self):
        return "openai"

    @property
    def usage_model(self):
        return self.config["model"]

    def execute(self, snapshot_id, task, *, timeout):
        started = time.monotonic()
        store = SnapshotStore(self.directory, FileRules(lambda p: p == "prompts/system.md", "prompt"), create=False)
        prompt = store.load(snapshot_id).files["prompts/system.md"].content.decode()
        config = self.config
        body = dict(model=config["model"], max_tokens=config["max_tokens"], temperature=0,
                    messages=[dict(role="system", content=prompt),
                              dict(role="user", content=task.public_input["prompt"])])
        request = urllib.request.Request(config["api_base"].rstrip("/") + "/chat/completions",
            json.dumps(body).encode(), headers={"Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ[config["api_key_env"]]})
        with urllib.request.urlopen(request, timeout=min(timeout, 100)) as response:
            reply = json.load(response)
        usage = reply["usage"]
        source = dict(prompt_tokens=usage["prompt_tokens"], completion_tokens=usage["completion_tokens"],
                      total_tokens=usage["total_tokens"])
        if source["total_tokens"] != source["prompt_tokens"] + source["completion_tokens"]:
            raise ValueError("Provider usage totals differ")
        answer = reply["choices"][0]["message"]["content"]
        return dict(status="completed", answer=answer, elapsed=time.monotonic()-started,
                    output=dict(task_id=task.task_id, content_id=task.content_id, repetition=task.repetition,
                        answer=answer, usage=source),
                    token_usage=dict(provider="openai", model=config["model"], complete=True,
                        usage=dict(input_tokens=source["prompt_tokens"], output_tokens=source["completion_tokens"]),
                        granularity="aggregate", call_count=1))
