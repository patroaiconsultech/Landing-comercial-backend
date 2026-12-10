# MULTI R18 — Neon storage qualification and transport gate

Status: LAB evidence; no deployment, staging schema migration or inference authorized by this report. Baseline R15 419f0fb81622cedebab16e9e0aa565a9bb90019b remains unchanged.

## Confirmed evidence
- PatroAI Neon organization: Free; project dedicated to MULTI; 0.25 CU; region US West.
- Fresh r18-concurrency-lab branch from empty staging; PostgreSQL 18.7. Six statements from the exact R15 ledger schema blob e06b31efa643e81ad2706e0a93411c198fc72b9d applied in the lab only.
- Runtime login authenticated; no neon_superuser membership, no owner membership, no administrative attributes, no ledger table access. Function EXECUTE and schema USAGE granted. Direct SELECT denied (42501).
- Twenty calls issued in two parallel batches of ten, using the runtime login; 10 accepted, 10 denied, no errors. Owner readback: 10 requests, 63850 microUSD, extra call denied.
- TEMP privilege revoked in the dedicated lab database only; runtime CONNECT remains true.
- A newly created synthetic isolation database denied the runtime connection (42501) after its own PUBLIC CONNECT/TEMP privileges were removed. No commercial database was accessed or changed.
- Actual runtime connections to Neon-managed postgres and template1 were possible. The provider explicitly documents that cloud_admin owns those databases and user roles cannot revoke PUBLIC CONNECT there. This differs from R15 laboratory assumptions; do not claim exact equivalence or modify provider-managed ACLs. Source: https://neon.com/docs/manage/database-access
- The operational staging branch was confirmed without ledger schema and without runtime role; no synthetic records present.

## Pending transport proof
A temporary Railway STAGING-only patch is prepared, not deployed. It retains the R08 source and disabled MULTI; uses a separate restricted lab connection variable and temporary pre-deploy command with verified TLS, read-only transaction, expected database/login, function privilege and denied direct ledger access. No provider calls or schema writes. Restore the R13 pre-deploy configuration and remove the temporary lab binding before any R15 activation; do not treat the lab as operational storage. No production change.

## Independent decision required
AO-01 to assess the explicit provider-system-database exception against the R15 gate. The proposed replacement criterion is denial of access to every other user-owned database and protected ledger objects; the project must remain exclusive to MULTI. Do not waive the gate silently. Any remaining risks from provider-managed databases must be evaluated independently. Real provisioning, R15 deployment and inference are separate gates. No paid plan upgrade.

The transport test, actual staging schema, runtime login, safe connection transfer, cold-start tolerance and end-to-end chat remain unqualified. Reservation values are conservative estimates, not invoice limits.
