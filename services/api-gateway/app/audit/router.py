from fastapi import APIRouter, Request
from uuid import uuid4
from sqlalchemy import text
from .schemas import AuditAppendIn, AuditAppendOut
from .hashchain import chain_hash

router = APIRouter(prefix="/audit", tags=["audit"])

@router.post("/append", response_model=AuditAppendOut)
def append_audit(request: Request, payload: AuditAppendIn):
    tenant_id = request.state.tenant_id

    # compute chain hash deterministically
    computed = chain_hash(payload.prev_chain_hash, {
        "tenant_id": str(tenant_id),
        "workflow_run_id": str(payload.workflow_run_id),
        "step_run_id": str(payload.step_run_id) if payload.step_run_id else None,
        "event_type": payload.event_type,
        "event_json": payload.event_json,
    })

    # NOTE: DB wiring comes next step (engine/session). For now we return hash only.
    return AuditAppendOut(chain_hash=computed)
