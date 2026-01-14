from fastapi import APIRouter, Request, HTTPException
from .runner import execute_workflow_run
from uuid import uuid4
from sqlalchemy import text

from .schemas import RunCreateIn, RunCreateOut
from ..db.conn import db_conn
from ..audit.store import get_last_chain_hash, append_audit_event

router = APIRouter(prefix="/workflows", tags=["workflows"])

@router.post("/runs/{workflow_run_id}/execute")
def execute_run(workflow_run_id: str, request: Request):
    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        raise HTTPException(status_code=400, detail="missing_tenant_context")

    try:
        return execute_workflow_run(tenant_id=str(tenant_id), workflow_run_id=workflow_run_id)
    except ValueError as ex:
        raise HTTPException(status_code=404, detail=str(ex))

@router.post("/runs", response_model=RunCreateOut)
def create_run(request: Request, payload: RunCreateIn):
    tenant_id = request.state.tenant_id

    with db_conn() as conn:
        wf = conn.execute(
            text(
                """
                SELECT id
                FROM workflow_definition
                WHERE tenant_id = :tenant_id AND key = :key AND version = :version
                LIMIT 1
                """
            ),
            {"tenant_id": str(tenant_id), "key": payload.workflow_key, "version": payload.workflow_version},
        ).fetchone()

        if not wf:
            return RunCreateOut(workflow_run_id=uuid4(), status="missing_workflow_definition")

        run_id = uuid4()

        conn.execute(
            text(
                """
                INSERT INTO workflow_run
                  (id, tenant_id, workflow_def_id, status, trigger_type, trigger_ref, risk_tier, cost_cap_cents, cost_accum_cents, started_at)
                VALUES
                  (:id, :tenant_id, :workflow_def_id, :status, :trigger_type, CAST(:trigger_ref AS jsonb), :risk_tier, :cost_cap_cents, 0, now())
                """
            ),
            {
                "id": str(run_id),
                "tenant_id": str(tenant_id),
                "workflow_def_id": str(wf.id),
                "status": "running",
                "trigger_type": payload.trigger_type,
                "trigger_ref": json_dumps(payload.trigger_ref),
                "risk_tier": payload.risk_tier,
                "cost_cap_cents": payload.cost_cap_cents,
            },
        )

        event_json = {
            "action": "workflow_run_created",
            "workflow_key": payload.workflow_key,
            "workflow_version": payload.workflow_version,
            "trigger_type": payload.trigger_type,
            "risk_tier": payload.risk_tier,
            "cost_cap_cents": payload.cost_cap_cents,
        }

        prev = get_last_chain_hash(conn, str(tenant_id), str(run_id))
        append_audit_event(
            conn=conn,
            tenant_id=str(tenant_id),
            workflow_run_id=str(run_id),
            step_run_id=None,
            event_type="run.created",
            event_json=event_json,
            prev_chain_hash=prev,
        )

        conn.commit()

    return RunCreateOut(workflow_run_id=run_id, status="running")


def json_dumps(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)
