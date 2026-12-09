"""MULTI isolated contract tests; provider mocked, no paid calls."""
import os
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import app as application

class TestMulti(unittest.TestCase):
    def setUp(self):
        application._by_client.clear()
        application._global_used = 0
        self.env = patch.dict(os.environ, {"CHAT_ENABLED":"true","MULTIPLICA_CHAT_ENABLED":"true","OPENAI_API_KEY":"synthetic-test-key","CHAT_DAILY_LIMIT":"50"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(application.app)
        self.url = "/v1/public/multiplica/chat"
    def ask(self, **kw):
        return self.client.post(self.url, json={"message":"What is Multiplica?","consent":True,**kw})
    def test_disabled_independent(self):
        with patch.dict(os.environ, {"MULTIPLICA_CHAT_ENABLED":"false"}), patch.object(application,"call_provider") as provider:
            self.assertFalse(self.client.get(self.url+"/status").json()["available"])
            self.assertTrue(self.client.get("/v1/public/chat/status").json()["available"])
            self.assertEqual(self.ask().status_code,503)
            provider.assert_not_called()
    def test_languages_and_prompt(self):
        for language, expected in [("pt","português do Brasil"),("en","English")]:
            with patch.object(application,"call_provider",return_value="fixture") as provider:
                self.assertEqual(self.ask(language=language).json(),{"reply":"fixture","source":"ai"})
                instructions=provider.call_args.kwargs["instructions"]
                self.assertIn("Gerente Virtual",instructions)
                self.assertIn("pre-MVP",instructions)
                self.assertIn(expected,instructions)
    def test_consent(self):
        with patch.object(application,"call_provider") as provider:
            self.assertEqual(self.ask(consent=False).status_code,400)
            provider.assert_not_called()
    def test_invalid_input(self):
        with patch.object(application,"call_provider") as provider:
            self.assertEqual(self.ask(language="fr").status_code,422)
            self.assertEqual(self.ask(message="x"*1201).status_code,422)
            provider.assert_not_called()
    def test_shared_budget(self):
        with patch.dict(os.environ,{"CHAT_DAILY_LIMIT":"1"}), patch.object(application,"call_provider",return_value="fixture") as provider:
            self.assertEqual(self.ask().status_code,200)
            self.assertEqual(self.client.post("/v1/public/chat",json={"message":"PatroAI","consent":True}).status_code,429)
            self.assertEqual(provider.call_count,1)
    def test_provider_unavailable(self):
        with patch.object(application,"call_provider",side_effect=RuntimeError("private fixture")):
            r=self.ask()
            self.assertEqual(r.status_code,502)
            self.assertNotIn("private fixture",r.text)
    def test_commercial_prompt_unchanged(self):
        with patch.object(application,"call_provider",return_value="fixture") as provider:
            self.assertEqual(self.client.post("/v1/public/chat",json={"message":"PatroAI","consent":True}).status_code,200)
            self.assertNotIn("instructions",provider.call_args.kwargs)
