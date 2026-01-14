# Executive Summary (for non-engineers)
- Customer / business outcome (1 sentence):
- Why now (risk, revenue, cost, compliance):
- Scope at a glance (what area changes, what does NOT change):

# Change Summary (engineering)
- What changed (1–3 bullets):
- Key files / modules:
- Backwards compatibility / migrations:

# Evidence (required)
## API / Behavior
- [ ] OpenAPI verified (`/openapi.json`)
- [ ] Idempotency verified (same idempotency_key ⇒ no duplicate ledger rows)
- [ ] Unknown tool guard verified (400 + **no DB writes**)
- [ ] Failure semantics verified (if applicable): **ledger + audit committed**, replay stable

## DB / Audit Proof (paste outputs)
- tool_call rows (SELECT …):
- step_run rows (SELECT …):
- audit_event rows (SELECT …):

# Risk & Controls
- Risk level: Low / Medium / High
- Blast radius (who/what can be impacted):
- Primary failure modes:
- Mitigations (feature flags, guards, defaults):
- Monitoring / alerting changes (if any):

# Rollback Plan (required)
- Revert commits (list SHAs in order):
- Post-rollback smoke test commands:
- Data cleanup needed? (Yes/No; if yes, describe)

# Security, Privacy, Compliance
- [ ] No secrets / credentials added
- [ ] Tenant isolation preserved (`x-tenant-id`)
- [ ] Audit trail semantics preserved (append-only intent)
- [ ] PII considerations reviewed (if applicable)

# Performance & Cost
- Latency impact (expected):
- DB write amplification (reads/writes per request):
- Cost/rate-limit considerations:

# Reviewer Notes
- Suggested review order:
- Questions / decisions needed from reviewers:
