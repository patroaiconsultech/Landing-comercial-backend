"""R20: application-level synthetic conversation, disposable CI database only."""
import json
import os
import unittest
from unittest.mock import patch, MagicMock
import psycopg
from fastapi.testclient import TestClient
import test_multi_r15_ledger_lab as fixture
import multi_runtime as runtime
import app as webapp

PATH = "/v1/public/multiplica/chat"
ENV = {
    "MULTIPLICA_CHAT_ENABLED": "true",
    "MULTI_OPENAI_API_KEY": "synthetic-multi",
    "MULTI_BUDGET_DATABASE_URL": fixture.RUNTIME,
    "MULTI_OPENAI_MODEL": "gpt-6-luna",
    "MULTI_DAILY_BUDGET_MICRO_USD": "100000",
    "MULTI_DAILY_REQUEST_LIMIT": "10",
    "OPENAI_API_KEY": "synthetic-commercial",
    "DATABASE_URL": fixture.ADMIN,
}
def setUpModule():
    if not os.environ.get("MULTI_R19_TLS_LAB_CA"):
        raise RuntimeError("TLS fixture required")
    fixture.setUpModule()

class FunctionalConversation(unittest.TestCase):
    def setUp(self):
        with psycopg.connect(fixture.OWNER) as c:
            c.execute("TRUNCATE multi_ledger.daily_budget")
        self.enterContext(patch.dict(os.environ, ENV))
        self.commercial = self.enterContext(patch.object(webapp, "urlopen", side_effect=AssertionError("commercial provider prohibited")))
        self.provider = self.enterContext(patch.object(runtime, "urlopen", side_effect=self.synthetic))
        self.client = self.enterContext(TestClient(webapp.app))
        self.observed = []

    def tearDown(self):
        self.commercial.assert_not_called()

    def rows(self):
        with psycopg.connect(fixture.OWNER) as c:
            return c.execute("SELECT reserved_micro_usd,request_count FROM multi_ledger.daily_budget").fetchall()

    def synthetic(self, req, timeout):
        body = json.loads(req.data)
        assert req.full_url == "https://api.openai.com/v1/responses"
        assert req.get_header("Authorization") == "Bearer synthetic-multi"
        assert body["model"] == "gpt-6-luna"
        assert body["store"] is False and body["max_output_tokens"] == 350
        self.observed.append((body, self.rows()))
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "status": "completed", "output": [{"type":"message","content":[
                {"type":"output_text","text":"Resposta sintética — MULTI."}]}]
        }).encode()
        return response

    def post(self, **kw):
        body = {"message":"Qual a proposta do Multiplica?", "history":[], "language":"pt", "consent":True}
        body.update(kw)
        return self.client.post(PATH, json=body)

    def test_disabled_and_status(self):
        with patch.dict(os.environ, {"MULTIPLICA_CHAT_ENABLED":"false"}):
            self.assertEqual(self.client.get(PATH+"/status").json(), {"available":False})
            self.assertEqual(self.post().status_code,503)
        self.provider.assert_not_called()
        self.assertEqual(self.rows(),[])

    def test_enabled_readiness_without_reservation(self):
        self.assertEqual(self.client.get(PATH+"/status").json(), {"available":True})
        self.provider.assert_not_called()
        self.assertEqual(self.rows(),[])

    def test_consent_required(self):
        self.assertEqual(self.post(consent=False).status_code,400)
        self.provider.assert_not_called()
        self.assertEqual(self.rows(),[])

    def test_conversation_languages_and_history(self):
        for i,(lang,label) in enumerate([("pt","português do Brasil"),("en","English"),("es","español")],1):
            history=[{"role":"user","content":"Contexto anterior"},{"role":"assistant","content":"Resposta anterior"}]
            reply=self.post(language=lang,history=history)
            self.assertEqual(reply.status_code,200,reply.text)
            self.assertEqual(reply.json(),{"reply":"Resposta sintética — MULTI.","source":"ai"})
            body,committed=self.observed[-1]
            self.assertIn("Responda objetivamente em "+label,body["instructions"])
            self.assertIn("fase conceitual/pre-MVP",body["instructions"])
            self.assertEqual(body["input"][:2],history)
            self.assertEqual(committed,[(6385*i,i)])
        self.assertEqual(self.provider.call_count,3)

    def test_daily_limit_through_http(self):
        for _ in range(10):
            self.assertEqual(self.post().status_code,200)
        self.assertEqual(self.post().status_code,429)
        self.assertEqual(self.provider.call_count,10)
        self.assertEqual(self.rows(),[(63850,10)])

    def test_timeout_retains_reservation(self):
        self.provider.side_effect=TimeoutError("synthetic")
        self.assertEqual(self.post().status_code,503)
        self.assertEqual(self.rows(),[(6385,1)])
        self.provider.assert_called_once()

    def test_unavailable_storage_no_provider(self):
        with patch.object(runtime.certifi,"where",return_value="/nonexistent-r20-ca.pem"):
            self.assertEqual(self.client.get(PATH+"/status").json(),{"available":False})
            self.assertEqual(self.post().status_code,503)
        self.provider.assert_not_called()
        self.assertEqual(self.rows(),[])

if __name__ == "__main__":
    unittest.main()
