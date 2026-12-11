# R23 — MULTI Brazilian Intelligence | PREPARE ONLY

Reference: R19 operational commit 24422107d67f52fe7461049b17c7e31b42e65656; R21 real conversation accepted; R22 public release HOLD. EFATA DG11 reference: docs/qualification/r10/DG11-CEO-STAGING-AB-OPENAI-MARITACA.md, blob a19bcd3e6a38422783b1fd6760222f36a703099f. No live Maritaca integration or credential confirmed in either consulted environment. Shared conceptual contract, not an existing shared runtime.

## Candidate and economic model
S5-nano primary candidate; S5 and GPT-6 Luna remain separately gated choices. No automatic fallback or retry. Standard rates verified 2026-12-11: R$0.10/1M input and R$0.60/1M output. Example 1500 input + 300 output = R$0.00033/request; 3000 = R$0.99/month before taxes or extras. Proposed conservative fixed reserve: 5220 microBRL, using twice published rates, 24000 estimated input token envelope and 350 output token cap. Byte-based input estimate plus framing is NOT a proven token upper bound. Validate actual tokenizer/usage and tariff contract before activation. 100 requests/day at reserve = R$0.522/day, R$15.66/30 days (R$16.182/31 days). Proposed 10/day per authenticated or otherwise approved stable visitor identity; no reliance solely on editable browser identifier. Global count across providers must be atomic; preserve prior USD ledger and distinguish currency ledgers, never mix microUSD and microBRL. Propose transactional shared global/visitor admission and per-model currency reservation, immutable record of tariff version, provider/model and outcome, no refund on uncertain outcome. No migration or writes in this preparation. CEO and AO-01 must approve the new policy.

## API contract
Offline adapter prepares text-only Chat Completions for S5-nano, reasoning none, max_tokens 350, one completion, no tools/web/stream. It validates model, complete textual response and usage; no network transport is included. Official sources:
- https://docs.maritaca.ai/pt/modelos
- https://docs.maritaca.ai/en/precos
- https://docs.maritaca.ai/api/pt/completion
Dedicated MULTI_MARITACA_API_KEY to be configured privately after authorization. Never share commercial or EFATA credentials implicitly. Validate model entitlement, available credits, retention/data processing terms, exact API authentication and response contract before live proof. Brazilian supplier is not proof of Brazilian data residency; BR-SP variants explicitly advertise that distinction. No personal data in qualification.

## Next gates
1. Offline contract tests; verify application/runtime/SQL unchanged.
2. Implement reviewed persistent admission and BRL reservation schema in disposable lab; concurrency, cap, identity, failure, no provider on denial, currency separation, migration/rollback preservation. No live DDL before approval.
3. Review consent copy for actual provider and privacy policy, retain PT/EN UI; qualify PT and EN quality using a separately authorized bounded live test, no tools, no automatic fallback. Spanish backend support not a UI promise. Compare against existing R21 evidence; no redundant OpenAI inference.
4. Finish R22 access, browser, rollback and isolation gates jointly with R23, preserve production and disabled MULTI. No activation by this record.

HOLD_OPERATIONAL_MIGRATION | HOLD_ADDITIONAL_PAID_INFERENCE | HOLD_PUBLIC_ACTIVATION | HOLD_PRODUCTION_CHANGE.
