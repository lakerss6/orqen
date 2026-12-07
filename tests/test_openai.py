import asyncio
import json

import pytest

from orqen import Message, OpenAIProvider, RetryableProviderError, ToolCall

openai = pytest.importorskip("openai")
httpx = pytest.importorskip("httpx")


def test_openai_maps_tool_messages_and_usage():
    def handler(request):
        body = json.loads(request.content)
        assert request.url.path == "/v1/chat/completions"
        assert body["messages"][0]["tool_calls"][0]["function"]["arguments"] == "{}"
        assert body["messages"][1]["tool_call_id"] == "call_1"
        assert body["max_completion_tokens"] == 80
        return httpx.Response(200, json={
            "id": "local-test", "object": "chat.completion", "created": 0, "model": "test",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "Result received"},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
        })

    async def run():
        async with OpenAIProvider("test", api_key="test-only") as provider:
            await provider.aclose()
            provider._client = openai.AsyncOpenAI(
                api_key="test-only", max_retries=0, base_url="https://test.invalid/v1",
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            )
            messages = (
                Message("assistant", calls=(ToolCall("call_1", "add", "{}"),)),
                Message("tool", '{"result":1}', tool_call_id="call_1"),
            )
            return await provider.complete(messages, [], max_output_tokens=80)

    reply = asyncio.run(run())
    assert reply.content == "Result received"
    assert reply.usage.input_tokens == 10
    assert reply.usage.output_tokens == 4


def test_openai_429_is_retryable():
    async def run():
        async with OpenAIProvider("test", api_key="test-only") as provider:
            await provider.aclose()
            provider._client = openai.AsyncOpenAI(
                api_key="test-only", max_retries=0, base_url="https://test.invalid/v1",
                http_client=httpx.AsyncClient(
                    transport=httpx.MockTransport(lambda request: httpx.Response(429)),
                ),
            )
            await provider.complete((Message("user", "Hello"),), [], max_output_tokens=10)

    with pytest.raises(RetryableProviderError, match="429"):
        asyncio.run(run())
