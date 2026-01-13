from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional
from uuid import UUID

class EvidenceCreateIn(BaseModel):
    workflow_run_id: UUID
    step_run_id: Optional[UUID] = None
    kind: str = Field(min_length=1)  # z.B. invoice.extracted, contract.risk_summary, datev.export_receipt
    uri: Optional[str] = None        # optional: Verweis auf Object Storage / DMS
    content_json: Dict[str, Any] = Field(default_factory=dict)
    content_hash: Optional[str] = None  # optional: wenn Client vorgibt, muss passen

class EvidenceCreateOut(BaseModel):
    evidence_id: UUID
    content_hash: str

class EvidenceListItem(BaseModel):
    id: UUID
    workflow_run_id: UUID
    step_run_id: Optional[UUID]
    kind: str
    uri: Optional[str]
    content_hash: str

class EvidenceListOut(BaseModel):
    items: List[EvidenceListItem]
