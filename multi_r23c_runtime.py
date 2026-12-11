"""R23C unmounted runtime candidate. No automatic fallback or retry."""
from dataclasses import dataclass, field
from uuid import UUID
from types import SimpleNamespace
import json
import asyncio
from time import monotonic
import ssl
import os
import httpx
import certifi
import multi_runtime as legacy
import multi_r23_maritaca_contract as maritaca
import multi_r25_s5_contract as premium
import logging
_log = logging.getLogger("uvicorn.error.multi")

Unavailable = legacy.Unavailable
Exhausted = legacy.Exhausted

@dataclass(frozen=True)
class Config:
    key: str = field(repr=False)
    dsn: str = field(repr=False)
    model: str

def settings(env=None):
    e = os.environ if env is None else env
    model = e.get("MULTI_R23_MODEL","")
    names = {"S5-nano":"MULTI_MARITACA_API_KEY","S5":"MULTI_MARITACA_API_KEY","gpt-6-luna":"MULTI_OPENAI_API_KEY"}
    if model not in names:
        raise Unavailable("explicit model required")
    name = names[model]
    key = e.get(name,"").strip()
    other = ["OPENAI_API_KEY","MARITACA_API_KEY","PLATFORM_MARITACA_API_KEY"] + [v for v in names.values() if v!=name]
    if not key or any(key==e.get(k,"").strip() for k in other):
        raise Unavailable("dedicated credential required")
    dsn = e.get("MULTI_BUDGET_DATABASE_URL","").strip()
    if not dsn.startswith(("postgresql://","postgres://")) or dsn==e.get("DATABASE_URL","").strip():
        raise Unavailable("dedicated ledger required")
    if e.get("MULTI_R23_POLICY") != (premium.POLICY if model=="S5" else "R23B-100-10"):
        raise Unavailable("explicit economic policy required")
    return Config(key,dsn,model)

def _qualified(conn):
    row = conn.execute("""
        SELECT current_database()='multi_budget', current_user='multi_runtime',
        has_schema_privilege(current_user,'multi_r23_ledger','USAGE'),
        has_function_privilege(current_user,'multi_r23_ledger.reserve(uuid,uuid,text)','EXECUTE'),
        NOT has_function_privilege(current_user,'multi_ledger.reserve_one()','EXECUTE'),
        NOT has_schema_privilege(current_user,'multi_r23_ledger','CREATE'),
        NOT has_table_privilege(current_user,'multi_r23_ledger.reservations','SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
    """).fetchone()
    return row == (True,)*7

def _model_qualified(conn,c):
    if not _qualified(conn):
        return False
    if c.model != "S5":
        return True
    return conn.execute("""SELECT CASE WHEN to_regprocedure(\'multi_r23_ledger.reserve_s5(uuid,uuid,text)\') IS NULL THEN false ELSE has_function_privilege(current_user,\'multi_r23_ledger.reserve_s5(uuid,uuid,text)\',\'EXECUTE\') END""").fetchone() == (True,)

def ready(c):
    try:
        with legacy.connection(c) as conn:
            conn.execute("SET TRANSACTION READ ONLY")
            return bool(conn.pgconn.ssl_in_use and _model_qualified(conn,c))
    except Exception:
        return False

def reserve(c, request_id, verified_visitor_id):
    # IDs MUST come from an independently qualified trusted admission layer.
    if type(request_id) is not UUID or type(verified_visitor_id) is not UUID:
        raise Unavailable("verified admission identity required")
    try:
        with legacy.connection(c) as conn:
            if not conn.pgconn.ssl_in_use or not _model_qualified(conn,c):
                raise Unavailable("ledger cutover incomplete")
            query = ("SELECT multi_r23_ledger.reserve_s5(%s,%s,%s)" if c.model=="S5"
                     else "SELECT multi_r23_ledger.reserve(%s,%s,%s)")
            row = conn.execute(query,(request_id,verified_visitor_id,c.model)).fetchone()
        # Successful exit from connection context commits before network.
    except Exception:
        raise Unavailable("reservation unavailable") from None
    if row != (True,):
        raise Exhausted("admission denied")

def _body(c, instructions, message, history):
    try:
        if c.model == "S5":
            return maritaca.ENDPOINT,premium.prepare(instructions,message,history)
        candidate = maritaca.prepare(instructions,message,history)
        if c.model == "S5-nano":
            return maritaca.ENDPOINT,candidate
        if c.model == "gpt-6-luna":
            body = legacy.payload(c,instructions,message,[SimpleNamespace(**h) for h in history])
            legacy.reserve_amount(body)
            return "https://api.openai.com/v1/responses",body
    except (ValueError,TypeError,Unavailable):
        raise Unavailable("request outside contract") from None
    raise Unavailable("unapproved model")

def _decode(c,data):
    if c.model in ("S5","S5-nano"):
        return premium.decode(data,c.model)
    if data.get("status")!="completed":
        raise ValueError("incomplete response")
    reply="\n".join(p["text"] for item in data.get("output",[]) if item.get("type")=="message"
                   for p in item.get("content",[]) if p.get("type")=="output_text" and isinstance(p.get("text"),str)).strip()
    if not reply:
        raise ValueError("empty response")
    return reply[:2500]

# Premium transport has a total asynchronous I/O deadline, not only
# independent read timeouts. Admission keeps its original database limits.
S5_PROVIDER_SECONDS = 90.0
S5_ADMISSION_SECONDS = 35.0

async def _send_s5(c,endpoint,body,transport=None):
    async with asyncio.timeout(S5_PROVIDER_SECONDS):
        context=ssl.create_default_context(cafile=certifi.where())
        async with httpx.AsyncClient(verify=context,trust_env=False,
                                    follow_redirects=False,
                                    timeout=httpx.Timeout(S5_PROVIDER_SECONDS,connect=5.0),
                                    transport=transport) as client:
            async with client.stream("POST",endpoint,json=body,
                                     headers={"Authorization":"Bearer "+c.key}) as response:
                _log.info("MULTI model=S5 provider_http=%d",response.status_code)
                if response.status_code!=200:
                    raise ValueError("provider status")
                chunks=bytearray()
                async for part in response.aiter_bytes():
                    chunks.extend(part)
                    if len(chunks)>100000:
                        raise ValueError("response too large")
        return json.loads(chunks)

def _send(c,endpoint,body,transport=None):
    if c.model=="S5":
        return asyncio.run(_send_s5(c,endpoint,body,transport))
    # Explicit TLS trust store; no redirects, proxies, or automatic retries.
    context=ssl.create_default_context(cafile=certifi.where())
    with httpx.Client(verify=context,trust_env=False,follow_redirects=False,timeout=18.0,transport=transport) as client:
        with client.stream("POST",endpoint,json=body,headers={"Authorization":("Key " if c.model=="S5-nano" else "Bearer ")+c.key}) as response:
            if c.model in ("S5","S5-nano"):
                _log.info("MULTI model=%s provider_http=%d",c.model,response.status_code)
            if response.status_code!=200:
                raise ValueError("provider status")
            chunks=bytearray()
            for part in response.iter_bytes():
                chunks.extend(part)
                if len(chunks)>100000:
                    raise ValueError("response too large")
    return json.loads(chunks)

def respond(c, instructions, message, history, *, request_id, verified_visitor_id, transport=None):
    # This function is NOT mounted on public HTTP routes in R23C.
    started=monotonic()
    endpoint,body=_body(c,instructions,message,history)
    reserve(c,request_id,verified_visitor_id)
    if c.model=="S5" and monotonic()-started>=S5_ADMISSION_SECONDS:
        _log.warning("MULTI model=S5 admission_deadline_elapsed")
        raise Unavailable("admission deadline elapsed")
    try:
        return _decode(c,_send(c,endpoint,body,transport))
    except premium.IncompleteResponse:
        # A valid length termination is not provider downtime. Reservation remains spent.
        raise
    except Exception:
        # No refund, retry or alternate provider following ambiguous outcome.
        raise Unavailable("provider unavailable") from None
