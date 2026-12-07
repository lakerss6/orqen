"""Crash and recover a local support-ticket agent using sample data."""

import argparse
import asyncio
import json
import select
import sqlite3
import subprocess
import sys
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from orqen import ApprovalRequest, DurableRunner, RunBusy, SQLiteRunStore, current_tool_invocation_id

from support_triage import DEFAULT_CASE, ticket_prompt, triage_agent

TICKET = ticket_prompt(DEFAULT_CASE)


async def _pause_for_crash(armer: str | None, point: str) -> None:
    if armer == point:
        print("ready-to-kill", flush=True)
        await asyncio.Event().wait()


def build_runner(directory: Path, crash_point: str | None = None) -> DurableRunner:
    async def create_followup(ticket: str, account_id: str) -> dict:
        """Write one follow-up record for this invocation."""
        await _pause_for_crash(crash_point, "before-action")
        key = current_tool_invocation_id()
        with closing(sqlite3.connect(directory / "destination.sqlite3")) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS followups (
                    invocation TEXT PRIMARY KEY, ticket TEXT NOT NULL, account_id TEXT NOT NULL
                )
            """)
            db.execute("INSERT OR IGNORE INTO followups VALUES (?, ?, ?)", (key, ticket, account_id))
            record = db.execute(
                "SELECT ticket, account_id FROM followups WHERE invocation = ?", (key,)
            ).fetchone()
            if record != (ticket, account_id):
                raise ValueError("Idempotency key reused with a different request")
        await _pause_for_crash(crash_point, "after-action")
        return {"ticket": ticket}

    async def approve_sample(request: ApprovalRequest) -> bool:
        # Running this CLI authorizes this specific synthetic destination write.
        return request.arguments == {"ticket": DEFAULT_CASE["id"], "account_id": DEFAULT_CASE["account_id"]}

    agent = triage_agent(DEFAULT_CASE, create_followup, approve_sample, simulate_outage=True, timeout_s=60)
    return DurableRunner(agent, SQLiteRunStore(directory / "runs.sqlite3"), revision="triage-v2")


def worker_command(directory: Path, run_id: str, crash_point: str | None = None) -> list[str]:
    command = [sys.executable, str(Path(__file__).resolve()), "--worker", str(directory), run_id]
    if crash_point is not None:
        command.extend(("--pause-at", crash_point))
    return command


def wait_for_crash_point(worker: subprocess.Popen[str]) -> None:
    assert worker.stdout is not None
    if not select.select([worker.stdout], [], [], 12)[0] or worker.stdout.readline().strip() != "ready-to-kill":
        raise RuntimeError("Worker did not reach the configured crash point")


def run_demo(directory: Path, crash_point: str) -> dict:
    runner = build_runner(directory)
    run_id = runner.create(TICKET)
    command = worker_command(directory, run_id, crash_point)
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as worker:
        try:
            wait_for_crash_point(worker)
        finally:
            worker.kill()
            worker.wait(timeout=5)

    before = runner.store.inspect(run_id)
    with closing(sqlite3.connect(directory / "destination.sqlite3")) as db:
        before_count = _followup_count(db)
    resumed = json.loads(subprocess.check_output(worker_command(directory, run_id), text=True, timeout=15))
    with closing(sqlite3.connect(directory / "destination.sqlite3")) as db:
        after_count = _followup_count(db)
    return {
        **resumed,
        "initial_run_id": before.run_id,
        "status_at_crash": before.status,
        "crash_point": crash_point,
        "followups_at_crash": before_count,
        "followups_after_recovery": after_count,
    }


def _followup_count(db: sqlite3.Connection) -> int:
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'followups'").fetchone() is None:
        return 0
    return db.execute("SELECT COUNT(*) FROM followups").fetchone()[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print structured demo results")
    parser.add_argument("--crash", choices=["before-action", "after-action"], default="after-action")
    parser.add_argument("--worker", nargs=2, metavar=("DIRECTORY", "RUN_ID"), help=argparse.SUPPRESS)
    parser.add_argument("--pause-at", choices=["before-action", "after-action"], help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.worker:
        directory, run_id = args.worker
        runner = build_runner(Path(directory), args.pause_at)
        try:
            result = asyncio.run(runner.resume(run_id))
        except RunBusy:
            return 3
        snapshot = runner.store.inspect(run_id)
        print(json.dumps({
            "run_id": run_id, "status": snapshot.status, "output": result.output,
            "events": [asdict(item) for item in snapshot.events],
        }))
        return 0

    with TemporaryDirectory(prefix="orqen-recovery-") as directory:
        result = run_demo(Path(directory), args.crash)
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"Started:   {result['initial_run_id']}")
    print(f"SIGKILL:   {result['crash_point']} ({result['status_at_crash']})")
    print(f"Resumed:   {result['run_id']} ({result['status']})")
    print()
    for event in result["events"]:
        detail = " · ".join(value for value in (event["tool"], event["detail"]) if value)
        print(f"{event['elapsed_ms']:8.1f} ms  {event['name']:<19} {detail}".rstrip())
    print(f"\n{result['output']}")
    print(f"Follow-up records: {result['followups_at_crash']} at crash, "
          f"{result['followups_after_recovery']} after recovery")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
