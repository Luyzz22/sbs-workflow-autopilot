from __future__ import annotations

from typing import Callable, Dict

from .types import ToolContext, JsonObject
from . import echo
from . import fail

ToolFn = Callable[[JsonObject, ToolContext], JsonObject]

TOOL_REGISTRY: Dict[str, ToolFn] = {
    "tool.echo": echo.execute,
    "tool.fail": fail.execute,
}


def has_tool(tool_name: str) -> bool:
    return tool_name in TOOL_REGISTRY


class UnknownToolError(ValueError):
    pass


def execute_tool(tool_name: str, request_json: JsonObject, ctx: ToolContext) -> JsonObject:
    fn = TOOL_REGISTRY.get(tool_name)
    if not fn:
        raise UnknownToolError(f"Unknown tool_name={tool_name!r}")
    return fn(request_json or {}, ctx)
