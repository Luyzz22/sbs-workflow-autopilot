from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.engine import Connection


def get_connector_credential(
    conn: Connection, *, tenant_id: str, connector_key: str
) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        text(
            """
            SELECT
              id,
              tenant_id,
              connector_key,
              credential_json,
              scopes,
              principal,
              created_at,
              updated_at
            FROM connector_credential
            WHERE tenant_id = :tenant_id AND connector_key = :connector_key
            LIMIT 1
            """
        ),
        {"tenant_id": tenant_id, "connector_key": connector_key},
    ).mappings().first()

    if not row:
        return None

    cred = row.get("credential_json")
    if isinstance(cred, str):
        try:
            cred = json.loads(cred)
        except Exception:
            pass

    scopes = row.get("scopes")
    if isinstance(scopes, str):
        try:
            scopes = json.loads(scopes)
        except Exception:
            pass

    return {
        "id": str(row["id"]),
        "tenant_id": str(row["tenant_id"]),
        "connector_key": row["connector_key"],
        "credential_json": cred,
        "scopes": scopes,
        "principal": row.get("principal"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def upsert_connector_credential(
    conn: Connection,
    *,
    tenant_id: str,
    connector_key: str,
    credential_json: Dict[str, Any],
    scopes: Optional[List[str]] = None,
    principal: Optional[str] = None,
) -> None:
    conn.execute(
        text(
            """
            INSERT INTO connector_credential
              (id, tenant_id, connector_key, credential_json, scopes, principal)
            VALUES
              (:id, :tenant_id, :connector_key,
               CAST(:credential_json AS jsonb),
               CAST(:scopes AS jsonb),
               :principal)
            ON CONFLICT (tenant_id, connector_key)
            DO UPDATE SET
              credential_json = EXCLUDED.credential_json,
              scopes = EXCLUDED.scopes,
              principal = EXCLUDED.principal,
              updated_at = now()
            """
        ),
        {
            "id": str(uuid.uuid4()),
            "tenant_id": tenant_id,
            "connector_key": connector_key,
            "credential_json": json.dumps(credential_json, ensure_ascii=False),
            "scopes": json.dumps(scopes, ensure_ascii=False) if scopes is not None else None,
            "principal": principal,
        },
    )


def delete_connector_credential(conn: Connection, *, tenant_id: str, connector_key: str) -> int:
    res = conn.execute(
        text(
            """
            DELETE FROM connector_credential
            WHERE tenant_id = :tenant_id AND connector_key = :connector_key
            """
        ),
        {"tenant_id": tenant_id, "connector_key": connector_key},
    )
    return int(getattr(res, "rowcount", 0) or 0)
