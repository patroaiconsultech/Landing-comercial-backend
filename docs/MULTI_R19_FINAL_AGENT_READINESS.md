# MULTI — R19 FINAL AGENT READINESS | DG00 handoff to AO-01

Decision requested: GO_PREPARE_R19_OPERATIONAL_LEDGER or HOLD with a specific finding. This is DG00 evidence, not an independent opinion.

## Immutable baselines
- R15 application candidate: 419f0fb81622cedebab16e9e0aa565a9bb90019b.
- R18 qualification report: eb93a1dd25714c401ca8926b0382c0b009dd201f.
- R18.2 Railway STAGING source: R08 8aa70a4ef5e5dd4a243705eca31d4146fe4a72b2. Deployment SUCCESS; application startup complete.
- R18.2 physical transport proof: nine preflight checks plus terminal marker, recorded in deployment logs:
```
R18_2 PASS STAGING
R18_2 PASS DISABLED
R18_2 PASS LAB
R18_2 PASS CERTIFI_CA
R18_2 PASS DNS
R18_2 PASS READ_ONLY
R18_2 PASS IDENTITY
R18_2 PASS ACL
R18_2 PASS_NO_PROVIDER ms=1368
R18_2 PASS TLS_VERIFIED
```
- 1368 ms is elapsed probe time including connection and checks, not a cold-start guarantee.
- R18 and R18.1 had failed before successful R18.2; Certifi trust store resolved the missing default CA file. TLS verify-full was maintained. No provider calls, no operational ledger mutation or activation.

## Required independent ruling
The dedicated Neon project isolates application data. The lab runtime's connection to a separate user-owned synthetic database was physically denied. The runtime has no administrative memberships or direct ledger table privileges. The provider-managed postgres/template1 databases permit login; Neon documents that their PUBLIC CONNECT privilege cannot be revoked by ordinary project owners. Do not represent this as an exact R15 pass. Review whether the narrower isolation criterion is sufficient, including default privileges and system-database resource risk, while preserving the exclusive project and no application data in provider-managed databases.
Official reference: https://neon.com/docs/manage/database-access

## Focal readiness gap
The exact R15 runtime uses psycopg.connect with connect_timeout=3 and statement_timeout=3000, lock_timeout=2000, but does not itself force verify-full or select Certifi. R18.2 tested a separate preflight, not this runtime. A production-equivalent candidate must preserve the approved ledger contract, use verified TLS in its actual runtime connection, qualify the cold/warm latency and timeouts, and prove fail-closed behavior without real provider calls. Do not simply promote the temporary R08 preflight or lab DSN.

## Sequential release gates
1. AO-01 ratifies the specific provider exception and readiness scope, or provides the concrete remediation.
2. Only after approval, provision the fresh dedicated staging branch (no synthetic ledger rows), restricted runtime, audited grants and credential; verify effective privileges, TLS and storage identity.
3. Prepare and qualify the focal R15 runtime transport compatibility; run existing ledger regression plus app-level synthetic provider tests. No commercial changes.
4. Stage R19 candidate with MULTI disabled, preserve rollback and remove temporary lab dependency from operational deployment. Verify exact commit, readiness and no provider calls.
5. Separate explicit authorization for limited supervised real conversation; separate release decision for public activation. No production release implied by this report.

HOLD_OPERATIONAL_PROVISIONING | HOLD_PAID_INFERENCE | HOLD_PUBLIC_ACTIVATION pending independent decision and subsequent explicit gates.
