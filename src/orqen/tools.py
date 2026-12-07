"""Explicitly registered async tools with schemas derived from scalar annotations."""

import inspect
import json
import math
import re
from dataclasses import dataclass
from typing import Awaitable, Callable, get_type_hints

_SCALARS = {str: "string", bool: "boolean", int: "integer", float: "number"}


def _matches(value: object, kind: type) -> bool:
    if kind is float:
        return type(value) in (int, float) and math.isfinite(value)
    return type(value) is kind


@dataclass(frozen=True)
class Tool:
    name: str
    handler: Callable[..., Awaitable[object]]
    arguments: dict[str, type]
    required: tuple[str, ...]
    description: str

    @classmethod
    def from_function(cls, handler: Callable[..., Awaitable[object]]) -> "Tool":
        if not inspect.iscoroutinefunction(handler):
            raise TypeError("Tools must be async functions")
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", handler.__name__):
            raise ValueError("Invalid tool name")
        hints = get_type_hints(handler)
        arguments = {}
        required = []
        for name, param in inspect.signature(handler).parameters.items():
            if param.kind not in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY):
                raise TypeError("Tool parameters must accept keyword arguments")
            kind = hints.get(name)
            if kind not in _SCALARS:
                raise TypeError(f"Tool parameter {name} must be annotated str, bool, int, or float")
            if param.default is inspect.Parameter.empty:
                required.append(name)
            elif not _matches(param.default, kind):
                raise TypeError(f"Invalid default for tool parameter {name}")
            arguments[name] = kind
        return cls(handler.__name__, handler, arguments, tuple(required), inspect.getdoc(handler) or "")

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {name: {"type": _SCALARS[kind]} for name, kind in self.arguments.items()},
                    "required": list(self.required),
                    "additionalProperties": False,
                },
            },
        }

    def parse(self, raw: str) -> dict:
        arguments = json.loads(raw)
        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be a JSON object")
        if arguments.keys() - self.arguments.keys() or set(self.required) - arguments.keys():
            raise ValueError("Unexpected or missing tool parameters")
        if any(not _matches(value, self.arguments[name]) for name, value in arguments.items()):
            raise ValueError("Invalid tool parameter type")
        return arguments
