from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

JsonObject = Dict[str, Any]


@dataclass(frozen=True)
class ToolContext:
    tenant_id: str
    workflow_run_id: str
    step_run_id: str
    tool_name: str
    connector_key: Optional[str] = None
