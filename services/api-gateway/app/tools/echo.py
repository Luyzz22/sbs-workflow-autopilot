from __future__ import annotations

from .types import ToolContext, JsonObject


def execute(request_json: JsonObject, ctx: ToolContext) -> JsonObject:
    # Trivial reference tool for MVP
    return {"echo": request_json or {}}
