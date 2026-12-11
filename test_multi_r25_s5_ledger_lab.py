"""Explicitly disposable PostgreSQL + mock provider; never run on Railway."""
import os
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
import httpx
import psycopg
import multi_r23c_runtime as r
import test_multi_r23c_runtime_lab as native
import test_multi_r23b_ledger_lab as lab
from test_multi_r25_s5_contract import sample

def setUpModule():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("RAILWAY_ENVIRONMENT_ID"):
        raise RuntimeError("Disposable TLS CI only")
    native.setUpModule()
    with psycopg.connect(lab.fixture.OWNER,autocommit=True) as c:
        c.execute(Path("multi_r25_s5_ledger_proposal.sql").read_text())

class S5Ledger(unittest.TestCase):
    def setUp(self):
        with psycopg.connect(lab.fixture.OWNER) as c:
            c.execute("TRUNCATE multi_r23_ledger.reservations,multi_r23_ledger.admission_day,multi_ledger.daily_budget")
        self.env={"MULTI_R23_MODEL":"S5","MULTI_R23_POLICY":"R25-S5-100-10",
                  "MULTI_MARITACA_API_KEY":"fixture-only","MULTI_BUDGET_DATABASE_URL":lab.fixture.RUNTIME,
                  "DATABASE_URL":lab.fixture.ADMIN}
        self.c=r.settings(self.env)
        self.visitor=uuid4()
        self.calls=0
    def rows(self):
        with psycopg.connect(lab.fixture.OWNER) as c:
            return c.execute("SELECT model,count(*),sum(amount_micro) FROM multi_r23_ledger.reservations GROUP BY model ORDER BY model").fetchall()
    def invoke(self,reason="stop",request=None):
        def reply(req):
            self.calls+=1
            self.assertEqual(req.url.host,"chat.maritaca.ai")
            self.assertIn(("S5",self.calls,self.calls*64960),self.rows())
            return httpx.Response(200,json=sample(reason=reason,content=None if reason=="length" else "Full analysis"))
        return r.respond(self.c,"Institutional rules","Question",[],request_id=request or uuid4(),
                         verified_visitor_id=self.visitor,transport=httpx.MockTransport(reply))
    def test_s5_committed_and_length(self):
        self.assertTrue(r.ready(self.c))
        self.assertEqual(self.invoke(),"Full analysis")
        with self.assertRaises(r.premium.IncompleteResponse):
            self.invoke("length")
        self.assertEqual(self.calls,2)
        self.assertEqual(self.rows(),[("S5",2,129920)])
    def test_shared_brl_cap(self):
        for _ in range(8):
            self.invoke()
        with self.assertRaises(r.Exhausted):
            self.invoke()
        self.assertFalse(lab.reserve(uuid4(),"S5-nano"))
        self.assertEqual(self.calls,8)
    def test_duplicate_no_retry(self):
        i=uuid4()
        self.invoke(request=i)
        with self.assertRaises(r.Exhausted):
            self.invoke(request=i)
        self.assertEqual(self.calls,1)
    def test_mixed_visitor_limit(self):
        self.invoke()
        for _ in range(9):
            self.assertTrue(lab.reserve(self.visitor))
        with self.assertRaises(r.Exhausted):
            self.invoke()
        self.assertFalse(lab.reserve(self.visitor))
    def test_explicit_policy(self):
        with self.assertRaises(r.Unavailable):
            r.settings({**self.env,"MULTI_R23_POLICY":"R23B-100-10"})

if __name__=="__main__":
    unittest.main()
