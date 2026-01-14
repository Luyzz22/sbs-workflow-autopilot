
## 2026-01-14 — Workflow Execute Hardening (Step 15.6.x)
- Outcome: `/workflows/runs/{id}/execute` production-safe and audit-complete.
- Fix: runner reads workflow key/version via `workflow_definition` (schema-source-of-truth).
- Audit: `run.started` + `run.succeeded` emitted; `run.succeeded.steps` includes non-null `step_key` values.
- Controls: CI gate `api-gateway-pycompile`, PR template governance, squash-merge auditability.
- Rollback: revert main commit `117471b...` (PR #2 squash merge).

