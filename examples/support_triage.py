"""Shared sample support workflow for the browser and recovery demo."""

import json
from pathlib import Path
from typing import Awaitable, Callable, Sequence

from orqen import (
    Agent, ApprovalRequest, Limits, Message, Reply, RetryableProviderError, ToolCall,
)

CASES = {case["id"]: case for case in json.loads(Path(__file__).with_name("support_cases.json").read_text())}
DEFAULT_CASE = CASES["DEMO-42"]


def ticket_prompt(case: dict[str, str]) -> str:
    return f"Sample ticket {case['id']}: {case['account']} reports: {case['request']}"


class TriageProvider:
    def __init__(self, case: dict[str, str], *, simulate_outage: bool = False) -> None:
        self.case = case
        self.simulate_outage = simulate_outage

    async def complete(
        self, messages: Sequence[Message], tools: Sequence[dict], *, max_output_tokens: int
    ) -> Reply:
        latest = messages[-1]
        if latest.role == "user":
            if self.simulate_outage:
                self.simulate_outage = False
                raise RetryableProviderError("Simulated provider outage")
            return Reply(calls=(ToolCall("account", "lookup_account", json.dumps({"account": self.case["account"]})),))
        outcome = json.loads(latest.content)
        if "error" in outcome:
            return Reply(f"No follow-up created for {self.case['id']}.")
        if latest.tool_call_id == "account":
            account = outcome["result"]
            arguments = json.dumps({"ticket": self.case["id"], "account_id": account["id"]})
            return Reply(calls=(ToolCall("followup", "create_followup", arguments),))
        return Reply(f"Prepared one follow-up for {outcome['result']['ticket']}.")


def triage_agent(
    case: dict[str, str],
    create_followup: Callable[..., Awaitable[dict[str, str]]],
    approve: Callable[[ApprovalRequest], Awaitable[bool]],
    *,
    simulate_outage: bool = False,
    timeout_s: float = 120,
) -> Agent:
    agent = Agent(
        "sample-triage", TriageProvider(case, simulate_outage=simulate_outage),
        allowed_tools=frozenset({"lookup_account", "create_followup"}),
        approval_required=frozenset({"create_followup"}), approve=approve,
        limits=Limits(max_steps=3, max_tool_calls=2, timeout_s=timeout_s, tool_timeout_s=20),
    )

    @agent.tool
    async def lookup_account(account: str) -> dict[str, str]:
        """Look up a synthetic account."""
        if account != case["account"]:
            raise ValueError("Unknown sample account")
        return {"id": case["account_id"]}

    agent.tool(create_followup)
    return agent
