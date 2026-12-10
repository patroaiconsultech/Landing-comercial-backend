# MULTI R16 — Supported provisioning gate

Status: HOLD_SUPPORTED_PROVISIONING. R15 product commit remains 419f0fb81622cedebab16e9e0aa565a9bb90019b. This document only; no deployment, migration, configuration change, real inference, or paid resource.

## Decision basis

R15 ledger CI passed 8/8 on PostgreSQL 18.6. The existing STAGING backend remains on R08. The prior Railway metadata reports distinct volume instances in STAGING and production; no real database/principal isolation is inferred. R13 proves private connectivity, not authorization to alter the database.

Railway database support scope explicitly excludes direct SQL modifications of roles and server configuration. Pre-deploy commands are supported for application schema migrations, but do not override that policy. PostgreSQL grants PUBLIC CONNECT by default: a newly created login alone cannot prove denial of access to other databases. Do not change shared or commercial ACLs, database image, settings, network exposure, or credentials to force an outcome.

References:
- https://docs.railway.com/databases#database-support-scope
- https://docs.railway.com/deployments/pre-deploy-command
- https://www.postgresql.org/docs/18/ddl-priv.html

## One supervised operation — conditional runbook

1. Confirm a provider-supported method for an isolated logical database, a separate owner and restricted runtime identity, on the existing service without changing existing database permissions. Written provider guidance or an already supported facility is required. If unavailable, STOP before changes; no new service or self-management transition without explicit approval.
2. Verify target STAGING instance and private binding, effective existing permissions and absence of name collisions using approved read-only administration. Do not read commercial records or disclose secrets. Confirm no commercial ACL change is necessary.
3. After AO-01 approval and specific CEO authorization only: use the supported provisioning facility, securely establish the dedicated connection secret and apply the exact reviewed R15 schema only to the qualified destination. The application pre-deploy mechanism may perform the authorized schema operation with bounded execution, not server/role administration outside support. Keep chat disabled. Preserve owner/runtime separation.
4. Verify effective function-only access, no direct ledger writes, no access to unrelated databases, correct identity, durable reservations and concurrent cap using an approved synthetic qualification strategy that does not reset the real ledger. Preserve commercial health. No provider calls. Remove temporary provisioning configuration, preserving evidence.
5. Only after separate approval deploy R15 with disabled chat, verify exact source and readiness, then request a bounded live inference authorization. Separate production authorization required.

Stop on incomplete evidence, unsupported method, ambiguous target, unexpected privileges, or partial results. No automatic retries of uncertain mutations. Preserve existing deployments and any ledger records; no destructive rollback.

## Provider clarification (not sent)

Does Railway provide a supported way on its official PostgreSQL service to provision a separate logical database and least-privilege runtime login, with access confined to that database, without modifying existing databases' ACLs or losing database support? If yes, identify the supported dashboard/CLI/API path. If not, identify the supported isolation option and its cost implications. No credentials or internal identifiers are needed in this inquiry.

## AO-01 decision requested

Accept R15 LAB evidence; preserve HOLD_PROVISIONING, HOLD_MIGRATION, HOLD_REMOTE_DEPLOY, HOLD_REAL_INFERENCE, HOLD_PRODUCTION_MULTI. Resolve the provider support condition before authorizing any writes. If reuse is impossible under current constraints, present a costed alternative for explicit CEO decision, not an automatic change.
