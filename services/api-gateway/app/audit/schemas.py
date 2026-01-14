from pydantic import BaseModel, Field
from typing import Any, Dict, Optional
from uuid import UUID

class AuditAppendIn(BaseModel):
    workflow_run_id: UUID
    step_run_id: Optional[UUID] = None
    event_type: str = Field(min_length=1)
    event_json: Dict[str, Any]
    prev_chain_hash: Optional[str] = None

class AuditAppendOut(BaseModel):
    chain_hash: str
