# Summary
- What changed (1–3 bullets):
- Why it matters (customer, risk, cost, compliance):

# Scope
- In scope:
- Out of scope:

# Evidence
## API / Behavior
- [ ] OpenAPI updated/verified (`/openapi.json`)
- [ ] Idempotency verified (no duplicate ledger rows)
- [ ] Unknown tool guard verified (400 + no DB writes)
- [ ] Failure semantics verified (if applicable) with committed ledger + audit

## DB / Audit Proof (paste outputs)
- tool_call rows:
- step_run rows:
- audit_event rows:

# Risk Assessment
- Risk level: Low / Medium / High
- Failure modes:
- Mitigations:
- Monitoring/alerts impacted:

# Rollback Plan
- Revert commits (list SHAs):
- Post-rollback smoke test:

# Security & Compliance
- [ ] No secrets added
- [ ] Tenant isolation preserved (x-tenant-id)
- [ ] Audit trail semantics preserved

# Performance
- Latency impact:
- DB write amplification:

# Reviewer Notes
- Key files:
- Suggested review order:
