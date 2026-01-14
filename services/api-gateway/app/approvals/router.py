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


@router.post("/{approval_request_id}/decide")
def decide(request: Request, approval_request_id: str, decision: str):
    """
    decision: 'approved' | 'rejected'
    """
    tenant_id = request.state.tenant_id
    if decision not in ("approved", "rejected"):
        return JSONResponse(status_code=400, content={"detail": "invalid_decision"})

    with db_conn() as conn:
        ar = conn.execute(
            text(
                """
                SELECT id, workflow_run_id, step_run_id, status
                FROM approval_request
                WHERE tenant_id=:tenant_id AND id=:id
                LIMIT 1
                """
            ),
            {"tenant_id": str(tenant_id), "id": approval_request_id},
        ).fetchone()

        if not ar:
            return JSONResponse(status_code=404, content={"detail": "approval_not_found"})
        if ar.status != "pending":
            return JSONResponse(status_code=409, content={"detail": "approval_not_pending", "status": ar.status})

        conn.execute(
            text(
                """
                UPDATE approval_request
                SET status=:status, decided_at=now()
                WHERE tenant_id=:tenant_id AND id=:id
                """
            ),
            {"status": decision, "tenant_id": str(tenant_id), "id": approval_request_id},
        )

        # Minimal MVP semantics:
        # - approved => workflow_run continues (status stays running)
        # - rejected => workflow_run becomes blocked_rejected
        if decision == "rejected":
            conn.execute(
                text(
                    """
                    UPDATE workflow_run
                    SET status='rejected', finished_at=now()
                    WHERE tenant_id=:tenant_id AND id=:run_id
                    """
                ),
                {"tenant_id": str(tenant_id), "run_id": str(ar.workflow_run_id)},
            )

        prev = get_last_chain_hash(conn, str(tenant_id), str(ar.workflow_run_id))
        append_audit_event(
            conn=conn,
            tenant_id=str(tenant_id),
            workflow_run_id=str(ar.workflow_run_id),
            step_run_id=str(ar.step_run_id) if ar.step_run_id else None,
            event_type="approval.decided",
            event_json={"approval_request_id": approval_request_id, "decision": decision},
            prev_chain_hash=prev,
        )

        conn.commit()

    return {"status": "ok", "decision": decision}


def _json(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)
