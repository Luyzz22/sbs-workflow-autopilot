from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from uuid import uuid4
from sqlalchemy import text
import json
import hashlib

from .schemas import EvidenceCreateIn, EvidenceCreateOut, EvidenceListOut, EvidenceListItem
from ..db.conn import db_conn
from ..audit.store import get_last_chain_hash, append_audit_event

router = APIRouter(prefix="/evidence", tags=["evidence"])

def _canonical_hash(obj) -> str:
    # deterministisch: gleiche JSON-Struktur => gleicher Hash
    s = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

@router.post("", response_model=EvidenceCreateOut)
def create_evidence(request: Request, payload: EvidenceCreateIn):
    tenant_id = request.state.tenant_id

    computed_hash = _canonical_hash({
        "kind": payload.kind,
        "uri": payload.uri,
        "content_json": payload.content_json,
    })

    if payload.content_hash and payload.content_hash != computed_hash:
        return JSONResponse(
            status_code=400,
            content={"detail": "content_hash_mismatch", "computed": computed_hash, "provided": payload.content_hash},
        )

    try:
        with db_conn() as conn:
            # FK safety: workflow_run must exist
            run = conn.execute(
                text("SELECT id FROM workflow_run WHERE tenant_id=:tenant_id AND id=:id LIMIT 1"),
                {"tenant_id": str(tenant_id), "id": str(payload.workflow_run_id)},
            ).fetchone()
            if not run:
                return JSONResponse(status_code=404, content={"detail": "workflow_run_not_found"})

            evidence_id = uuid4()

            conn.execute(
                text(
                    """
                    INSERT INTO evidence_artifact
                      (id, tenant_id, workflow_run_id, step_run_id, kind, uri, content_json, content_hash)
                    VALUES
                      (:id, :tenant_id, :workflow_run_id, :step_run_id, :kind, :uri, CAST(:content_json AS jsonb), :content_hash)
                    """
                ),
                {
                    "id": str(evidence_id),
                    "tenant_id": str(tenant_id),
                    "workflow_run_id": str(payload.workflow_run_id),
                    "step_run_id": str(payload.step_run_id) if payload.step_run_id else None,
                    "kind": payload.kind,
                    "uri": payload.uri,
                    "content_json": json.dumps(payload.content_json, ensure_ascii=False),
                    "content_hash": computed_hash,
                },
            )

            # Audit: evidence.created (hash-chained)
            prev = get_last_chain_hash(conn, str(tenant_id), str(payload.workflow_run_id))
            append_audit_event(
                conn=conn,
                tenant_id=str(tenant_id),
                workflow_run_id=str(payload.workflow_run_id),
                step_run_id=str(payload.step_run_id) if payload.step_run_id else None,
                event_type="evidence.created",
                event_json={
                    "evidence_id": str(evidence_id),
                    "kind": payload.kind,
                    "uri": payload.uri,
                    "content_hash": computed_hash,
                },
                prev_chain_hash=prev,
            )

            conn.commit()

        return EvidenceCreateOut(evidence_id=evidence_id, content_hash=computed_hash)

    except Exception as e:
        return JSONResponse(status_code=500, content={"detail": "evidence_create_failed", "error": str(e)})


@router.get("", response_model=EvidenceListOut)
def list_evidence(request: Request, workflow_run_id: str):
    tenant_id = request.state.tenant_id

    with db_conn() as conn:
        rows = conn.execute(
            text(
                """
                SELECT id, workflow_run_id, step_run_id, kind, uri, content_hash
                FROM evidence_artifact
                WHERE tenant_id=:tenant_id AND workflow_run_id=:run_id
                ORDER BY created_at ASC
                """
            ),
            {"tenant_id": str(tenant_id), "run_id": workflow_run_id},
        ).fetchall()

    return EvidenceListOut(
        items=[
            EvidenceListItem(
                id=r.id,
                workflow_run_id=r.workflow_run_id,
                step_run_id=r.step_run_id,
                kind=r.kind,
                uri=r.uri,
                content_hash=r.content_hash,
            )
            for r in rows
        ]
    )
