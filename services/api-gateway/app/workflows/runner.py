from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple
from types import SimpleNamespace

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import text

from ..audit.store import append_audit_event
from ..db.engine import engine

WorkflowStep = Tuple[str, str, Dict[str, Any]]  # (step_key, tool_name, request_json)


def _workflow_steps(workflow_key: str, workflow_version: int) -> List[WorkflowStep]:
    # MVP: deterministic static definition
    if workflow_key == "invoice_approval_mvp" and int(workflow_version) == 1:
        return [
            ("extract_invoice", "tool.echo", {"phase": "extract_invoice"}),
            ("request_approval", "tool.echo", {"phase": "request_approval"}),
            ("finalize", "tool.echo", {"phase": "finalize"}),
        ]
    raise ValueError(f"Unknown workflow_key/version: {workflow_key!r}/{workflow_version!r}")


def _json_from_response(resp: JSONResponse) -> Dict[str, Any]:
    try:
        return json.loads((resp.body or b"{}").decode("utf-8"))
    except Exception:
        return {"detail": "unparseable_error_response"}


def execute_workflow_run(*, tenant_id: str, workflow_run_id: str) -> Dict[str, Any]:
    """
    Executes the workflow synchronously step-by-step, reusing the existing /steps/run behavior.
    Runner-level audit:
      - run.started
      - run.succeeded OR run.failed
    """
    with engine.begin() as conn:
        wr = conn.execute(
            text(
                """
                SELECT wd.key AS workflow_key, wd.version AS workflow_version
FROM workflow_run wr
JOIN workflow_definition wd
  ON wd.id = wr.workflow_def_id AND wd.tenant_id = wr.tenant_id
WHERE wr.tenant_id=:tenant_id AND wr.id=:id
                """
            ),
            {"tenant_id": tenant_id, "id": workflow_run_id},
        ).fetchone()

        if not wr:
            raise ValueError(f"workflow_run not found: {workflow_run_id}")

        workflow_key, workflow_version = wr
        steps = _workflow_steps(workflow_key, int(workflow_version))

        append_audit_event(
            conn,
            tenant_id=tenant_id,
            workflow_run_id=workflow_run_id,
            step_run_id=None,
            event_type="run.started",
            event_json={"workflow_key": workflow_key, "workflow_version": int(workflow_version)},
            prev_chain_hash=None,
        )

        results: List[Dict[str, Any]] = []

    # NOTE: We intentionally execute steps outside the above transaction to keep
    # run-level audit/status updates decoupled from step-level transactions.
    for step_key, tool_name, request_json in steps:
        idem = f"run:{workflow_run_id}:step:{step_key}:attempt:1"

        # Reuse the exact same step execution path (no duplicate semantics).
        from ..steps.router import run_step  # uses engine.begin internally
        from ..steps.schemas import StepRunIn, ToolSpec

        fake_request = SimpleNamespace(state=SimpleNamespace(tenant_id=tenant_id))

        payload = StepRunIn(
            workflow_run_id=workflow_run_id,
            step_key=step_key,
            idempotency_key=idem,
            tool=ToolSpec(tool_name=tool_name, connector_key=None, request_json=request_json),
            evidence=None,
        )

        try:
            resp = run_step(payload, fake_request)
        except HTTPException as ex:
            # Unknown tool / bad request => fail the run (fail-safe)
            with engine.begin() as conn:
                append_audit_event(
                    conn,
                    tenant_id=tenant_id,
                    workflow_run_id=workflow_run_id,
                    step_run_id=None,
                    event_type="run.failed",
                    event_json={"step_key": step_key, "error": ex.detail},
                    prev_chain_hash=None,
                )
                conn.execute(
                    text("UPDATE workflow_run SET status='failed' WHERE tenant_id=:tenant_id AND id=:id"),
                    {"tenant_id": tenant_id, "id": workflow_run_id},
                )
            return {"workflow_run_id": workflow_run_id, "status": "failed", "failed_step": step_key, "error": ex.detail}

        if isinstance(resp, JSONResponse) and resp.status_code >= 400:
            err = _json_from_response(resp)
            with engine.begin() as conn:
                append_audit_event(
                    conn,
                    tenant_id=tenant_id,
                    workflow_run_id=workflow_run_id,
                    step_run_id=None,
                    event_type="run.failed",
                    event_json={"step_key": step_key, "error": err},
                    prev_chain_hash=None,
                )
                conn.execute(
                    text("UPDATE workflow_run SET status='failed' WHERE tenant_id=:tenant_id AND id=:id"),
                    {"tenant_id": tenant_id, "id": workflow_run_id},
                )
            return {"workflow_run_id": workflow_run_id, "status": "failed", "failed_step": step_key, "error": err}

        # Success: StepRunOut (pydantic model)
        step_out = resp.model_dump() if hasattr(resp, "model_dump") else dict(resp)
        if isinstance(step_out, dict) and "step_key" not in step_out:
            step_out["step_key"] = step_key
        results.append(step_out)

    with engine.begin() as conn:
        append_audit_event(
            conn,
            tenant_id=tenant_id,
            workflow_run_id=workflow_run_id,
            step_run_id=None,
            event_type="run.succeeded",
            event_json={
                "workflow_key": workflow_key,
                "workflow_version": workflow_version,
                "steps": [{"step_key": r.get("step_key"), "status": r.get("status")} for r in results],
            },
            prev_chain_hash=None,
        )
        conn.execute(
            text("UPDATE workflow_run SET status='succeeded' WHERE tenant_id=:tenant_id AND id=:id"),
            {"tenant_id": tenant_id, "id": workflow_run_id},
        )

    return {"workflow_run_id": workflow_run_id, "status": "succeeded", "steps": results}

