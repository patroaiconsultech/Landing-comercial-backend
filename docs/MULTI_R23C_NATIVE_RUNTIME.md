# MULTI R23C — Native multimodel runtime | LAB candidate

Baseline R23B 93d984ba9a3e567a040f275778ad2caf7c2262c2 (18/18 CI). R19 operational deployment and R22 frontend unchanged. This candidate is an unmounted service module, not a public endpoint.

Explicit server-selected model (S5-nano or gpt-6-luna), separate provider credentials, dedicated storage, fixed tariff policy. TLS-verified PostgreSQL connection through the existing R19 connection helper. Runtime refuses admission unless legacy reserve permission has been retired and new ledger privileges match the contract. The caller supplies trusted request and verified visitor UUIDs; UUID type checks do not establish authentication. The reserve transaction commits before the provider call. Duplicate admission is denied, no fallback or retries, no refund after uncertain provider outcome. HTTP transport uses fixed endpoints, TLS verification, no redirects, no environment proxy and bounded response size. Transport timeout is per operation, not an absolute wall-clock deadline.

Official Maritaca references: https://docs.maritaca.ai/pt/modelos ; https://docs.maritaca.ai/api/pt/completion ; https://docs.maritaca.ai/api/pt/list-models . S5-nano alias and chat endpoint documented; actual account entitlement, parameters and usage format not tested live. OpenAI response parsing follows R19; effective provider model receipt, usage reconciliation and hard invoice cap are not established. Economic reserve is a conservative estimate, not proven token upper bound.

R23C CI uses physical disposable TLS PostgreSQL and mock HTTP; no actual provider calls. A later focal gate must establish trusted visitor identity, HTTP mounting/consent, irreversible cutover accounting and rollback preservation, metadata access and available credit, paid PT/EN quality proof, privacy/retention and browser behavior. Keep public MULTI disabled. No live DDL, deployment or inference authorized by this artifact.

HOLD_OPERATIONAL_MIGRATION | HOLD_PUBLIC_ACTIVATION | HOLD_ADDITIONAL_PAID_INFERENCE | HOLD_PRODUCTION_CHANGE.
