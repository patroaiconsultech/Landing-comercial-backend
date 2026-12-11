"""Private HTTP pilot in disposable TLS CI, mock provider only."""
import os,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import httpx,psycopg
import app as webapp
import multi_r23c_runtime as runtime
import test_multi_r23b_ledger_lab as lab
import test_multi_r23c_runtime_lab as native
# Reuse the original eight regression tests under the same module fixture.
class NativeRuntime(native.NativeRuntime):
    pass
PATH="/v1/public/multiplica/chat"
CODE="fixture-private-pilot-code-32-chars-only"
def setUpModule():
    native.setUpModule()
class Pilot(unittest.TestCase):
    def setUp(self):
        with psycopg.connect(lab.fixture.OWNER) as c:
            c.execute("TRUNCATE multi_r23_ledger.reservations,multi_r23_ledger.admission_day,multi_ledger.daily_budget")
        self.enterContext(patch.dict(os.environ,{"RAILWAY_ENVIRONMENT_ID":"ed67413c-3a64-44cf-b355-4a1c0ca1ae05","RAILWAY_SERVICE_ID":"03650c0f-817a-4bb5-8dd7-97d9813cb586","MULTIPLICA_CHAT_ENABLED":"false","MULTI_R23_PILOT_ENABLED":"true","MULTI_R23_PILOT_ACCESS_CODE":CODE,"MULTI_R23_MODEL":"S5-nano","MULTI_R23_POLICY":"R23B-100-10","MULTI_MARITACA_API_KEY":"fixture-key","MULTI_BUDGET_DATABASE_URL":lab.fixture.RUNTIME,"DATABASE_URL":lab.fixture.ADMIN,"OPENAI_API_KEY":"fixture-commercial"}))
        self.client=self.enterContext(TestClient(webapp.app))
        self.calls=[]
        original=runtime._send
        def send(c,endpoint,body,transport=None):
            def fixture(req):
                self.calls.append(body)
                assert req.url.host=="chat.maritaca.ai"
                assert req.headers["authorization"]=="Key fixture-key"
                assert self.count()==len(self.calls)
                return httpx.Response(200,json={"model":"S5-nano","choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"MULTI fixture"}}],"usage":{"prompt_tokens":1500,"completion_tokens":300}})
            return original(c,endpoint,body,httpx.MockTransport(fixture))
        self.enterContext(patch.object(runtime,"_send",side_effect=send))
    def count(self):
        with psycopg.connect(lab.fixture.OWNER) as c:
            return c.execute("SELECT count(*) FROM multi_r23_ledger.reservations").fetchone()[0]
    def post(self,code=CODE,**kw):
        body={"message":"Olá","history":[],"language":"pt","consent":True}
        body.update(kw)
        return self.client.post(PATH,json=body,headers={"X-Multi-Pilot-Code":code})
    def test_access(self):
        self.assertEqual(self.client.get(PATH+"/status").json(),{"available":False})
        self.assertEqual(self.post("wrong").status_code,403)
        self.assertEqual(self.client.get(PATH+"/status",headers={"X-Multi-Pilot-Code":CODE}).json(),{"available":True})
        self.assertEqual(self.count(),0)
    def test_consent(self):
        self.assertEqual(self.post(consent=False).status_code,400)
        self.assertEqual(self.count(),0)
    def test_disabled(self):
        for change in [{"RAILWAY_ENVIRONMENT_ID":"production"},{"MULTI_R23_PILOT_ENABLED":"false"},{"MULTIPLICA_CHAT_ENABLED":"true"}]:
            with patch.dict(os.environ,change):
                self.assertEqual(self.post().status_code,503)
        self.assertEqual(self.count(),0)
    def test_dialogue(self):
        self.assertEqual(self.post().json(),{"reply":"MULTI fixture","source":"ai"})
        h=[{"role":"user","content":"Olá"},{"role":"assistant","content":"MULTI fixture"}]
        self.assertEqual(self.post(language="en",message="What is the mission?",history=h).status_code,200)
        self.assertIn("português do Brasil",self.calls[0]["messages"][0]["content"])
        self.assertIn("English",self.calls[1]["messages"][0]["content"])
        self.assertEqual(self.calls[1]["messages"][1:3],h)
        self.assertEqual(self.count(),2)
    def test_existing_limit(self):
        for _ in range(10):
            self.assertEqual(self.post().status_code,200)
        self.assertEqual(self.post().status_code,429)
        self.assertEqual(len(self.calls),10)
        self.assertEqual(self.count(),10)
if __name__=="__main__":
    unittest.main()
