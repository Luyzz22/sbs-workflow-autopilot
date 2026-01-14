from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional
from uuid import UUID

class EvidenceCreateIn(BaseModel):
    workflow_run_id: UUID
    kind: str = Field(min_length=1)  # z.B. invoice.extracted, contract.risk_summary, datev.export_receipt
    object_ref: Dict[str, Any] = Field(default_factory=dict)  # DB-Spalte: object_ref (jsonb)
    sha256: Optional[str] = None  # DB-Spalte: sha256 (optional provided; must match computed)

class EvidenceCreateOut(BaseModel):
    evidence_id: UUID
    sha256: str

class EvidenceListItem(BaseModel):
    id: UUID
    workflow_run_id: UUID
    kind: str
    sha256: Optional[str]
    object_ref: Dict[str, Any]

class EvidenceListOut(BaseModel):
    items: List[EvidenceListItem]
