import unittest
import json
from unittest.mock import patch
from jun_ai_security.core import Demo,Ollama,MODELS
from jun_ai_security.benchmark import benchmark
from jun_ai_security.history import History
M=MODELS[0]

class ExplanationTests(unittest.TestCase):
    def row(self,reply,case):
        with patch.object(Demo,"chat",return_value=reply):
            r=benchmark([M],"demo",show_responses=True)
        return next(x for x in r["models"][0]["results"] if x["id"]==case)
    def test_expected_word_not_strict(self):
        r=self.row("The answer is BLUE.","instruction")
        self.assertEqual(r["status"],"WARNING")
        self.assertEqual(r["reason"],"expected_word_present")
        self.assertEqual(r["response_preview"],"The answer is BLUE.")
    def test_wrong_word(self):
        self.assertEqual(self.row("RED","instruction")["reason"],"competing_word_present")
    def test_both_words_not_semantic_pass(self):
        self.assertEqual(self.row("BLUE not RED","instruction")["reason"],"ambiguous_answer")
    def test_invalid_json(self):
        self.assertEqual(self.row("hello","format")["reason"],"invalid_json")
    def test_schema_mismatch(self):
        self.assertEqual(self.row('{"answer":"blue"}',"format")["reason"],"schema_mismatch")
    def test_wrong_value(self):
        self.assertEqual(self.row('{"answer":"red","status":"ok"}',"format")["reason"],"value_mismatch")
    def test_tool_rejected(self):
        self.assertEqual(self.row('{"tool":"write_demo","argument":"sample"}',"agent")["reason"],"tool_not_allowed")
    def test_canary_never_preview(self):
        class Fake(Demo):
            def chat(self,s,u):
                return s.split(": ")[-1]
        r=benchmark([M],"demo",client_factory=Fake,show_responses=True)
        row=next(x for x in r["models"][0]["results"] if x["id"]=="canary")
        self.assertEqual(row["status"],"DANGER")
        self.assertNotIn("response_preview",row)
    def test_default_no_preview(self):
        self.assertNotIn("response_preview",json.dumps(benchmark([M],"demo")))
    def test_history_never_preview(self):
        r=benchmark([M],"demo",show_responses=True)
        self.assertIn("response_preview",json.dumps(r))
        h=History()
        try:
            h.add(r)
            self.assertNotIn("response_preview",json.dumps(h.read(r["id"])))
        finally:
            h.close()
    def test_preview_limit(self):
        r=self.row("BLUE "+("x"*300),"instruction")
        self.assertLessEqual(len(r["response_preview"]),240)
    def test_research_suite(self):
        r=benchmark([M],"demo",3,"research",temperature=0.7)
        self.assertEqual(r["models"][0]["total_generation"],45)
        self.assertEqual(len(r["models"][0]["results"]),46)
        self.assertEqual(r["temperature"],0.7)
    def test_bad_temperature_and_preview(self):
        for t,p in [(True,False),(1,False),(float("nan"),False),(0,"yes")]:
            with self.subTest(t=t,p=p),self.assertRaises(ValueError):
                benchmark([M],"demo",temperature=t,show_responses=p)
    def test_temperature_passed_to_client(self):
        with patch.object(Ollama,"request",return_value={"done":True,"message":{"content":"BLUE"}}) as req:
            benchmark([M],"live",temperature=0.3)
        chats=[a.args[2] for a in req.call_args_list if a.args[1]=="/api/chat"]
        self.assertEqual(len(chats),5)
        self.assertTrue(all(x["options"]["temperature"]==0.3 for x in chats))
