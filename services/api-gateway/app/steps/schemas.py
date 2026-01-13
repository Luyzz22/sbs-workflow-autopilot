from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class ToolSpec(BaseModel):
    tool_name: str = Field(..., examples=["tool.echo"])
    connector_key: Optional[str] = Field(default=None, examples=["gmail"])
    request_json: Dict[str, Any] = Field(default_factory=dict)


class EvidenceSpec(BaseModel):
    kind: str = Field(..., examples=["invoice.extracted"])
    object_ref: Dict[str, Any] = Field(default_factory=dict)


class StepRunIn(BaseModel):
    workflow_run_id: str
    step_key: str = Field(..., examples=["extract_invoice"])
    idempotency_key: str = Field(..., examples=["run:xyz:step:extract_invoice:attempt:1"])
    tool: ToolSpec
    evidence: Optional[EvidenceSpec] = None


class StepRunOut(BaseModel):
    step_run_id: str
    attempt: int
    status: str
    tool_call_id: str
    tool_status: str
    response_json: Dict[str, Any]
    evidence_id: Optional[str] = None
    evidence_sha256: Optional[str] = None
