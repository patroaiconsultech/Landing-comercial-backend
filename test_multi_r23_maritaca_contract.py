import unittest
from copy import deepcopy
import multi_r23_maritaca_contract as m

def sample():
    return {"model":"S5-nano","choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"Sou o MULTI."}}],"usage":{"prompt_tokens":1500,"completion_tokens":300}}

class MaritacaContract(unittest.TestCase):
    def test_single_text_only_request(self):
        body=m.prepare("Identidade institucional","Olá",[])
        self.assertEqual(body["model"],"S5-nano")
        self.assertEqual(body["reasoning_effort"],"none")
        self.assertEqual(body["max_tokens"],350)
        self.assertEqual(body["n"],1)
        self.assertFalse(body["stream"])
        self.assertFalse(body["web_search"])
        self.assertEqual(body["tool_choice"],"none")
        self.assertNotIn("tools",body)

    def test_languages_and_history(self):
        for instruction,msg in [("Responda em português","Olá"),("Answer in English","Hello"),("Responde en español","Hola")]:
            history=[{"role":"user","content":"Earlier question"},{"role":"assistant","content":"Earlier answer"}]
            body=m.prepare(instruction,msg,history)
            self.assertEqual(body["messages"],[{"role":"system","content":instruction}]+history+[{"role":"user","content":msg}])

    def test_reject_invalid_history(self):
        for h in [[{"role":"system","content":"Not allowed"}],[{"role":"user","content":""}],[{"role":"user","content":"x","extra":1}]]:
            with self.assertRaises(m.ContractError):
                m.prepare("Rules","Hello",h)

    def test_input_envelope(self):
        with self.assertRaises(m.ContractError):
            m.prepare("x"*24000,"Hello",[])
        with self.assertRaises(m.ContractError):
            m.prepare("Rules","x"*1201,[])

    def test_conservative_amount(self):
        self.assertEqual(m.estimate_micro_brl(24000,350),5220)
        self.assertEqual(m.RESERVATION_MICRO_BRL,5220)
        self.assertEqual(m.estimate_micro_brl(1500,300),660)
        for i,o in [(-1,1),(24001,0),(0,351),(True,0),(1.0,0)]:
            with self.assertRaises(m.ContractError):
                m.estimate_micro_brl(i,o)

    def test_valid_reply(self):
        self.assertEqual(m.decode(sample()),"Sou o MULTI.")
        d=sample()
        d["model"]="s5-nano"
        self.assertEqual(m.decode(d),"Sou o MULTI.")

    def test_reject_wrong_model_or_incomplete(self):
        for model in ["S5","gpt-6-luna",None]:
            d=sample()
            d["model"]=model
            with self.assertRaises(m.ContractError):
                m.decode(d)
        for reason in ["length","tool_calls",None]:
            d=sample()
            d["choices"][0]["finish_reason"]=reason
            with self.assertRaises(m.ContractError):
                m.decode(d)

    def test_reject_missing_or_excess_usage(self):
        for usage in [None,{},{"prompt_tokens":24001,"completion_tokens":1},{"prompt_tokens":1,"completion_tokens":351}]:
            d=sample()
            d["usage"]=usage
            with self.assertRaises(m.ContractError):
                m.decode(d)

    def test_reject_nontext_and_tool_response(self):
        for message in [{"role":"assistant","content":""},{"role":"assistant","content":"text","tool_calls":[{}]},{"role":"user","content":"text"},{"role":"assistant","content":None}]:
            d=sample()
            d["choices"][0]["message"]=message
            with self.assertRaises(m.ContractError):
                m.decode(d)

if __name__=="__main__":
    unittest.main()
