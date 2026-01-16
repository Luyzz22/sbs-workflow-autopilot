from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..db.conn import db_conn
from .store import delete_connector_credential, get_connector_credential, upsert_connector_credential


router = APIRouter(prefix="/connectors", tags=["connectors"])

ENV_ENABLE_API = "ENABLE_CONNECTOR_CREDENTIAL_API"
ENV_API_KEY = "CONNECTOR_CREDENTIAL_API_KEY"
ENV_ALLOW_INSECURE = "ALLOW_INSECURE_CONNECTOR_CREDENTIAL_API"
HEADER_API_KEY = "x-api-key"


def _require_api_enabled() -> None:
    if os.getenv(ENV_ENABLE_API) != "1":
        # Hide surface area unless explicitly enabled
        raise HTTPException(status_code=404, detail="Not found")


def _require_admin_auth(request: Request) -> None:
    expected = (os.getenv(ENV_API_KEY) or "").strip()
    if expected:
        got = (request.headers.get(HEADER_API_KEY) or "").strip()
        if got != expected:
            raise HTTPException(status_code=401, detail="Invalid x-api-key")
        return

    # No key configured: require explicit insecure opt-in
    if os.getenv(ENV_ALLOW_INSECURE) == "1":
        return

    raise HTTPException(
        status_code=403,
        detail=f"Admin auth not configured. Set {ENV_API_KEY} (recommended) or {ENV_ALLOW_INSECURE}=1 for local dev.",
    )


class CredentialUpsertIn(BaseModel):
    credential_json: Dict[str, Any] = Field(..., description="OAuth token payload (e.g. token.json contents).")
    scopes: Optional[List[str]] = Field(default=None, description="Optional scope list for governance/auditing.")
    principal: Optional[str] = Field(default=None, description="Human-readable principal (e.g. email/user).")


class CredentialMetaOut(BaseModel):
    ok: bool = True
    connector_key: str
    exists: bool
    scopes: Optional[Any] = None
    principal: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    credential_json: Optional[Dict[str, Any]] = None  # only when include_secret=1 and admin auth


@router.get("/{connector_key}/credential", response_model=CredentialMetaOut)
def get_credential(connector_key: str, request: Request, include_secret: int = 0):
    _require_api_enabled()

    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        raise HTTPException(status_code=400, detail="Missing tenant context")

    with db_conn() as conn:
        rec = get_connector_credential(conn, tenant_id=str(tenant_id), connector_key=connector_key)

    if not rec:
        return CredentialMetaOut(ok=True, connector_key=connector_key, exists=False)

    out = CredentialMetaOut(
        ok=True,
        connector_key=connector_key,
        exists=True,
        scopes=rec.get("scopes"),
        principal=rec.get("principal"),
        created_at=str(rec.get("created_at")) if rec.get("created_at") else None,
        updated_at=str(rec.get("updated_at")) if rec.get("updated_at") else None,
    )

    if include_secret == 1:
        _require_admin_auth(request)
        # Return full secret only with admin auth + explicit flag
        cred = rec.get("credential_json") or {}
        out.credential_json = cred if isinstance(cred, dict) else None

    return out


@router.put("/{connector_key}/credential")
def put_credential(connector_key: str, payload: CredentialUpsertIn, request: Request):
    _require_api_enabled()
    _require_admin_auth(request)

    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        raise HTTPException(status_code=400, detail="Missing tenant context")

    with db_conn() as conn:
        upsert_connector_credential(
            conn,
            tenant_id=str(tenant_id),
            connector_key=connector_key,
            credential_json=payload.credential_json,
            scopes=payload.scopes,
            principal=payload.principal,
        )
        conn.commit()

    return {"ok": True, "connector_key": connector_key, "status": "upserted"}


@router.delete("/{connector_key}/credential")
def delete_credential(connector_key: str, request: Request):
    _require_api_enabled()
    _require_admin_auth(request)

    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        raise HTTPException(status_code=400, detail="Missing tenant context")

    with db_conn() as conn:
        n = delete_connector_credential(conn, tenant_id=str(tenant_id), connector_key=connector_key)
        conn.commit()

    return {"ok": True, "connector_key": connector_key, "deleted": n}
