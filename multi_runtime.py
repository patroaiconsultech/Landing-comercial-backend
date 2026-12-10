"""MULTI-only candidate. No fallback to commercial credentials, no schema bootstrap."""
from dataclasses import dataclass, field
import json
import os
from decimal import Decimal, ROUND_CEILING
from urllib.request import Request, urlopen
import psycopg
import certifi

class Unavailable(RuntimeError):
    pass
class Exhausted(RuntimeError):
    pass

@dataclass(frozen=True)
class Config:
    key: str = field(repr=False)
    dsn: str = field(repr=False)
    model: str
    budget: int
    count: int

def settings(env=None):
    e = os.environ if env is None else env
    key = e.get("MULTI_OPENAI_API_KEY", "").strip()
    dsn = e.get("MULTI_BUDGET_DATABASE_URL", "").strip()
    model = e.get("MULTI_OPENAI_MODEL", "")
    if not key or key == e.get("OPENAI_API_KEY", "").strip():
        raise Unavailable("dedicated key required")
    if not dsn.startswith(("postgresql://", "postgres://")) or dsn == e.get("DATABASE_URL", "").strip():
        raise Unavailable("dedicated database configuration required")
    if model != "gpt-6-luna":
        raise Unavailable("unapproved model")
    try:
        b, n = (e.get("MULTI_DAILY_BUDGET_MICRO_USD", ""), e.get("MULTI_DAILY_REQUEST_LIMIT", ""))
        if not all(s.isascii() and s.isdecimal() and len(s) <= 7 for s in (b,n)):
            raise ValueError()
        b, n = int(b), int(n)
        if (b, n) != (100000, 10):
            raise ValueError()
    except ValueError:
        raise Unavailable("explicit budget required") from None
    return Config(key, dsn, model, b, n)

def payload(config, instructions, message, history):
    return dict(model=config.model, instructions=instructions,
                input=[{"role": h.role, "content": h.content} for h in history] +
                      [{"role":"user", "content":message}],
                max_output_tokens=350, store=False,
                reasoning={"effort":"none"}, service_tier="default")

def reserve_amount(body):
    # Conservative estimate, not invoice reconciliation. UTF-8 bytes + framing
    # allowance; padded rates (microUSD/token) above published standard rates.
    if body.get("model") != "gpt-6-luna" or body.get("max_output_tokens") != 350:
        raise Unavailable("unpriced request")
    size = len(json.dumps(body, ensure_ascii=False).encode("utf-8")) + 8192
    if size > 24000:
        raise Unavailable("input too large for budget envelope")
    return int((Decimal(size)*Decimal("0.25") + Decimal(350)*Decimal("1.10")).to_integral_value(rounding=ROUND_CEILING))

def connection(c):
    return psycopg.connect(c.dsn, sslmode="verify-full",
                           sslrootcert=certifi.where(), connect_timeout=25,
                           options="-c statement_timeout=3000 -c lock_timeout=2000")

def ready(c):
    try:
        with connection(c) as conn:
            row = conn.execute("""
                SELECT current_database() = 'multi_budget',
                       current_user = 'multi_runtime',
                       has_schema_privilege(current_user, 'multi_ledger', 'USAGE'),
                       has_function_privilege(current_user, 'multi_ledger.reserve_one()', 'EXECUTE'),
                       NOT has_schema_privilege(current_user, 'multi_ledger', 'CREATE')
            """).fetchone()
            if row != (True, True, True, True, True):
                return False
        return True
    except Exception:
        return False

def reserve(c, amount):
    if (c.budget, c.count) != (100000, 10) or not 0 < amount <= 6385:
        raise Exhausted("budget exhausted")
    try:
        with connection(c) as conn:
            identity = conn.execute("SELECT current_database(), current_user").fetchone()
            if identity != ("multi_budget", "multi_runtime"):
                raise Unavailable("unexpected storage identity")
            row = conn.execute("SELECT multi_ledger.reserve_one()").fetchone()
        # Durable commit before provider call; no automatic refund.
    except Exception:
        raise Unavailable("budget unavailable") from None
    if row != (True,):
        raise Exhausted("budget exhausted")

def respond(c, instructions, message, history):
    body = payload(c, instructions, message, history)
    reserve(c, reserve_amount(body))
    try:
        req = Request("https://api.openai.com/v1/responses",
                      data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                      headers={"Authorization":"Bearer "+c.key,"Content-Type":"application/json"},
                      method="POST")
        with urlopen(req, timeout=18) as r:
            data = json.loads(r.read(100000))
        if data.get("status") != "completed":
            raise ValueError()
        reply = "\n".join(p["text"] for item in data.get("output",[]) if item.get("type")=="message"
                           for p in item.get("content",[]) if p.get("type")=="output_text" and isinstance(p.get("text"),str)).strip()
        if not reply:
            raise ValueError()
        return reply[:2500]
    except Exception:
        raise Unavailable("provider unavailable") from None
