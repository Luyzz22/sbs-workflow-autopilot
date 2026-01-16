from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy import text

from app.db.conn import db_conn

JsonObject = Dict[str, Any]


def load_connector_credential(*, tenant_id: str, connector_key: str) -> Optional[JsonObject]:
    """
    Load connector credential row (tenant_id + connector_key).
    Returns None if missing.
    """
    with db_conn() as conn:
        row = conn.execute(
            text(
                """
                SELECT credential_json, scopes, principal
                FROM connector_credential
                WHERE tenant_id = CAST(:tenant_id AS uuid)
                  AND connector_key = :connector_key
                LIMIT 1
                """
            ),
            {"tenant_id": tenant_id, "connector_key": connector_key},
        ).mappings().first()

    if not row:
        return None

    return {
        "credential_json": row["credential_json"],
        "scopes": row["scopes"],
        "principal": row["principal"],
    }


def save_connector_credential_json(*, tenant_id: str, connector_key: str, credential_json: JsonObject) -> None:
    """
    Persist updated credential_json after refresh. No-op if row missing.
    """
    with db_conn() as conn:
        conn.execute(
            text(
                """
                UPDATE connector_credential
                SET credential_json = CAST(:credential_json AS jsonb),
                    updated_at = now()
                WHERE tenant_id = CAST(:tenant_id AS uuid)
                  AND connector_key = :connector_key
                """
            ),
            {"tenant_id": tenant_id, "connector_key": connector_key, "credential_json": credential_json},
        )
        conn.commit()
