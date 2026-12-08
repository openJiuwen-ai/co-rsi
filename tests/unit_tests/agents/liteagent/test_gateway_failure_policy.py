# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""LiteAgent receipts for success and HTTP failure in both request modes."""

import pytest

from corsi.agents.liteagent import materialize_benchmark as materialize_liteagent
from corsi.agents.liteagent.runner import LiteAgentAdapter
from tests.support.liteagent_http import provider


@pytest.mark.parametrize(
    "upstream_stream,fail_first",
    [
        pytest.param(False, False, id="json-success"),
        pytest.param(True, False, id="sse-success"),
        pytest.param(True, True, id="sse-request-http-502"),
        pytest.param(False, True, id="json-request-http-502"),
    ],
)
def test_liteagent_gateway_receipt(tmp_path, upstream_stream, fail_first):
    source = materialize_liteagent(tmp_path / "source")
    working = tmp_path / "task"
    working.mkdir()
    with provider(failures=int(fail_first), failure_status=502) as (llm, requests):
        adapter = LiteAgentAdapter(
            dict(llm, model_api="chat_completions", llm_max_retries=2),
            max_turns=2,
            max_calls=3,
            timeout=20,
            trusted_model_gateway=upstream_stream,
            upstream_stream=upstream_stream,
        )
        answer, steps, usage, error = adapter.run_task(source, "Return only 42.", working)
    audit = next(step for step in steps if step["type"] == "trusted_model_gateway")
    (request,) = requests
    (record,) = audit["records"]
    assert request["_test_path"].endswith("/chat/completions")
    assert request.get("stream", False) is upstream_stream
    if upstream_stream:
        assert request["stream_options"] == {"include_usage": True}
    else:
        assert "stream_options" not in request
    assert usage.llm_calls == 1
    if fail_first:
        assert not answer and "Model HTTP 502" in error
        assert record["status_code"] == 502 and record["response_mode"] == "json"
        assert record["usage"] is None
        assert audit["violations"]
        assert usage.usage_unknown and usage.missing_usage_calls == 1
        assert usage.total_tokens == 0
    else:
        assert (answer, error) == ("42", None)
        assert record["status_code"] == 200
        assert record["response_mode"] == ("sse" if upstream_stream else "json")
        assert not audit["violations"]
        assert usage.total_tokens == 6 and not usage.usage_unknown
