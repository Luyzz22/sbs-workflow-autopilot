# SBS Workflow Autopilot

MVP: Invoice -> Contract -> Approval -> DATEV -> Audit/Evidence

## API Smoke Test: /steps/run

Notes (dev/MVP):

- The API enforces `x-tenant-id` on most endpoints (including `/openapi.json`). `/health` and `/ready` are exempt.
- `x-tenant-id` must be a valid UUID and must already exist in the `tenant` table (FK/type uuid).
- `workflow_run_id` in `/steps/run` must be a valid UUID and must already exist in the `workflow_run` table (FK).

Quick DB queries (local default DB URL comes from `AUTOPILOT_DB_URL` fallback in `services/api-gateway/app/db/config.py`):

```bash
cd services/api-gateway
python3 - <<'PY'
from app.db.config import get_db_url
import psycopg

u = get_db_url().replace("postgresql+psycopg://", "postgresql://", 1)
with psycopg.connect(u) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM tenant ORDER BY id LIMIT 5")
        print("tenant ids:", [r[0] for r in cur.fetchall()])
        cur.execute("SELECT id FROM workflow_run ORDER BY id LIMIT 5")
        print("workflow_run ids:", [r[0] for r in cur.fetchall()])
PY

### Gmail Tool: optional SEND (dev-gated)

`tool.gmail` supports an optional `action=send`, but sending is **disabled by default**:

- Requires env: `ENABLE_GMAIL_SEND=1`
- Requires explicit scope: `https://www.googleapis.com/auth/gmail.send`
- Otherwise the tool returns `error=send_disabled` (or `missing_send_scope`)

