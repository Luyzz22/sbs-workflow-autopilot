from __future__ import annotations

from typing import Any, Dict, Optional
from uuid import UUID, uuid4
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from .hashchain import chain_hash


def get_last_chain_hash(conn: Connection, tenant_id: str, workflow_run_id: str) -> Optional[str]:
    row = conn.execute(
        text(
            """
            SELECT chain_hash
            FROM audit_event
            WHERE tenant_id = :tenant_id AND workflow_run_id = :workflow_run_id
            ORDER BY created_at DESC
            LIMIT 1
            """
        ),
        {"tenant_id": tenant_id, "workflow_run_id": workflow_run_id},
    ).fetchone()
    return row.chain_hash if row else None


def append_audit_event(
    conn: Connection,
    tenant_id: str,
    workflow_run_id: str,
    step_run_id: Optional[str],
    event_type: str,
    event_json: Dict[str, Any],
    prev_chain_hash: Optional[str] | None = None,
) -> str:
    payload = {
        "tenant_id": tenant_id,
        "workflow_run_id": workflow_run_id,
        "step_run_id": step_run_id,
        "event_type": event_type,
        "event_json": event_json,
    }
    computed = chain_hash(prev_chain_hash, payload)

    conn.execute(
        text(
            """
            INSERT INTO audit_event (id, tenant_id, workflow_run_id, step_run_id, event_type, event_json, chain_hash)
            VALUES (:id, :tenant_id, :workflow_run_id, :step_run_id, :event_type, CAST(:event_json AS jsonb), :chain_hash)
            """
        ),
        {
            "id": str(uuid4()),
            "tenant_id": tenant_id,
            "workflow_run_id": workflow_run_id,
            "step_run_id": step_run_id,
            "event_type": event_type,
            "event_json": json.dumps(event_json, ensure_ascii=False),
            "chain_hash": computed,
        },
    )
    return computed
