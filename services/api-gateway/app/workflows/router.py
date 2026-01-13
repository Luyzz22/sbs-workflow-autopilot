from fastapi import APIRouter, Request
from uuid import uuid4
from sqlalchemy import text

from .schemas import RunCreateIn, RunCreateOut
from ..db.conn import db_conn
from ..audit.hashchain import chain_hash

router = APIRouter(prefix="/workflows", tags=["workflows"])

@router.post("/runs", response_model=RunCreateOut)
def create_run(request: Request, payload: RunCreateIn):
    tenant_id = request.state.tenant_id

    # Find workflow_definition by (tenant, key, version)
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
            # deterministic: do not auto-create defs here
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

        # Append audit event (hash-chained). For MVP we use empty prev hash.
        event_json = {
            "action": "workflow_run_created",
            "workflow_key": payload.workflow_key,
            "workflow_version": payload.workflow_version,
            "trigger_type": payload.trigger_type,
            "risk_tier": payload.risk_tier,
            "cost_cap_cents": payload.cost_cap_cents,
        }
        ch = chain_hash(None, {
            "tenant_id": str(tenant_id),
            "workflow_run_id": str(run_id),
            "step_run_id": None,
            "event_type": "run.created",
            "event_json": event_json,
        })

        conn.execute(
            text(
                """
                INSERT INTO audit_event (id, tenant_id, workflow_run_id, step_run_id, event_type, event_json, chain_hash)
                VALUES (:id, :tenant_id, :workflow_run_id, NULL, :event_type, CAST(:event_json AS jsonb), :chain_hash)
                """
            ),
            {
                "id": str(uuid4()),
                "tenant_id": str(tenant_id),
                "workflow_run_id": str(run_id),
                "event_type": "run.created",
                "event_json": json_dumps(event_json),
                "chain_hash": ch,
            },
        )

        conn.commit()

    return RunCreateOut(workflow_run_id=run_id, status="running")


def json_dumps(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)
