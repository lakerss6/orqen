"""Versioned conversation state and explicit, durable key/value memory."""

import json
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Iterator, Protocol

if TYPE_CHECKING:
    import sqlite3

from .models import Message, SessionConflict, ToolCall


def _decode_messages(items: list[dict]) -> list[Message]:
    return [
        Message(item["role"], item["content"],
                tuple(ToolCall(**call) for call in item["calls"]), item["tool_call_id"])
        for item in items
    ]


class SessionStore(Protocol):
    def load(self, session_id: str) -> tuple[int, list[Message]]: ...
    def save(self, session_id: str, version: int, messages: list[Message]) -> None: ...


class InMemoryStore:
    def __init__(self) -> None:
        self._sessions: dict[str, tuple[int, list[Message]]] = {}
        self._lock = Lock()

    def load(self, session_id: str) -> tuple[int, list[Message]]:
        with self._lock:
            version, messages = self._sessions.get(session_id, (0, []))
            return version, messages.copy()

    def save(self, session_id: str, version: int, messages: list[Message]) -> None:
        with self._lock:
            if self._sessions.get(session_id, (0, []))[0] != version:
                raise SessionConflict("Session changed during execution")
            self._sessions[session_id] = (version + 1, messages.copy())


class SQLiteStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).resolve()
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, version INTEGER NOT NULL, messages TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS memory (
                    namespace TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
                    PRIMARY KEY (namespace, key)
                )
            """)

    @contextmanager
    def _connect(self) -> Iterator["sqlite3.Connection"]:
        import sqlite3

        db = sqlite3.connect(self.path, timeout=2)
        try:
            with db:
                yield db
        finally:
            db.close()

    def load(self, session_id: str) -> tuple[int, list[Message]]:
        with self._connect() as db:
            row = db.execute("SELECT version, messages FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            return 0, []
        version, raw = row
        return version, _decode_messages(json.loads(raw))

    def save(self, session_id: str, version: int, messages: list[Message]) -> None:
        raw = json.dumps([asdict(message) for message in messages])
        with self._connect() as db:
            if version == 0:
                cursor = db.execute("INSERT OR IGNORE INTO sessions VALUES (?, 1, ?)", (session_id, raw))
            else:
                cursor = db.execute(
                    "UPDATE sessions SET version = version + 1, messages = ? WHERE id = ? AND version = ?",
                    (raw, session_id, version),
                )
            if cursor.rowcount != 1:
                raise SessionConflict("Session changed during execution")

    def remember(self, namespace: str, key: str, value: object) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO memory VALUES (?, ?, ?) ON CONFLICT(namespace, key) DO UPDATE SET value=excluded.value",
                (namespace, key, json.dumps(value, allow_nan=False)),
            )

    def recall(self, namespace: str, key: str, default: object = None) -> object:
        with self._connect() as db:
            row = db.execute("SELECT value FROM memory WHERE namespace = ? AND key = ?", (namespace, key)).fetchone()
        return json.loads(row[0]) if row else default
