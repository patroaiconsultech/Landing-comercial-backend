"""Disposable CI qualification of R23B accounting only, no provider."""
import os
import unittest
from pathlib import Path
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import psycopg
from psycopg import errors
import test_multi_r15_ledger_lab as fixture

def setUpModule():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("RAILWAY_ENVIRONMENT_ID"):
        raise RuntimeError("Disposable CI only")
    fixture.setUpModule()
    with psycopg.connect(fixture.OWNER,autocommit=True) as c:
        c.execute(Path("multi_r23b_ledger_lab.sql").read_text())
        # Model the cutover: the legacy entrypoint must be retired before admission.
        c.execute("REVOKE EXECUTE ON FUNCTION multi_ledger.reserve_one() FROM multi_runtime")
        c.execute("GRANT USAGE ON SCHEMA multi_r23_ledger TO multi_runtime")
        c.execute("GRANT EXECUTE ON FUNCTION multi_r23_ledger.reserve(uuid,uuid,text) TO multi_runtime")

def reserve(visitor,model="S5-nano",request=None):
    with psycopg.connect(fixture.RUNTIME) as c:
        return c.execute("SELECT multi_r23_ledger.reserve(%s,%s,%s)",(request or uuid4(),visitor,model)).fetchone()[0]

class EconomicLedger(unittest.TestCase):
    def setUp(self):
        with psycopg.connect(fixture.OWNER) as c:
            c.execute("TRUNCATE multi_r23_ledger.reservations,multi_r23_ledger.admission_day,multi_ledger.daily_budget")

    def rows(self):
        with psycopg.connect(fixture.OWNER) as c:
            return c.execute("SELECT currency,count(*),sum(amount_micro) FROM multi_r23_ledger.reservations GROUP BY currency ORDER BY currency").fetchall()

    def test_currency_separation(self):
        v=uuid4()
        self.assertTrue(reserve(v))
        self.assertTrue(reserve(v,"gpt-6-luna"))
        self.assertEqual(self.rows(),[("BRL",1,5220),("USD",1,6385)])

    def test_visitor_limit_across_models(self):
        v=uuid4()
        with ThreadPoolExecutor(max_workers=8) as pool:
            accepted=list(pool.map(lambda i: reserve(v,"S5-nano" if i%2 else "gpt-6-luna"),range(20)))
        self.assertEqual(sum(accepted),10)
        self.assertFalse(reserve(v))
        self.assertTrue(reserve(uuid4()))

    def test_global_concurrent_cap(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:reserve(uuid4()),range(120)))
        self.assertEqual(sum(results),100)
        self.assertEqual(self.rows(),[("BRL",100,522000)])

    def test_openai_cap_includes_legacy(self):
        with psycopg.connect(fixture.OWNER) as c:
            self.assertTrue(c.execute("SELECT multi_ledger.reserve_one()").fetchone()[0])
        for _ in range(9):
            self.assertTrue(reserve(uuid4(),"gpt-6-luna"))
        self.assertFalse(reserve(uuid4(),"gpt-6-luna"))
        self.assertTrue(reserve(uuid4()))
        with psycopg.connect(fixture.OWNER) as c:
            self.assertEqual(c.execute("SELECT request_count,reserved_micro_usd FROM multi_ledger.daily_budget").fetchall(),[(1,6385)])

    def test_legacy_counts_in_global_cap(self):
        with psycopg.connect(fixture.OWNER) as c:
            self.assertTrue(c.execute("SELECT multi_ledger.reserve_one()").fetchone()[0])
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:reserve(uuid4()),range(105)))
        self.assertEqual(sum(results),99)

    def test_duplicate_request_is_not_admitted_twice(self):
        request,visitor=uuid4(),uuid4()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:reserve(visitor,request=request),range(20)))
        self.assertEqual(sum(results),1)
        self.assertFalse(reserve(uuid4(),"gpt-6-luna",request=request))
        self.assertEqual(self.rows(),[("BRL",1,5220)])

    def test_invalid_model_and_identity(self):
        self.assertFalse(reserve(uuid4(),"S5"))
        self.assertFalse(reserve(None))
        self.assertEqual(self.rows(),[])

    def test_runtime_privilege_separation(self):
        with psycopg.connect(fixture.RUNTIME) as c:
            self.assertFalse(c.execute("SELECT has_table_privilege(current_user,'multi_r23_ledger.reservations','SELECT,INSERT,UPDATE,DELETE,TRUNCATE')").fetchone()[0])
            self.assertFalse(c.execute("SELECT has_schema_privilege(current_user,'multi_r23_ledger','CREATE')").fetchone()[0])
            self.assertFalse(c.execute("SELECT has_function_privilege(current_user,'multi_ledger.reserve_one()','EXECUTE')").fetchone()[0])
            with self.assertRaises(errors.InsufficientPrivilege):
                c.execute("SELECT count(*) FROM multi_r23_ledger.reservations")
            c.rollback()

    def test_transaction_rollback(self):
        v=uuid4()
        with psycopg.connect(fixture.RUNTIME) as c:
            self.assertTrue(c.execute("SELECT multi_r23_ledger.reserve(%s,%s,%s)",(uuid4(),v,"S5-nano")).fetchone()[0])
            c.rollback()
        self.assertEqual(self.rows(),[])
        self.assertTrue(reserve(v))

if __name__=="__main__":
    unittest.main()
