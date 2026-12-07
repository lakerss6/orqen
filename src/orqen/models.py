"""Data exchanged between the executor, providers, and session stores."""

from dataclasses import dataclass
from typing import Literal, Mapping, Protocol, Sequence


class OrqenError(Exception):
    """Base class for execution errors."""


class ExecutionLimit(OrqenError):
    """A configured execution budget was exhausted."""


class ProviderError(OrqenError):
    """The provider request failed permanently or returned an invalid response."""


class RetryableProviderError(ProviderError):
    """The provider request can be attempted again."""


class SessionConflict(OrqenError):
    """Another run saved this session after it was loaded."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class ApprovalRequest:
    """Validated tool request passed to an application's approval policy."""

    tool: str
    arguments: Mapping[str, object]


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant", "tool"]
    content: str = ""
    calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class Reply:
    content: str = ""
    calls: tuple[ToolCall, ...] = ()
    usage: Usage = Usage()


class Provider(Protocol):
    async def complete(
        self, messages: Sequence[Message], tools: Sequence[dict], *, max_output_tokens: int
    ) -> Reply:
        """Produce either a final response or tool calls."""
        ...


@dataclass(frozen=True)
class TraceEvent:
    run_id: str
    name: str
    elapsed_ms: float
    step: int = 0
    tool: str | None = None
    detail: str | None = None


@dataclass(frozen=True)
class RunResult:
    run_id: str
    session_id: str
    output: str
    usage: Usage
    events: tuple[TraceEvent, ...]
