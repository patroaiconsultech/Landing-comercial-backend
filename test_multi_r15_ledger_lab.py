"""Disposable R15 CI only; no Railway connections or provider calls."""
import os
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import psycopg
from psycopg import errors
import multi_runtime as m

ADMIN="postgresql://lab_admin:lab-only@127.0.0.1:5432/postgres"
OWNER="postgresql://lab_admin:lab-only@127.0.0.1:5432/multi_budget"
RUNTIME="postgresql://multi_runtime:synthetic-only@127.0.0.1:5432/multi_budget"

def setUpModule():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("RAILWAY_ENVIRONMENT_ID"):
        raise RuntimeError("Disposable CI only")
    if os.getenv("MULTI_R19_TLS_LAB_CA"):
        ca = Path(os.environ["MULTI_R19_TLS_LAB_CA"]).resolve(strict=True)
        fixture_ca = patch.object(m.certifi, "where", return_value=str(ca))
        fixture_ca.start()
        unittest.addModuleCleanup(fixture_ca.stop)
    with psycopg.connect(ADMIN,autocommit=True) as c:
        assert c.execute("SHOW server_version_num").fetchone()[0]=="180006"
        c.execute("CREATE ROLE multi_runtime LOGIN PASSWORD 'synthetic-only' NOSUPERUSER NOCREATEROLE NOCREATEDB NOREPLICATION NOBYPASSRLS")
        c.execute("CREATE DATABASE multi_budget")
        c.execute("CREATE DATABASE commercial_lab")
        for db in ("multi_budget","commercial_lab","postgres","template1"):
            c.execute("REVOKE CONNECT, TEMPORARY ON DATABASE "+db+" FROM PUBLIC")
        c.execute("GRANT CONNECT ON DATABASE multi_budget TO multi_runtime")
    with psycopg.connect(OWNER,autocommit=True) as c:
        c.execute(Path("multi_r15_ledger.sql").read_text())
        c.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        c.execute("GRANT USAGE ON SCHEMA multi_ledger TO multi_runtime")
        c.execute("GRANT EXECUTE ON FUNCTION multi_ledger.reserve_one() TO multi_runtime")

class LedgerIntegrity(unittest.TestCase):
    def setUp(self):
        self.cfg=m.Config("synthetic",RUNTIME,"gpt-6-luna",100000,10)
        with psycopg.connect(OWNER) as c:
            c.execute("TRUNCATE multi_ledger.daily_budget")
    def rows(self):
        with psycopg.connect(OWNER) as c:
            return c.execute("SELECT reserved_micro_usd,request_count FROM multi_ledger.daily_budget").fetchall()
    def test_identity(self):
        self.assertTrue(m.ready(self.cfg))
        with psycopg.connect(RUNTIME) as c:
            self.assertEqual(c.execute("SELECT current_database(),current_user").fetchone(),("multi_budget","multi_runtime"))
            self.assertEqual(c.execute("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user").fetchone(),(False,)*5)
    def test_r19_verified_tls(self):
        with m.connection(self.cfg) as c:
            self.assertTrue(c.pgconn.ssl_in_use)
            self.assertEqual(c.info.parameter_status("server_version").split(".")[0], "18")

    def test_r19_untrusted_ca_fail_closed(self):
        with patch.object(m.certifi, "where", return_value="/nonexistent-r19-ca.pem"), patch.object(m,"urlopen") as provider:
            self.assertFalse(m.ready(self.cfg))
            with self.assertRaises(m.Unavailable):
                m.respond(self.cfg,"lab","lab",[])
            provider.assert_not_called()
        self.assertEqual(self.rows(),[])

    def test_fixed_amount(self):
        m.reserve(self.cfg,1)
        m.reserve(self.cfg,6385)
        self.assertEqual(self.rows(),[(12770,2)])
        with self.assertRaises(m.Exhausted):
            m.reserve(self.cfg,6386)
        self.assertEqual(self.rows(),[(12770,2)])
    def test_concurrent_cap(self):
        def attempt(_):
            try:
                m.reserve(self.cfg,1)
                return True
            except m.Exhausted:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(20))),10)
        self.assertEqual(self.rows(),[(63850,10)])
    def test_no_direct_ledger_access(self):
        for stmt in ("SELECT * FROM multi_ledger.daily_budget","UPDATE multi_ledger.daily_budget SET request_count=0,reserved_micro_usd=0","DELETE FROM multi_ledger.daily_budget","TRUNCATE multi_ledger.daily_budget","INSERT INTO multi_ledger.daily_budget VALUES (CURRENT_DATE,0,0)","DROP TABLE multi_ledger.daily_budget","CREATE TABLE multi_ledger.x(id int)","CREATE TEMP TABLE x(id int)"):
            with self.subTest(stmt=stmt), psycopg.connect(RUNTIME) as c:
                with self.assertRaises(errors.InsufficientPrivilege):
                    c.execute(stmt)
                c.rollback()
    def test_no_commercial_connection(self):
        for db in ("commercial_lab","postgres","template1"):
            with self.subTest(db=db),self.assertRaises(psycopg.OperationalError):
                psycopg.connect(RUNTIME.rsplit("/",1)[0]+"/"+db,connect_timeout=3)
    def test_no_provider_after_cap(self):
        for _ in range(10):
            m.reserve(self.cfg,1)
        with patch.object(m,"urlopen") as provider:
            with self.assertRaises(m.Exhausted):
                m.respond(self.cfg,"lab","lab",[])
            provider.assert_not_called()
    def test_unknown_retains_reservation(self):
        with patch.object(m,"urlopen",side_effect=TimeoutError) as provider:
            with self.assertRaises(m.Unavailable):
                m.respond(self.cfg,"lab","lab",[])
            self.assertEqual(provider.call_count,1)
        self.assertEqual(self.rows(),[(6385,1)])
    def test_wrong_db_principal_and_policy(self):
        wrong=m.Config("synthetic",OWNER,"gpt-6-luna",100000,10)
        self.assertFalse(m.ready(wrong))
        with self.assertRaises(m.Unavailable):
            m.reserve(wrong,1)
        self.assertEqual(self.rows(),[])
        wrong=m.Config("synthetic",RUNTIME,"gpt-6-luna",100000,11)
        with self.assertRaises(m.Exhausted):
            m.reserve(wrong,1)
        self.assertEqual(self.rows(),[])

if __name__=="__main__":
    unittest.main()
