"""Run a local agent without a network connection or API credentials."""

import asyncio

from orqen import Agent, EchoProvider


async def main() -> None:
    agent = Agent("hello", provider=EchoProvider())
    result = await agent.run("Hello, Orqen.")
    print(result.output)


if __name__ == "__main__":
    asyncio.run(main())
