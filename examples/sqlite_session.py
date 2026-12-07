"""Reopen an agent session from SQLite."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from orqen import Agent, EchoProvider, SQLiteStore


async def main() -> None:
    with TemporaryDirectory() as directory:
        database = Path(directory) / "sessions.sqlite3"
        agent = Agent("assistant", EchoProvider(), store=SQLiteStore(database))
        first = await agent.run("Save this conversation.", session_id="demo")

        reopened = SQLiteStore(database)
        _, messages = reopened.load(f"assistant:{first.session_id}")
        print(f"Recovered {len(messages)} messages for session {first.session_id}.")
        resumed = Agent("assistant", EchoProvider(), store=reopened)
        result = await resumed.run("Continue the conversation.", session_id=first.session_id)
        print(result.output)


if __name__ == "__main__":
    asyncio.run(main())
