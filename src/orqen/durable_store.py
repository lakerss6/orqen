"""SQLite checkpoints and single-host ownership for durable agent runs."""

import json
import re
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Iterator, Literal

if TYPE_CHECKING:
    from sqlite3 import Connection

from .models import Message, OrqenError, ToolCall, TraceEvent, Usage
from .storage import SQLiteStore, _decode_messages

RunStatus = Literal["queued", "running", "interrupted", "completed", "failed"]


class RunBusy(OrqenError):
    """A worker already owns this run."""


class RunConfigurationError(OrqenError):
    """The worker configuration does not match the run's configuration."""


class RunFailed(OrqenError):
    """This run already ended in a terminal failure."""


@dataclass(frozen=True)
class RunInspection:
    run_id: str
    status: RunStatus
    events: tuple[TraceEvent, ...]


@dataclass
class _Checkpoint:
    history: list[Message]
    step: int = 1
    attempts: int = 0
    tool_count: int = 0
    pending: tuple[ToolCall, ...] = ()
    cursor: int = 0
    usage: Usage = Usage()
    output: str = ""

    @classmethod
    def load(cls, raw: str) -> "_Checkpoint":
        values = json.loads(raw)
        values["history"] = _decode_messages(values["history"])
        values["pending"] = tuple(ToolCall(**call) for call in values["pending"])
        values["usage"] = Usage(**values["usage"])
        return cls(**values)

    def dump(self) -> str:
        return json.dumps(asdict(self))


@dataclass(frozen=True)
class _Record:
    status: RunStatus
    configuration: str
    started: float
    deadline: float | None
    state: _Checkpoint


class SQLiteRunStore(SQLiteStore):
    """Store run state alongside SQLite sessions and memory on a local filesystem."""

    def __init__(self, path: str | Path) -> None:
        super().__init__(path)
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS agent_runs (
                    id TEXT PRIMARY KEY, status TEXT NOT NULL, configuration TEXT NOT NULL,
                    started REAL NOT NULL, deadline REAL, checkpoint TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS agent_run_events (
                    sequence INTEGER PRIMARY KEY, run_id TEXT NOT NULL, event TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS agent_run_events_by_run
                    ON agent_run_events (run_id, sequence);
                CREATE TABLE IF NOT EXISTS agent_tool_invocations (
                    id TEXT PRIMARY KEY, run_id TEXT NOT NULL, step INTEGER NOT NULL,
                    position INTEGER NOT NULL, result TEXT
                );
            """)

    @contextmanager
    def _claim(self, run_id: str) -> Iterator[None]:
        import fcntl

        if not re.fullmatch(r"[a-f0-9]{32}", run_id):
            raise ValueError("Invalid run ID")
        directory = self.path.with_name(self.path.name + ".locks")
        directory.mkdir(mode=0o700, exist_ok=True)
        # The file must remain in place so contenders always lock the same inode.
        with (directory / run_id).open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RunBusy(f"Run {run_id} already has a worker") from None
            yield

    def _create(self, run_id: str, configuration: str, prompt: str) -> None:
        started = time.time()
        event = TraceEvent(run_id, "run.queued", 0)
        with self._connect() as db:
            db.execute("INSERT INTO agent_runs VALUES (?, 'queued', ?, ?, NULL, ?)",
                       (run_id, configuration, started, _Checkpoint([Message("user", prompt)]).dump()))
            self._insert_events(db, (event,))

    def _load(self, run_id: str) -> _Record:
        with self._connect() as db:
            row = db.execute(
                "SELECT status, configuration, started, deadline, checkpoint FROM agent_runs WHERE id = ?",
                (run_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Unknown run: {run_id}")
        status, configuration, started, deadline, raw = row
        return _Record(status, configuration, started, deadline, _Checkpoint.load(raw))

    def _save(
        self, run_id: str, state: _Checkpoint, *events: TraceEvent,
        status: RunStatus = "running", deadline: float | None = None,
        finished_tool: tuple[str, str] | None = None,
    ) -> None:
        with self._connect() as db:
            if finished_tool is not None:
                db.execute("UPDATE agent_tool_invocations SET result = ? WHERE id = ?",
                           (finished_tool[1], finished_tool[0]))
            db.execute(
                "UPDATE agent_runs SET status = ?, checkpoint = ?, deadline = COALESCE(?, deadline) WHERE id = ?",
                (status, state.dump(), deadline, run_id),
            )
            self._insert_events(db, events)

    def _begin_tool(self, run_id: str, invocation: str, step: int, position: int) -> bool:
        with self._connect() as db:
            cursor = db.execute(
                "INSERT OR IGNORE INTO agent_tool_invocations VALUES (?, ?, ?, ?, NULL)",
                (invocation, run_id, step, position),
            )
            return cursor.rowcount == 1

    @staticmethod
    def _insert_events(db: "Connection", events: tuple[TraceEvent, ...]) -> None:
        db.executemany("INSERT INTO agent_run_events (run_id, event) VALUES (?, ?)",
                       ((event.run_id, json.dumps(asdict(event))) for event in events))

    def _emit(self, event: TraceEvent) -> None:
        with self._connect() as db:
            self._insert_events(db, (event,))

    def inspect(self, run_id: str) -> RunInspection:
        """Read a consistent status and trace snapshot without reading raw prompts or tool data."""
        with self._connect() as db:
            db.execute("BEGIN")
            row = db.execute("SELECT status FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise KeyError(f"Unknown run: {run_id}")
            rows = db.execute(
                "SELECT event FROM agent_run_events WHERE run_id = ? ORDER BY sequence", (run_id,)
            ).fetchall()
        return RunInspection(run_id, row[0], tuple(TraceEvent(**json.loads(item)) for (item,) in rows))
