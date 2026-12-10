"""MULTI-only candidate. No fallback to commercial credentials, no schema bootstrap."""
from dataclasses import dataclass, field
import json
import os
from decimal import Decimal, ROUND_CEILING
from urllib.request import Request, urlopen
import psycopg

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
        if not 1000 <= b <= 1000000 or not 1 <= n <= 100:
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
    return psycopg.connect(c.dsn, connect_timeout=3,
                           options="-c statement_timeout=3000 -c lock_timeout=2000")

def ready(c):
    try:
        with connection(c) as conn:
            conn.execute("SELECT day, reserved_micro_usd, request_count FROM public.multi_daily_budget LIMIT 0")
        return True
    except Exception:
        return False

def reserve(c, amount):
    if not 0 < amount <= c.budget:
        raise Exhausted("budget exhausted")
    try:
        with connection(c) as conn:
            row = conn.execute("""
                INSERT INTO public.multi_daily_budget AS q(day,reserved_micro_usd,request_count)
                VALUES ((CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date,%s,1)
                ON CONFLICT(day) DO UPDATE SET
                   reserved_micro_usd=q.reserved_micro_usd+EXCLUDED.reserved_micro_usd,
                   request_count=q.request_count+1
                WHERE q.reserved_micro_usd+EXCLUDED.reserved_micro_usd <= %s
                  AND q.request_count < %s
                RETURNING request_count
                """, (amount,c.budget,c.count)).fetchone()
        # Exit commits before provider call. No refunds, including unknown outcomes.
    except Exception:
        raise Unavailable("budget unavailable") from None
    if row is None:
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
