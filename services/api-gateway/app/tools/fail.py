from __future__ import annotations

from .types import ToolContext, JsonObject


def execute(request_json: JsonObject, ctx: ToolContext) -> JsonObject:
    # Deterministic failure tool for testing failure semantics
    raise RuntimeError("tool.fail: intentional failure for step_run failure-path")
