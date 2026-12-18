# coding: utf-8
"""CO-RSI Worker 模型客户端：从环境变量读取 OpenAI 兼容服务。

演进阶段的 Diagnose / Optimize 算子通过 ``ctx.model.invoke(messages=...)`` 调用本类。
配置只记录环境变量名，密钥本身从不写入 Recipe。
"""

import asyncio
import json
import os
import urllib.error
import urllib.request
from types import SimpleNamespace

from corsi.contracts.benchmark import AdapterError
from corsi.substrate.configuration import fields, integer, number, text


class ChatClient:
    """最小的 Chat Completions 客户端，返回带 content/finish_reason 的回执。"""

    metering = "none"
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(
            config,
            {
                "base_url_env": "OPENAI_BASE_URL",
                "api_key_env": "OPENAI_API_KEY",
                "model_env": "MODEL_NAME",
                "timeout": 180,
                "max_tokens": 8192,
                "temperature": None,
            },
        )
        for key in ("base_url_env", "api_key_env", "model_env"):
            text(result[key], key)
            if not result[key].isidentifier():
                raise ValueError(f"{key} must be an environment variable name")
        number(result["timeout"], "timeout")
        integer(result["max_tokens"], "max_tokens", 1)
        if result["temperature"] is not None:
            number(result["temperature"], "temperature", inclusive=True)
        return result

    def __init__(
        self,
        base_url_env="OPENAI_BASE_URL",
        api_key_env="OPENAI_API_KEY",
        model_env="MODEL_NAME",
        timeout=180,
        max_tokens=8192,
        temperature=None,
    ):
        self.base_url = _required_env(base_url_env).rstrip("/")
        self.api_key = _required_env(api_key_env)
        self.model = _required_env(model_env)
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.temperature = temperature

    async def invoke(self, *, messages, **kwargs):
        return await asyncio.to_thread(self._post, messages)

    def _post(self, messages):
        body = {"model": self.model, "messages": messages, "max_tokens": self.max_tokens}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        request = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            status = exc.code
            retryable = status in (408, 429) or status >= 500
            raise AdapterError(
                f"模型服务返回 HTTP {status}", retryable=retryable, fatal=not retryable
            ) from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            raise AdapterError("模型服务不可达或超时", retryable=True) from exc
        return _receipt(data)


def _receipt(data):
    choices = data.get("choices") if isinstance(data, dict) else None
    if not isinstance(choices, list) or not choices:
        raise AdapterError("模型响应缺少 choices", retryable=True)
    choice = choices[0] if isinstance(choices[0], dict) else {}
    message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
    content = message.get("content")
    if not isinstance(content, str):
        raise AdapterError("模型响应缺少文本内容", retryable=True)
    return SimpleNamespace(content=content, finish_reason=choice.get("finish_reason"))


def _required_env(name):
    value = os.environ.get(name)
    if value is None or not value.strip():
        raise AdapterError(f"缺少环境变量 {name}", fatal=True)
    return value.strip()
