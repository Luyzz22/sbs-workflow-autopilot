from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from uuid import uuid4
from sqlalchemy import text
import json

from .schemas import AuditAppendIn, AuditAppendOut
from .hashchain import chain_hash
from ..db.conn import db_conn

router = APIRouter(prefix="/audit", tags=["audit"])

@router.post("/append", response_model=AuditAppendOut)
def append_audit(request: Request, payload: AuditAppendIn):
    tenant_id = request.state.tenant_id

    event_payload = {
        "tenant_id": str(tenant_id),
        "workflow_run_id": str(payload.workflow_run_id),
        "step_run_id": str(payload.step_run_id) if payload.step_run_id else None,
        "event_type": payload.event_type,
        "event_json": payload.event_json,
    }
    computed = chain_hash(payload.prev_chain_hash, event_payload)

    try:
        event_json_str = json.dumps(payload.event_json, ensure_ascii=False)

        with db_conn() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO audit_event (id, tenant_id, workflow_run_id, step_run_id, event_type, event_json, chain_hash)
                    VALUES (:id, :tenant_id, :workflow_run_id, :step_run_id, :event_type, CAST(:event_json AS jsonb), :chain_hash)
                    """
                ),
                {
                    "id": str(uuid4()),
                    "tenant_id": str(tenant_id),
                    "workflow_run_id": str(payload.workflow_run_id),
                    "step_run_id": str(payload.step_run_id) if payload.step_run_id else None,
                    "event_type": payload.event_type,
                    "event_json": event_json_str,
                    "chain_hash": computed,
                },
            )
            conn.commit()

        return AuditAppendOut(chain_hash=computed)

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "detail": "audit_append_failed",
                "error_type": e.__class__.__name__,
                "error": str(e),
            },
        )
