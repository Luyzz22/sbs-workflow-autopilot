from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from .schemas import AuditAppendIn, AuditAppendOut
from ..db.conn import db_conn
from .store import get_last_chain_hash, append_audit_event

router = APIRouter(prefix="/audit", tags=["audit"])

@router.post("/append", response_model=AuditAppendOut)
def append_audit(request: Request, payload: AuditAppendIn):
    tenant_id = request.state.tenant_id

    try:
        with db_conn() as conn:
            last_hash = get_last_chain_hash(conn, str(tenant_id), str(payload.workflow_run_id))

            # Governance-first: if client provides prev hash, it must match DB
            if payload.prev_chain_hash is not None and payload.prev_chain_hash != last_hash:
                return JSONResponse(
                    status_code=409,
                    content={
                        "detail": "chain_hash_conflict",
                        "expected_prev_chain_hash": last_hash,
                        "provided_prev_chain_hash": payload.prev_chain_hash,
                    },
                )

            computed = append_audit_event(
                conn=conn,
                tenant_id=str(tenant_id),
                workflow_run_id=str(payload.workflow_run_id),
                step_run_id=str(payload.step_run_id) if payload.step_run_id else None,
                event_type=payload.event_type,
                event_json=payload.event_json,
                prev_chain_hash=last_hash,
            )
            conn.commit()

        return AuditAppendOut(chain_hash=computed)

    except Exception as e:
        # DEV only: surfaced for fast iteration
        return JSONResponse(
            status_code=500,
            content={"detail": "audit_append_failed", "error_type": e.__class__.__name__, "error": str(e)},
        )
