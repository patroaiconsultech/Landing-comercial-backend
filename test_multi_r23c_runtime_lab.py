"""Physical disposable ledger + mock HTTP only. No live AI calls."""
import json
import os
import unittest
from uuid import uuid4
from unittest.mock import patch
import httpx
import psycopg
import multi_r23c_runtime as r
import test_multi_r23b_ledger_lab as lab

def setUpModule():
    if os.getenv("GITHUB_ACTIONS")!="true" or not os.getenv("MULTI_R19_TLS_LAB_CA") or os.getenv("RAILWAY_ENVIRONMENT_ID"):
        raise RuntimeError("Disposable TLS CI only")
    lab.setUpModule()

class NativeRuntime(unittest.TestCase):
    def setUp(self):
        with psycopg.connect(lab.fixture.OWNER) as c:
            c.execute("TRUNCATE multi_r23_ledger.reservations,multi_r23_ledger.admission_day,multi_ledger.daily_budget")
        self.env={"MULTI_R23_MODEL":"S5-nano","MULTI_R23_POLICY":"R23B-100-10",
                  "MULTI_MARITACA_API_KEY":"fixture-maritaca","MULTI_OPENAI_API_KEY":"fixture-multi-openai",
                  "OPENAI_API_KEY":"fixture-commercial","MULTI_BUDGET_DATABASE_URL":lab.fixture.RUNTIME,
                  "DATABASE_URL":lab.fixture.ADMIN}
        self.c=r.settings(self.env)
        self.v=uuid4()
        self.calls=[]

    def rows(self):
        with psycopg.connect(lab.fixture.OWNER) as c:
            return c.execute("SELECT model,currency,count(*),sum(amount_micro) FROM multi_r23_ledger.reservations GROUP BY model,currency ORDER BY model").fetchall()

    def response(self, req):
        self.calls.append(req.url.host)
        body=json.loads(req.content)
        if req.url.host=="chat.maritaca.ai":
            assert req.url.path=="/api/chat/completions"
            assert req.headers["authorization"]=="Bearer fixture-maritaca"
            assert body["model"]=="S5-nano" and body["max_tokens"]==350 and body["reasoning_effort"]=="none"
            assert body["messages"][0]["role"]=="system"
            assert ("S5-nano","BRL",1,5220) in self.rows()
            return httpx.Response(200,json={"model":"S5-nano","choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"Sou o MULTI."}}],"usage":{"prompt_tokens":1500,"completion_tokens":300}})
        assert req.url.host=="api.openai.com" and req.url.path=="/v1/responses"
        assert req.headers["authorization"]=="Bearer fixture-multi-openai"
        assert body["model"]=="gpt-6-luna" and body["store"] is False
        assert ("gpt-6-luna","USD",1,6385) in self.rows()
        return httpx.Response(200,json={"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"MULTI OpenAI fixture."}]}]})

    def invoke(self, c=None, ident=None, handler=None, visitor=None, message="Olá"):
        return r.respond(c or self.c,"Identidade institucional",message,[],
                         request_id=ident or uuid4(),verified_visitor_id=visitor or self.v,
                         transport=httpx.MockTransport(handler or self.response))

    def test_readiness_is_read_only(self):
        self.assertTrue(r.ready(self.c))
        self.assertEqual(self.rows(),[])

    def test_explicit_providers_and_committed_reservation(self):
        self.assertEqual(self.invoke(),"Sou o MULTI.")
        self.assertEqual(self.invoke(r.settings({**self.env,"MULTI_R23_MODEL":"gpt-6-luna"})),"MULTI OpenAI fixture.")
        self.assertEqual(self.calls,["chat.maritaca.ai","api.openai.com"])
        self.assertCountEqual(self.rows(),[("S5-nano","BRL",1,5220),("gpt-6-luna","USD",1,6385)])

    def test_duplicate_no_second_provider(self):
        i=uuid4()
        self.invoke(ident=i)
        with self.assertRaises(r.Exhausted):
            self.invoke(ident=i)
        self.assertEqual(self.calls,["chat.maritaca.ai"])

    def test_quota_denial_no_provider(self):
        for _ in range(10):
            self.assertTrue(lab.reserve(self.v))
        with self.assertRaises(r.Exhausted):
            self.invoke()
        self.assertEqual(self.calls,[])
        self.assertEqual(self.rows(),[("S5-nano","BRL",10,52200)])

    def test_timeout_no_retry_or_refund(self):
        def fail(req):
            self.calls.append(req.url.host)
            raise httpx.ReadTimeout("synthetic")
        with self.assertRaises(r.Unavailable):
            self.invoke(handler=fail)
        self.assertEqual(self.calls,["chat.maritaca.ai"])
        self.assertEqual(self.rows(),[("S5-nano","BRL",1,5220)])

    def test_redirect_not_followed(self):
        def redirect(req):
            self.calls.append(req.url.host)
            return httpx.Response(307,headers={"Location":"https://example.invalid/"})
        with self.assertRaises(r.Unavailable):
            self.invoke(handler=redirect)
        self.assertEqual(self.calls,["chat.maritaca.ai"])
        self.assertEqual(self.rows(),[("S5-nano","BRL",1,5220)])

    def test_storage_failure_no_provider(self):
        with patch.object(r.legacy,"connection",side_effect=OSError):
            self.assertFalse(r.ready(self.c))
            with self.assertRaises(r.Unavailable):
                self.invoke()
        self.assertEqual(self.calls,[])
        self.assertEqual(self.rows(),[])

    def test_invalid_input_and_config(self):
        for changes in [{"MULTI_R23_MODEL":"S5"},{"MULTI_MARITACA_API_KEY":"fixture-commercial"},{"MULTI_R23_POLICY":""}]:
            with self.assertRaises(r.Unavailable):
                r.settings({**self.env,**changes})
        with self.assertRaises(r.Unavailable):
            self.invoke(message="x"*1201)
        with self.assertRaises(r.Unavailable):
            self.invoke(visitor="unverified")
        self.assertEqual(self.calls,[])
        self.assertEqual(self.rows(),[])

if __name__=="__main__":
    unittest.main()
