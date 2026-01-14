from pydantic import BaseModel, Field
from typing import Any, Dict, Optional
from uuid import UUID

class RunCreateIn(BaseModel):
    workflow_key: str = Field(min_length=1)
    workflow_version: int = Field(ge=1, default=1)
    trigger_type: str = Field(default="manual")
    trigger_ref: Dict[str, Any] = Field(default_factory=dict)
    risk_tier: str = Field(default="low")
    cost_cap_cents: int = Field(ge=1, default=50)

class RunCreateOut(BaseModel):
    workflow_run_id: UUID
    status: str
