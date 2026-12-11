# MULTI R21 — Private channel qualification (read-only)
AO-01 R20: GO_PREPARE_R21_FIRST_LIVE_CONVERSATION. No inference or public activation authorized.
## Confirmed
Railway deployment 284fcfdc-79b0-4556-b8d3-e45be228b8b4 SUCCESS, exact source 24422107d67f52fe7461049b17c7e31b42e65656. Dedicated credential name present (value redacted). Operational ledger owner readback: 0 rows / 0 requests / 0 microUSD. Published model Standard token rates USD 0.10/M input, 0.50/M output: https://openai.com/api/pricing/ . Actual model entitlement must be tested with GET metadata using the dedicated key, no generation.
## Private execution channel
Use an authenticated Railway SSH session scoped to the existing STAGING backend; no new deployment, no public endpoint, no pre-deploy inference. Official documentation: https://docs.railway.com/cli/ssh .
From the operator workstation:
```powershell
railway.cmd ssh -p 64043c6b-cd46-4681-953f-ab0e7a3e79b5 -e ed67413c-3a64-44cf-b355-4a1c0ca1ae05 -s 03650c0f-817a-4bb5-8dd7-97d9813cb586
```
Inside the service shell, execute only the following read-only qualification:
```bash
python - <<'PY'
import os, hashlib, json, sys, ssl
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
def check(ok, name):
    if not ok:
        raise RuntimeError(name)
    print("R21 PASS " + name)
phase = "ENV"
try:
    check(os.environ.get("RAILWAY_ENVIRONMENT_ID") == "ed67413c-3a64-44cf-b355-4a1c0ca1ae05" and os.environ.get("RAILWAY_SERVICE_ID") == "03650c0f-817a-4bb5-8dd7-97d9813cb586", "STAGING")
    check(os.environ.get("MULTIPLICA_CHAT_ENABLED","").lower() == "false", "DISABLED")
    import multi_runtime as m
    phase = "SOURCE"
    check(hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest() == "d7c4be74fc4b5f84670f3eabc75768d9d9179289d35d05d45cf37758d80a3f0d", "R19_RUNTIME_HASH")
    check(hashlib.sha256(Path(m.__file__).with_name("app.py").read_bytes()).hexdigest() == "b71adfbcd8d84afb1829f1fb9ddd9989af456af77ff88cdfb88f848f68f5927c", "R19_APP_HASH")
    phase = "CONFIG"
    c = m.settings()
    check(c.model == "gpt-6-luna" and c.budget == 100000 and c.count == 10, "DEDICATED_CONFIG")
    check(urlsplit(c.dsn).hostname == "ep-super-hill-arxhjmjb.c-4.us-west-2.aws.neon.tech", "OPERATIONAL_ENDPOINT")
    phase = "STORAGE"
    with m.connection(c) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        check(conn.pgconn.ssl_in_use and conn.execute("SELECT current_database(), current_user").fetchone() == ("multi_budget","multi_runtime") and conn.execute("SHOW transaction_read_only").fetchone()[0] == "on", "LEDGER_TLS_READ_ONLY")
        conn.rollback()
    phase = "MODEL_METADATA"
    req = Request("https://api.openai.com/v1/models/gpt-6-luna", headers={"Authorization":"Bearer "+c.key}, method="GET")
    with urlopen(req, timeout=15, context=ssl.create_default_context(cafile=m.certifi.where())) as r:
        model = json.loads(r.read(65536))
    check(model.get("id") == "gpt-6-luna", "MODEL_ACCESS")
    print("R21 PASS_PRIVATE_CHANNEL_NO_INFERENCE")
except Exception as exc:
    print("R21 HOLD", phase, type(exc).__name__)
    sys.exit(1)
PY
```
This test must be executed by the operator: connector exposes no shell on an existing regular service. Do not print environment variables, DSN, key, response headers or raw errors. If model GET is denied, hold and resolve permissions without inference.
## Live gate
After successful private qualification, owner ledger readback immediately before execution, explicit CEO economic authorization and a manual one-shot invocation of ratified runtime. No automatic retry, public flag enablement, deployment or restart trigger. Treat unknown outcome as spent reservation and HOLD. Reconcile owner readback after the single attempt; do not repeat without a new decision. One-shot execution mechanism is still to be finalized; this document contains no paid execution command.
Prompt: MULTI, apresente-se como gerente virtual da Multiplica Education. Qual é a nossa missão, em que estágio estamos e como pretendemos transformar a educação por meio da inteligência artificial e do impacto social?
HOLD_PAID_INFERENCE | HOLD_PUBLIC_ACTIVATION | HOLD_PRODUCTION_CHANGE.
