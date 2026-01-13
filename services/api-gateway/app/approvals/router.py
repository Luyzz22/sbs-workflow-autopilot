from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from uuid import uuid4
from sqlalchemy import text

from .schemas import ApprovalCreateIn, ApprovalCreateOut, ApprovalListOut, ApprovalListItem
from ..db.conn import db_conn
from ..audit.store import get_last_chain_hash, append_audit_event

router = APIRouter(prefix="/approvals", tags=["approvals"])

@router.post("", response_model=ApprovalCreateOut)
def create_approval(request: Request, payload: ApprovalCreateIn):
    tenant_id = request.state.tenant_id

    try:
        with db_conn() as conn:
            # ensure workflow_run exists (FK safety)
            run = conn.execute(
                text("SELECT id FROM workflow_run WHERE tenant_id=:tenant_id AND id=:id LIMIT 1"),
                {"tenant_id": str(tenant_id), "id": str(payload.workflow_run_id)},
            ).fetchone()
            if not run:
                return JSONResponse(status_code=404, content={"detail": "workflow_run_not_found"})

            approval_id = uuid4()

            conn.execute(
                text(
                    """
                    INSERT INTO approval_request
                      (id, tenant_id, workflow_run_id, step_run_id, required_role, status, summary, evidence_refs)
                    VALUES
                      (:id, :tenant_id, :workflow_run_id, :step_run_id, :required_role, :status, :summary, CAST(:evidence_refs AS jsonb))
                    """
                ),
                {
                    "id": str(approval_id),
                    "tenant_id": str(tenant_id),
                    "workflow_run_id": str(payload.workflow_run_id),
                    "step_run_id": str(payload.step_run_id) if payload.step_run_id else None,
                    "required_role": payload.required_role,
                    "status": "pending",
                    "summary": payload.summary,
                    "evidence_refs": _json(payload.evidence_refs),
                },
            )

            # audit
            prev = get_last_chain_hash(conn, str(tenant_id), str(payload.workflow_run_id))
            append_audit_event(
                conn=conn,
                tenant_id=str(tenant_id),
                workflow_run_id=str(payload.workflow_run_id),
                step_run_id=str(payload.step_run_id) if payload.step_run_id else None,
                event_type="approval.requested",
                event_json={
                    "approval_request_id": str(approval_id),
                    "required_role": payload.required_role,
                    "summary": payload.summary,
                },
                prev_chain_hash=prev,
            )

            conn.commit()

        return ApprovalCreateOut(approval_request_id=approval_id, status="pending")

    except Exception as e:
        return JSONResponse(status_code=500, content={"detail": "approval_create_failed", "error": str(e)})


@router.get("", response_model=ApprovalListOut)
def list_approvals(request: Request, status: str = "pending"):
    tenant_id = request.state.tenant_id

    with db_conn() as conn:
        rows = conn.execute(
            text(
                """
                SELECT id, workflow_run_id, status, required_role, summary
                FROM approval_request
                WHERE tenant_id = :tenant_id AND status = :status
                ORDER BY created_at DESC
                LIMIT 50
                """
            ),
            {"tenant_id": str(tenant_id), "status": status},
        ).fetchall()

    return ApprovalListOut(
        items=[
            ApprovalListItem(
                id=r.id,
                workflow_run_id=r.workflow_run_id,
                status=r.status,
                required_role=r.required_role,
                summary=r.summary,
            )
            for r in rows
        ]
    )


def _json(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)
