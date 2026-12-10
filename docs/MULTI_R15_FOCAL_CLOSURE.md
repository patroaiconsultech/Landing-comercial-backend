# MULTI R15 — Focal closure proposal for AO-01

Status: LAB candidate only. HOLD_PROVISIONING | HOLD_MIGRATION | HOLD_REAL_INFERENCE | HOLD_PRODUCTION_MULTI.

## R14-01: storage destination

Railway reports different volume instance identifiers for staging and production (reconfirmed independently of the logical volume identifier), both PostgreSQL 18.6. This is evidence of platform-level physical-instance separation, not proof of database/role isolation or binding of MULTI. R13 confirmed the existing private staging database connection only. Reuse it only if the following checks pass.

Supported path: Railway backend pre-deploy mechanism already qualified in R13 for bounded read-only checks. Prepare a reviewed, one-shot provisioning operation, separate from normal app startup and from preflight. Before any real DDL: verify exact staging service/environment, database destination, current principal and privilege catalog, whether the provider supports the planned role/database operation, and whether other existing databases allow the proposed runtime role access through PUBLIC or memberships. If isolation would require modifying global or commercial grants or unsupported managed-service configuration, STOP; no changes to those permissions. Obtain AO-01 approval and explicit CEO authorization. No executable live provisioning is installed by this branch.

Provisioning sequence proposed for later authorization: create a fresh dedicated logical database and non-owner runtime principal via supported administration; use a distinct schema owner; apply only the reviewed R15 schema to that new database; grant runtime schema USAGE and function EXECUTE only; securely bind the dedicated DSN to MULTI; prove database identity, effective privileges, and absence of commercial access; remove one-shot configuration; keep chat disabled. Secrets must be securely supplied, never logged or committed. Stop on partial or uncertain results; reconcile before retry. No destructive rollback, ledger reset or privilege changes in commercial DB.

## R14-02: economic integrity

Server-enforced fixed reservation of 6385 microUSD (24000 input tokens * padded 0.25 microUSD + 350 output tokens * padded 1.10 microUSD), ten reservations per UTC day, and maximum 100000 microUSD policy. The effective reservation cap is 63850 microUSD/day, below the ratified envelope. This is a conservative estimate, not the provider invoice. No user-selected amount or date reaches the database function. Runtime has no direct ledger SELECT, INSERT, UPDATE, DELETE or TRUNCATE. Schema owner and runtime are separate. The function uses a fixed search path, fully qualified table and server clock. Runtime commits before requesting provider; uncertain outcomes retain reservations. This does not prevent an actor with stolen provider credentials from bypassing the application or privileged administrators from modifying data. Provider-side limits and protection of credentials remain necessary.

R15 requires the exact configured policy (100000,10) and the expected database/principal identity (multi_budget/multi_runtime). Existing R08/R14 historical suites assume the earlier table and adjustable limits, so they remain historical evidence, not compatible tests for the new contract. R15 tests replace those focal assumptions; no claim of whole-product regression is made.

No real database changes or Railway deployment in R15. New lab tests use disposable PostgreSQL only and no paid inference. Seek AO-01 review of the implementation and proposed procedure; real provisioning remains HOLD until a supported method and noninterference are proven.
