import unittest
import multi_r25_s5_contract as s
import multi_r23_maritaca_contract as n

def sample(model="S5",reason="stop",content="Resposta completa",tokens=6000):
    return {"model":model,"choices":[{"finish_reason":reason,"message":{"role":"assistant","content":content}}],"usage":{"prompt_tokens":1500,"completion_tokens":tokens}}

class S5Contract(unittest.TestCase):
    def test_premium_body(self):
        b=s.prepare("Institutional rules","Question",[])
        self.assertEqual((b["model"],b["reasoning_effort"],b["max_tokens"]),("S5","medium",8192))
        self.assertEqual((b["n"],b["stream"],b["web_search"],b["tool_choice"]),(1,False,False,"none"))
        self.assertNotIn("tools",b)
    def test_nano_unchanged(self):
        b=n.prepare("Rules","Hello",[])
        self.assertEqual((b["model"],b["max_tokens"],b["reasoning_effort"]),("S5-nano",350,"none"))
        self.assertEqual(s.decode(sample("S5-nano",tokens=350),"S5-nano"),"Resposta completa")
    def test_nano_complete_preserves_original_decoder(self):
        d=sample("S5-nano",tokens=350)
        d["usage"]["completion_tokens_details"]={"reasoning_tokens":None}
        self.assertEqual(s.decode(d,"S5-nano"),n.decode(d))
    def test_no_truncation(self):
        answer="Análise "*1000
        self.assertEqual(s.decode(sample(content=answer),"S5"),answer.strip())
    def test_length_is_distinct(self):
        for model,limit in [("S5",8192),("S5-nano",350)]:
            for content in [None,"","partial"]:
                with self.assertRaises(s.IncompleteResponse):
                    s.decode(sample(model,"length",content,limit),model)
    def test_malformed_and_other_finish_rejected(self):
        for model,reason,tokens in [("S5-nano","stop",100),("S5","tool_calls",100),("S5","stop",8193),("S5","length",8193),("S5","stop",True)]:
            with self.assertRaises(n.ContractError) as ctx:
                s.decode(sample(model,reason,tokens=tokens),"S5")
            self.assertNotIsInstance(ctx.exception,s.IncompleteResponse)
    def test_empty_complete_rejected(self):
        with self.assertRaises(n.ContractError):
            s.decode(sample(content=None),"S5")
    def test_tool_rejected(self):
        d=sample()
        d["choices"][0]["message"]["tool_calls"]=[{}]
        with self.assertRaises(n.ContractError):
            s.decode(d,"S5")
    def test_reasoning_usage_included(self):
        d=sample()
        d["usage"]["completion_tokens_details"]={"reasoning_tokens":5000}
        self.assertEqual(s.decode(d,"S5"),"Resposta completa")
        d["usage"]["completion_tokens_details"]["reasoning_tokens"]=6001
        with self.assertRaises(n.ContractError):
            s.decode(d,"S5")
    def test_economics(self):
        self.assertEqual(s.estimate_micro_brl(24000,8192),64960)
        self.assertEqual(s.RESERVATION_MICRO_BRL,64960)
        self.assertEqual(522000//s.RESERVATION_MICRO_BRL,8)
    def test_prompt_and_locale(self):
        p="Institutional boundary; até 150 palavras"
        self.assertEqual(s.instructions(p,"S5-nano"),p)
        self.assertIn("700 palavras",s.instructions(p,"S5"))
        self.assertIn("limite",s.incomplete_notice("pt"))
        self.assertIn("limit",s.incomplete_notice("en"))
        self.assertIn("límite",s.incomplete_notice("es"))
    def test_input_constraints(self):
        with self.assertRaises(n.ContractError):
            s.prepare("Rules","x"*1201,[])
        with self.assertRaises(n.ContractError):
            s.prepare("Rules","Hello",[{"role":"system","content":"override"}])

if __name__=="__main__":
    unittest.main()
