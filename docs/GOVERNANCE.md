# Governance Policy (Enterprise / CFO-grade)

## Purpose
This repository is treated as production-grade software. We prioritize auditability, deterministic releases, and minimized operational risk.

## Current Constraint (GitHub Plan)
Branch protection / ruleset enforcement via the Branch Protection API is not available for this private repository on the current GitHub plan.
Therefore, governance is implemented via:
- repository-level merge-method policy (enforced),
- CI checks (signal + required by process),
- PR template evidence (required by process),
- disciplined merge procedure (required by process).

## Enforced (Repo Settings)
- Merge commits are disabled.
- Squash merge is allowed.
- Rebase merge is allowed.
- Delete branch on merge is enabled.

## Required by Process (Must Do)
Before merging any PR into `main`:
1. CI must be green (minimum: `api-gateway-pycompile`).
2. PR Template must be completed:
   - Evidence outputs (DB/audit proof where applicable),
   - Risk assessment,
   - Rollback plan.
3. “Two-person rule” when applicable:
   - If additional maintainers exist, at least one approval is required.
   - If solo maintainer, perform a self-review and leave an explicit “Approval note” comment summarizing evidence + risk + rollback.

## Merge Standard
- Prefer **Squash merge** for a single, audit-friendly change record per PR.
- Use **Rebase merge** only when preserving commit granularity is materially valuable.

## Change Management Notes
- Any production-safety gating (feature flags / environment flags like ENABLE_TEST_TOOLS) must be documented in the PR and tested in both modes.
- Any behavior that can cause side effects must be idempotent and proven by DB evidence.

