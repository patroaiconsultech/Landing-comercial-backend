"""Focal S5 timing checks: synthetic HTTP transport only."""
import asyncio
import unittest
from unittest.mock import patch
from uuid import uuid4
import httpx
import multi_r23c_runtime as runtime

class PremiumTiming(unittest.TestCase):
    def setUp(self):
        self.config=runtime.Config("fixture-only","postgresql://fixture.invalid/multi_budget","S5")
        self.endpoint="https://chat.maritaca.ai/api/chat/completions"

    def test_complete_response_within_deadline(self):
        async def reply(request):
            return httpx.Response(200,json={"ok":True})
        result=runtime._send(self.config,self.endpoint,{},httpx.MockTransport(reply))
        self.assertEqual(result,{"ok":True})

    def test_deadline_cancels_slow_response_without_retry(self):
        calls=[]
        async def slow(request):
            calls.append(1)
            await asyncio.sleep(2)
            return httpx.Response(200,json={"ok":True})
        with patch.object(runtime,"S5_PROVIDER_SECONDS",0.15):
            with self.assertRaises(TimeoutError):
                runtime._send(self.config,self.endpoint,{},httpx.MockTransport(slow))
        self.assertEqual(calls,[1])

    def test_slow_admission_does_not_start_provider(self):
        with patch.object(runtime,"reserve") as reserve,patch.object(runtime,"_send") as send,patch.object(runtime,"monotonic",side_effect=[0.0,35.1]):
            with self.assertRaises(runtime.Unavailable):
                runtime.respond(self.config,"Rules","Question",[],request_id=uuid4(),verified_visitor_id=uuid4())
            reserve.assert_called_once()
            send.assert_not_called()
