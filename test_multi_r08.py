import json, os, unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
import psycopg
import app
import multi_runtime as m

DSN=os.environ["MULTI_TEST_DSN"]
ENV={"MULTI_OPENAI_API_KEY":"synthetic-test-only","OPENAI_API_KEY":"synthetic-commercial","MULTI_BUDGET_DATABASE_URL":DSN,"DATABASE_URL":"postgresql://separate/placeholder","MULTI_OPENAI_MODEL":"gpt-6-luna","MULTI_DAILY_BUDGET_MICRO_USD":"100000","MULTI_DAILY_REQUEST_LIMIT":"2","MULTIPLICA_CHAT_ENABLED":"true","CHAT_ENABLED":"false"}

class MultiR08(unittest.TestCase):
    def setUp(self):
        self.p=patch.dict(os.environ,ENV,clear=True)
        self.p.start()
        self.addCleanup(self.p.stop)
        with psycopg.connect(DSN) as c:
            c.execute("TRUNCATE public.multi_daily_budget")
    def test_config_isolation(self):
        for field,value in [("MULTI_OPENAI_API_KEY",""),("MULTI_OPENAI_API_KEY",ENV["OPENAI_API_KEY"]),("MULTI_BUDGET_DATABASE_URL",ENV["DATABASE_URL"]),("MULTI_OPENAI_MODEL","unpriced"),("MULTI_DAILY_REQUEST_LIMIT","0"),("MULTI_DAILY_BUDGET_MICRO_USD","")]:
            with self.subTest(field=field,value=value),patch.dict(os.environ,{field:value}):
                self.assertRaises(m.Unavailable,m.settings)
    def test_persistent_count_concurrent(self):
        def attempt(_):
            try:
                m.reserve(m.settings(),5000)
                return True
            except m.Exhausted:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(8))),2)
        with psycopg.connect(DSN) as c:
            self.assertEqual(c.execute("SELECT reserved_micro_usd,request_count FROM public.multi_daily_budget").fetchone(),(10000,2))
        self.assertRaises(m.Exhausted,m.reserve,m.settings(),5000)
    def test_monetary_reservation(self):
        with patch.dict(os.environ,{"MULTI_DAILY_BUDGET_MICRO_USD":"9000","MULTI_DAILY_REQUEST_LIMIT":"100"}):
            m.reserve(m.settings(),5000)
            self.assertRaises(m.Exhausted,m.reserve,m.settings(),5000)
    def test_unknown_not_refunded(self):
        with patch.object(m,"urlopen",side_effect=TimeoutError) as p:
            for _ in range(2):
                self.assertRaises(m.Unavailable,m.respond,m.settings(),"test","test",[])
            self.assertRaises(m.Exhausted,m.respond,m.settings(),"test","test",[])
            self.assertEqual(p.call_count,2)
    def test_provider_isolated(self):
        fake=MagicMock()
        fake.__enter__.return_value.read.return_value=json.dumps({"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"synthetic reply"}]}]}).encode()
        with patch.object(m,"urlopen",return_value=fake) as p:
            self.assertEqual(m.respond(m.settings(),"test","test",[]),"synthetic reply")
            request=p.call_args.args[0]
            self.assertEqual(request.get_header("Authorization"),"Bearer "+ENV["MULTI_OPENAI_API_KEY"])
            self.assertEqual(json.loads(request.data)["model"],"gpt-6-luna")
    def test_api_independent_commercial(self):
        with TestClient(app.app) as c,patch.object(app,"multi_respond",return_value="synthetic") as p,patch.object(app,"call_provider",side_effect=AssertionError("commercial provider used")):
            self.assertEqual(c.get("/v1/public/chat/status").json(),{"available":False})
            self.assertEqual(c.get("/v1/public/multiplica/chat/status").json(),{"available":True})
            self.assertEqual(c.post("/v1/public/multiplica/chat",json={"message":"test","consent":False}).status_code,400)
            self.assertEqual(c.post("/v1/public/multiplica/chat",json={"message":"test","consent":True}).status_code,200)
            self.assertEqual(p.call_count,1)
            with patch.dict(os.environ,{"MULTIPLICA_CHAT_ENABLED":"false","CHAT_ENABLED":"true"}):
                self.assertEqual(c.get("/v1/public/chat/status").json(),{"available":True})
                self.assertEqual(c.get("/v1/public/multiplica/chat/status").json(),{"available":False})
    def test_database_failure_closed(self):
        with patch.object(m,"connection",side_effect=RuntimeError),patch.object(m,"urlopen") as p:
            self.assertRaises(m.Unavailable,m.respond,m.settings(),"test","test",[])
            p.assert_not_called()

if __name__=="__main__":
    unittest.main()
