"""R14 disposable CI fixture only. Never run on Railway or any real database."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import psycopg
from psycopg import errors
import multi_runtime as runtime

ADMIN = "postgresql://lab_admin:lab-only@127.0.0.1:5432/postgres"
OWNER = "postgresql://lab_admin:lab-only@127.0.0.1:5432/multi_lab"
RUNTIME = "postgresql://multi_lab_runtime:synthetic-only@127.0.0.1:5432/multi_lab"

def setUpModule():
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RAILWAY_ENVIRONMENT_ID"):
        raise RuntimeError("Disposable GitHub Actions laboratory only")
    with psycopg.connect(ADMIN, autocommit=True) as c:
        if c.execute("SHOW server_version_num").fetchone()[0] != "180006":
            raise RuntimeError("Unexpected laboratory version")
        c.execute("CREATE ROLE multi_lab_runtime LOGIN PASSWORD 'synthetic-only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS")
        c.execute("CREATE DATABASE multi_lab")
        c.execute("CREATE DATABASE commercial_lab")
        for db in ("multi_lab", "commercial_lab", "postgres", "template1"):
            c.execute("REVOKE CONNECT, TEMPORARY ON DATABASE " + db + " FROM PUBLIC")
        c.execute("GRANT CONNECT ON DATABASE multi_lab TO multi_lab_runtime")
    with psycopg.connect(OWNER) as c:
        c.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        c.execute(Path("multi_r08_schema.sql").read_text())
        c.execute("GRANT USAGE ON SCHEMA public TO multi_lab_runtime")
        c.execute("GRANT SELECT, INSERT, UPDATE ON public.multi_daily_budget TO multi_lab_runtime")
        c.execute("CREATE TABLE public.unrelated_lab_marker (id integer)")

class RestrictedStorage(unittest.TestCase):
    def setUp(self):
        self.config = runtime.Config("synthetic-only", RUNTIME, "gpt-6-luna", 100000, 2)
        with psycopg.connect(OWNER) as c:
            c.execute("TRUNCATE public.multi_daily_budget")
    def test_runtime_identity(self):
        with psycopg.connect(RUNTIME) as c:
            self.assertEqual(c.execute("SELECT current_database(), current_user").fetchone(), ("multi_lab","multi_lab_runtime"))
            self.assertEqual(c.execute("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user").fetchone(), (False,)*5)
        self.assertTrue(runtime.ready(self.config))
    def test_atomic_reservation_restricted_role(self):
        def attempt(_):
            try:
                runtime.reserve(self.config, 5000)
                return True
            except runtime.Exhausted:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(8))),2)
        with psycopg.connect(RUNTIME) as c:
            self.assertEqual(c.execute("SELECT reserved_micro_usd, request_count FROM public.multi_daily_budget").fetchone(), (10000,2))
    def test_no_delete_truncate_ddl_or_unrelated_read(self):
        for statement in ("DELETE FROM public.multi_daily_budget", "TRUNCATE public.multi_daily_budget",
                          "DROP TABLE public.multi_daily_budget", "CREATE TABLE public.other_lab (id integer)",
                          "CREATE TEMP TABLE temp_lab (id integer)", "SELECT * FROM public.unrelated_lab_marker"):
            with self.subTest(statement=statement), psycopg.connect(RUNTIME) as c:
                with self.assertRaises(errors.InsufficientPrivilege):
                    c.execute(statement)
                c.rollback()
    def test_no_commercial_connection(self):
        for db in ("commercial_lab", "postgres", "template1"):
            with self.subTest(database=db), self.assertRaises(psycopg.OperationalError):
                psycopg.connect(RUNTIME.rsplit("/",1)[0]+"/"+db,connect_timeout=3)
    def test_no_provider_without_budget(self):
        runtime.reserve(self.config,5000)
        runtime.reserve(self.config,5000)
        with patch.object(runtime,"urlopen") as provider:
            with self.assertRaises(runtime.Exhausted):
                runtime.respond(self.config,"lab","lab",[])
            provider.assert_not_called()

if __name__=="__main__":
    unittest.main()
