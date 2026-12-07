"""Provider adapters. Optional remote integrations stay outside the executor."""

import os
from typing import Sequence

from .models import Message, ProviderError, Reply, RetryableProviderError, ToolCall, Usage


class EchoProvider:
    """Deterministic local provider for checking SDK integration without credentials."""

    async def complete(
        self, messages: Sequence[Message], tools: Sequence[dict], *, max_output_tokens: int
    ) -> Reply:
        prompt = next(message.content for message in reversed(messages) if message.role == "user")
        return Reply(f"Echo: {prompt}")


class OpenAIProvider:
    """Async Chat Completions adapter for models supporting function calling."""

    def __init__(self, model: str, *, api_key: str | None = None) -> None:
        from openai import AsyncOpenAI

        if not isinstance(model, str) or not model.strip():
            raise ValueError("An OpenAI model ID is required")
        key = api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ValueError("Set OPENAI_API_KEY or pass api_key")
        self.model = model
        self._client = AsyncOpenAI(api_key=key, max_retries=0)

    async def __aenter__(self) -> "OpenAIProvider":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.close()

    async def complete(
        self, messages: Sequence[Message], tools: Sequence[dict], *, max_output_tokens: int
    ) -> Reply:
        from openai import APIConnectionError, APIError, APIStatusError

        payload = []
        for message in messages:
            item: dict = {"role": message.role, "content": message.content}
            if message.calls:
                item["tool_calls"] = [
                    {"id": call.id, "type": "function",
                     "function": {"name": call.name, "arguments": call.arguments}}
                    for call in message.calls
                ]
            if message.tool_call_id is not None:
                item["tool_call_id"] = message.tool_call_id
            payload.append(item)
        request = {"tools": list(tools)} if tools else {}
        try:
            response = await self._client.chat.completions.create(
                model=self.model, messages=payload, max_completion_tokens=max_output_tokens, **request
            )
        except APIConnectionError:
            raise RetryableProviderError("Provider connection failed") from None
        except APIStatusError as error:
            if error.status_code in (408, 409, 429) or error.status_code >= 500:
                raise RetryableProviderError(f"Provider returned HTTP {error.status_code}") from None
            raise ProviderError(f"Provider returned HTTP {error.status_code}") from None
        except APIError:
            raise ProviderError("Provider request failed") from None

        if not response.choices:
            raise ProviderError("Provider returned no choices")
        choice = response.choices[0]
        if choice.finish_reason not in ("stop", "tool_calls"):
            raise ProviderError(f"Provider stopped with reason: {choice.finish_reason}")
        message = choice.message
        if message.refusal:
            raise ProviderError("Provider declined the request")
        calls = []
        for call in message.tool_calls or []:
            if call.type != "function":
                raise ProviderError("Unsupported provider tool call type")
            calls.append(ToolCall(call.id, call.function.name, call.function.arguments))
        if choice.finish_reason == "tool_calls" and not calls:
            raise ProviderError("Provider did not return the requested tool calls")
        usage = response.usage
        return Reply(message.content or "", tuple(calls),
                     Usage(usage.prompt_tokens, usage.completion_tokens) if usage else Usage())
