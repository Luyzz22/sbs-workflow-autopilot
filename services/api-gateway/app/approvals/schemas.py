from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional
from uuid import UUID

class ApprovalCreateIn(BaseModel):
    workflow_run_id: UUID
    step_run_id: Optional[UUID] = None
    required_role: str = Field(default="Approver", min_length=1)
    summary: str = Field(min_length=1)
    evidence_refs: Dict[str, Any] = Field(default_factory=dict)

class ApprovalCreateOut(BaseModel):
    approval_request_id: UUID
    status: str

class ApprovalListItem(BaseModel):
    id: UUID
    workflow_run_id: UUID
    status: str
    required_role: str
    summary: str

class ApprovalListOut(BaseModel):
    items: List[ApprovalListItem]
