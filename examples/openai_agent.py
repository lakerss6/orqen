"""Run a remote model with SQLite conversation history."""

import asyncio
import logging
import os
import sys

from orqen import Agent, OpenAIProvider, SQLiteStore


async def main(prompt: str) -> None:
    logging.basicConfig(level=logging.INFO)
    async with OpenAIProvider(os.environ["ORQEN_OPENAI_MODEL"]) as provider:
        agent = Agent(
            "assistant", provider,
            instructions="Answer concisely and distinguish facts from assumptions.",
            store=SQLiteStore(os.environ.get("ORQEN_SQLITE_PATH", "orqen.sqlite3")),
        )
        result = await agent.run(prompt, session_id="cli")
        print(result.output)
        print(result.usage)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python examples/openai_agent.py "Your question"')
    asyncio.run(main(sys.argv[1]))
