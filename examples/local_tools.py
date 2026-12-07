"""Execute a typed tool and emit a trace with a deterministic provider."""

import asyncio
import json

from orqen import Agent, Limits, Reply, RunResult, ToolCall


class LocalProvider:
    def __init__(self, a: int, b: int) -> None:
        self.arguments = json.dumps({"a": a, "b": b})

    async def complete(self, messages, tools, *, max_output_tokens):
        if messages[-1].role == "tool":
            outcome = json.loads(messages[-1].content)
            if "error" in outcome:
                return Reply(f"Tool blocked: {outcome['error']}.")
            return Reply(f"The total is {outcome['result']}.")
        return Reply(calls=(ToolCall("sum-1", "add", self.arguments),))


async def calculate(a: int, b: int, *, allow_tool: bool = True) -> RunResult:
    agent = Agent(
        "calculator",
        LocalProvider(a, b),
        allowed_tools={"add"} if allow_tool else frozenset(),
        limits=Limits(max_steps=2, max_tool_calls=1),
    )

    @agent.tool
    async def add(a: int, b: int) -> int:
        """Add two integers."""
        return a + b

    return await agent.run(f"Add {a} and {b}.")


async def main() -> None:
    result = await calculate(21, 21)
    for event in result.events:
        print(f"{event.name:<18} {event.tool or ''}".rstrip())
    print(result.output)


if __name__ == "__main__":
    asyncio.run(main())
