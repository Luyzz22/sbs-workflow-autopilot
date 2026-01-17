from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .schemas import StepRunIn, StepRunOut
from ..audit.store import append_audit_event
from ..db.engine import engine
from ..tools.registry import execute_tool, has_tool
from ..tools.types import ToolContext

router = APIRouter(prefix="/steps", tags=["steps"])


def _canon_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@router.post("/run", response_model=StepRunOut)
def run_step(payload: StepRunIn, request: Request):
    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        raise HTTPException(status_code=400, detail="missing_tenant_context")

    run_id = payload.workflow_run_id
    step_key = payload.step_key
    idem = payload.idempotency_key

    tool_name = payload.tool.tool_name
    if not has_tool(tool_name):
        raise HTTPException(
            status_code=400,
            detail={"error": "unknown_tool", "message": f"Unknown tool_name={tool_name!r}"},
        )

    connector_key = payload.tool.connector_key
    req_json: Dict[str, Any] = payload.tool.request_json or {}

    req_canon = _canon_json(req_json)
    req_sha = _sha256_hex(req_canon)
    started_ms = int(time.time() * 1000)

    try:
        with engine.begin() as conn:
            # 0) Validate workflow_run_id exists (avoid FK 500 -> 400)
            try:
                uuid.UUID(str(run_id))
            except Exception:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": "invalid_workflow_run_id",
                        "message": f"workflow_run_id is not a valid UUID: {run_id}",
                    },
                )
            wr = conn.execute(
                text(
                    "SELECT 1 FROM workflow_run WHERE tenant_id=:tenant_id AND id=:id LIMIT 1"
                ),
                {"tenant_id": str(tenant_id), "id": str(run_id)},
            ).fetchone()
            if not wr:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": "unknown_workflow_run",
                        "message": f"workflow_run_id is not present in workflow_run for this tenant: {run_id}",
                    },
                )

            # 1) Idempotency: if tool_call exists, return it (success) or 500 (failed)
            existing = conn.execute(
                text(
                    """
                    SELECT id, step_run_id, status, response_json, error
                    FROM tool_call
                    WHERE tenant_id=:tenant_id AND idempotency_key=:idem
                    LIMIT 1
                    """
                ),
                {"tenant_id": str(tenant_id), "idem": idem},
            ).fetchone()

            if existing:
                tool_call_id, step_run_id, tool_status, response_json, tool_error = existing
                if tool_status != "succeeded":
                    return JSONResponse(
                        status_code=500,
                        content={
                            "detail": {
                                "error": "tool_failed",
                                "tool_call_id": str(tool_call_id),
                                "message": tool_error or "tool_call_failed",
                            }
                        },
                    )

                sr = conn.execute(
                    text(
                        """
                        SELECT attempt, status
                        FROM step_run
                        WHERE tenant_id=:tenant_id AND id=:step_run_id
                        """
                    ),
                    {"tenant_id": str(tenant_id), "step_run_id": str(step_run_id)},
                ).fetchone()

                attempt = int(sr[0]) if sr else 1
                step_status = sr[1] if sr else "succeeded"

                return StepRunOut(
                    step_run_id=str(step_run_id),
                    attempt=attempt,
                    status=step_status,
                    tool_call_id=str(tool_call_id),
                    tool_status=str(tool_status),
                    response_json=response_json or {},
                    evidence_id=None,
                    evidence_sha256=None,
                )

            # 2) Determine next attempt for this (tenant, run, step_key)
            attempt = conn.execute(
                text(
                    """
                    SELECT COALESCE(MAX(attempt), 0) + 1
                    FROM step_run
                    WHERE tenant_id=:tenant_id AND workflow_run_id=:run_id AND step_key=:step_key
                    """
                ),
                {"tenant_id": str(tenant_id), "run_id": run_id, "step_key": step_key},
            ).scalar_one()

            step_run_id = str(uuid.uuid4())
            tool_call_id = str(uuid.uuid4())

            # 3) Create step_run (running)
            conn.execute(
                text(
                    """
                    INSERT INTO step_run
                      (id, tenant_id, workflow_run_id, step_key, attempt, status, idempotency_key, input_json, started_at)
                    VALUES
                      (:id, :tenant_id, :run_id, :step_key, :attempt, :status, :idem, CAST(:input_json AS jsonb), now())
                    """
                ),
                {
                    "id": step_run_id,
                    "tenant_id": str(tenant_id),
                    "run_id": run_id,
                    "step_key": step_key,
                    "attempt": int(attempt),
                    "status": "running",
                    "idem": idem,
                    "input_json": req_canon,
                },
            )

            # 4) Create tool_call ledger row (created)
            conn.execute(
                text(
                    """
                    INSERT INTO tool_call
                      (id, tenant_id, workflow_run_id, step_run_id, tool_name, connector_key, idempotency_key,
                       request_json, response_json, request_sha256, status, attempt)
                    VALUES
                      (:id, :tenant_id, :run_id, :step_run_id, :tool_name, :connector_key, :idem,
                       CAST(:request_json AS jsonb), '{}'::jsonb, :request_sha256, :status, :attempt)
                    """
                ),
                {
                    "id": tool_call_id,
                    "tenant_id": str(tenant_id),
                    "run_id": run_id,
                    "step_run_id": step_run_id,
                    "tool_name": tool_name,
                    "connector_key": connector_key,
                    "idem": idem,
                    "request_json": req_canon,
                    "request_sha256": req_sha,
                    "status": "created",
                    "attempt": 0,
                },
            )

            append_audit_event(
                conn,
                tenant_id=str(tenant_id),
                workflow_run_id=run_id,
                step_run_id=step_run_id,
                event_type="step.started",
                event_json={
                    "attempt": int(attempt),
                    "step_key": step_key,
                    "tool_name": tool_name,
                    "idempotency_key": idem,
                },
                prev_chain_hash=None,
            )

            # 5) Execute tool
            ctx = ToolContext(
                tenant_id=str(tenant_id),
                workflow_run_id=run_id,
                step_run_id=step_run_id,
                tool_name=tool_name,
                connector_key=connector_key,
            )

            try:
                resp_json = execute_tool(tool_name, req_json, ctx)
            except Exception as ex:
                tool_error = str(ex)
                # IMPORTANT: write failure rows + audit, then RETURN (no raise) so tx commits
                conn.execute(
                    text(
                        """
                        UPDATE tool_call
                        SET status='failed',
                            error=:error,
                            finished_at=now(),
                            duration_ms=(EXTRACT(EPOCH FROM (now() - created_at)) * 1000)::int
                        WHERE tenant_id=:tenant_id AND id=:id
                        """
                    ),
                    {"tenant_id": str(tenant_id), "id": tool_call_id, "error": tool_error},
                )
                conn.execute(
                    text(
                        """
                        UPDATE step_run
                        SET status='failed',
                            error_json=CAST(:error_json AS jsonb),
                            finished_at=now()
                        WHERE tenant_id=:tenant_id AND id=:id
                        """
                    ),
                    {
                        "tenant_id": str(tenant_id),
                        "id": step_run_id,
                        "error_json": json.dumps({"error": "tool_failed", "message": tool_error}),
                    },
                )

                append_audit_event(
                    conn,
                    tenant_id=str(tenant_id),
                    workflow_run_id=run_id,
                    step_run_id=step_run_id,
                    event_type="tool.failed",
                    event_json={
                        "tool_name": tool_name,
                        "tool_call_id": tool_call_id,
                        "error": tool_error,
                    },
                    prev_chain_hash=None,
                )
                append_audit_event(
                    conn,
                    tenant_id=str(tenant_id),
                    workflow_run_id=run_id,
                    step_run_id=step_run_id,
                    event_type="step.failed",
                    event_json={"attempt": int(attempt), "step_key": step_key, "error": tool_error},
                    prev_chain_hash=None,
                )

                return JSONResponse(
                    status_code=500,
                    content={
                        "detail": {
                            "error": "tool_failed",
                            "tool_call_id": tool_call_id,
                            "message": tool_error,
                        }
                    },
                )

            # 6) Mark success
            resp_canon = _canon_json(resp_json)
            resp_sha = _sha256_hex(resp_canon)
            duration_ms = int(time.time() * 1000) - started_ms

            conn.execute(
                text(
                    """
                    UPDATE tool_call
                    SET status='succeeded',
                        response_json=CAST(:response_json AS jsonb),
                        response_sha256=:response_sha256,
                        finished_at=now(),
                        duration_ms=:duration_ms
                    WHERE tenant_id=:tenant_id AND id=:id
                    """
                ),
                {
                    "tenant_id": str(tenant_id),
                    "id": tool_call_id,
                    "response_json": resp_canon,
                    "response_sha256": resp_sha,
                    "duration_ms": int(duration_ms),
                },
            )

            conn.execute(
                text(
                    """
                    UPDATE step_run
                    SET status='succeeded',
                        output_json=CAST(:output_json AS jsonb),
                        finished_at=now()
                    WHERE tenant_id=:tenant_id AND id=:id
                    """
                ),
                {
                    "tenant_id": str(tenant_id),
                    "id": step_run_id,
                    "output_json": resp_canon,
                },
            )

            append_audit_event(
                conn,
                tenant_id=str(tenant_id),
                workflow_run_id=run_id,
                step_run_id=step_run_id,
                event_type="tool.succeeded",
                event_json={"tool_name": tool_name, "tool_call_id": tool_call_id},
                prev_chain_hash=None,
            )
            append_audit_event(
                conn,
                tenant_id=str(tenant_id),
                workflow_run_id=run_id,
                step_run_id=step_run_id,
                event_type="step.succeeded",
                event_json={"attempt": int(attempt), "step_key": step_key},
                prev_chain_hash=None,
            )

            evidence_id: Optional[str] = None
            evidence_sha: Optional[str] = None

            if payload.evidence is not None:
                evidence_id = str(uuid.uuid4())
                obj_ref = payload.evidence.object_ref or {}
                obj_canon = _canon_json(obj_ref)
                evidence_sha = _sha256_hex(obj_canon)

                conn.execute(
                    text(
                        """
                        INSERT INTO evidence_artifact
                          (id, tenant_id, workflow_run_id, kind, object_ref, sha256)
                        VALUES
                          (:id, :tenant_id, :run_id, :kind, CAST(:object_ref AS jsonb), :sha256)
                        """
                    ),
                    {
                        "id": evidence_id,
                        "tenant_id": str(tenant_id),
                        "run_id": run_id,
                        "kind": payload.evidence.kind,
                        "object_ref": obj_canon,
                        "sha256": evidence_sha,
                    },
                )

                append_audit_event(
                    conn,
                    tenant_id=str(tenant_id),
                    workflow_run_id=run_id,
                    step_run_id=step_run_id,
                    event_type="evidence.created",
                    event_json={"kind": payload.evidence.kind, "sha256": evidence_sha, "evidence_id": evidence_id},
                    prev_chain_hash=None,
                )

            # Reload response_json to ensure jsonb roundtrip
            row = conn.execute(
                text("SELECT response_json, status FROM tool_call WHERE tenant_id=:tenant_id AND id=:id"),
                {"tenant_id": str(tenant_id), "id": tool_call_id},
            ).fetchone()
            response_json = row[0] if row else {}

            return StepRunOut(
                step_run_id=step_run_id,
                attempt=int(attempt),
                status="succeeded",
                tool_call_id=tool_call_id,
                tool_status="succeeded",
                response_json=response_json or {},
                evidence_id=evidence_id,
                evidence_sha256=evidence_sha,
            )

    except HTTPException:
        raise
    except Exception as ex:
        raise HTTPException(status_code=500, detail={"error": "step_run_unhandled", "message": str(ex)})
