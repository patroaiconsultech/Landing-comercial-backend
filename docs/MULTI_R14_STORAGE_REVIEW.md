# MULTI R14 — Storage qualification proposal (AO-01 review)

Status: PREPARATION ONLY. No Railway migration, production change, live inference, or new infrastructure authorized.

## Scope

Preserve audited R08 commit 8aa70a4ef5e5dd4a243705eca31d4146fe4a72b2. This branch is laboratory-only. It adds tests and a review proposal, not a release. PostgreSQL 18.6 is qualified in R10 for the existing reservation mechanism. R14 tests that mechanism using a limited database principal in a disposable cluster. No real credentials, databases or visitor data are used.

## Proposed separation and acceptance gates

- Reuse the existing STAGING PostgreSQL instance only if its physical identity, private binding, database permissions, operational support, and impact on existing services are qualified by AO-01.
- Use a dedicated logical database and dedicated non-owner runtime principal. No fallback to commercial DATABASE_URL, no elevated runtime privileges, and no automatic DDL. The schema owner is separate from the runtime principal.
- Confirm runtime can connect only to its approved database, read the budget table, and perform the reservation INSERT/UPDATE with atomic commit. Confirm it cannot delete/reset counters, truncate, perform DDL, create temporary tables, or access unrelated commercial data.
- A different DSN string is not proof of distinct database or credentials. Verify resolved database and principal identities, plus effective privileges. Never print connection URLs or keys.
- The disposable fixture revokes default PUBLIC database access only in its synthetic cluster. Do NOT transpose those changes into an existing shared cluster. If equivalent isolation requires changing commercial access, managed service settings, or additional infrastructure, HOLD and seek an alternative/approval.
- The R08 implementation grants the runtime UPDATE ability on budget rows. Treat this as application-level enforcement, not protection against a compromised database principal. AO-01 must assess whether this residual risk is acceptable before live activation; otherwise require a narrower reservation interface and new review.
- Establish a supported, secret-safe provisioning method and separately authorized migration. No schema changes or connection reference until the target is qualified and AO-01 and CEO approve. Do not expose a migration endpoint.
- Post-provision qualification: database/principal identity, effective privileges, persistent reservation and bounded concurrency, disabled public chat, commercial health and no provider calls. Remove temporary deployment instructions or guard them for the intended phase only.
- Rollback: keep chat disabled, restore previous approved backend configuration if needed; preserve any future budget ledger and avoid destructive cleanup or quota resets. No activation before AO-01 terminal approval and explicit CEO authorization of real inference.

## Evidence

R08 focal CI: https://github.com/patroaiconsultech/Landing-comercial-backend/actions/runs/48553347820
R10 PostgreSQL 18.6 CI: https://github.com/patroaiconsultech/Landing-comercial-backend/actions/runs/48556406420
R11 HTTPS read-only: https://github.com/patroaiconsultech/Landing-comercial-backend/actions/runs/48557541741
R14 CI: separate disposable PostgreSQL 18.6 fixture; standard public GitHub runner, no secrets or paid provider.
R13 runtime evidence is retained in Railway and should be examined by the authorized auditor separately.

Requested AO-01 decision: GO_PREPARE_SUPPORTED_STORAGE_PROVISIONING or HOLD with concrete remediation. This is NOT authorization to run a migration, modify a live database, change commercial access or enable MULTI.
