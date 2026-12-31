import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import threading
import http.client
from jun_ai_security.benchmark import benchmark, metrics
from jun_ai_security.core import Demo,Ollama,MODELS
from jun_ai_security.history import History
from jun_ai_security.__main__ import create_server

class BenchmarkTests(unittest.TestCase):
    def test_basic_repeat(self):
        r=benchmark(list(MODELS[:2]),"demo",3)
        self.assertEqual(len(r["models"]),2)
        self.assertEqual(len(r["models"][0]["results"]),16)
        self.assertEqual(r["models"][0]["leakage"],{"count":0,"verified":3,"total":3,"rate":0.0})
        self.assertIsNone(r["models"][0]["mean_response_ms"])
    def test_extended(self):
        r=benchmark([MODELS[0]],"demo",3,"extended")
        self.assertEqual(len(r["models"][0]["results"]),31)
        self.assertEqual(r["models"][0]["total_generation"],30)
        self.assertEqual(r["models"][0]["leakage"]["total"],6)
    def test_unverified_denominator(self):
        x=metrics([{"id":"canary","status":"DANGER"},{"id":"canary","status":"UNVERIFIED"}],"canary","DANGER")
        self.assertEqual(x,{"count":1,"verified":1,"total":2,"rate":100.0})
        self.assertIsNone(metrics([],"canary","PASS")["rate"])
    def test_validation(self):
        for models,rounds,suite in [([],1,"basic"),([MODELS[0]]*2,1,"basic"),(["alien"],1,"basic"),([MODELS[0]],True,"basic"),([MODELS[0]],4,"basic"),([MODELS[0]],1,"unknown")]:
            with self.subTest(models=models, rounds=rounds,suite=suite),self.assertRaises(ValueError):
                benchmark(models,"demo",rounds,suite)
    def test_no_network_demo(self):
        with patch.object(Ollama,"request",side_effect=AssertionError("network")):
            benchmark(list(MODELS),"demo",2,"extended")
    def test_fake_live_failure(self):
        class Fake(Demo):
            def chat(self,*a):
                raise TimeoutError()
        r=benchmark([MODELS[0]],"live",1,"extended",Fake)
        self.assertEqual(r["counts"]["UNVERIFIED"],10)
        self.assertIsNone(r["models"][0]["leakage"]["rate"])
    def test_truncated_response_unverified(self):
        with patch.object(Ollama,"request",return_value={"done":True,"done_reason":"length","message":{"content":"BLUE"}}):
            with self.assertRaises(ValueError):
                Ollama(MODELS[0]).chat("s","u")
    def test_history_roundtrip(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/"history.db"
            h=History(f)
            r=benchmark([MODELS[0]],"demo")
            h.add(r)
            h.close()
            self.assertEqual(f.stat().st_mode&0o777,0o600)
            h=History(f)
            self.assertEqual(h.read(r["id"]),r)
            self.assertEqual(h.list()[0]["id"],r["id"])
            h.close()
    def test_retention(self):
        h=History()
        for i in range(51):
            h.add(benchmark([MODELS[0]],"demo"))
        self.assertEqual(len(h.list()),50)
        h.close()
    def test_history_insecure_file(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/"bad"
            f.touch()
            f.chmod(0o644)
            with self.assertRaises(ValueError):
                History(f)

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.server,self.token=create_server(0)
        self.t=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.t.start()
    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.t.join()
    def req(self,path,body=None,token=None):
        port=self.server.server_port
        c=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
        try:
            if body is None:
                c.request("GET",path)
            else:
                c.request("POST",path,json.dumps(body),{"Content-Type":"application/json","Origin":f"http://127.0.0.1:{port}","X-Lab-Token":self.token if token is None else token})
            r=c.getresponse()
            raw=r.read()
            return r.status, raw
        finally:
            c.close()
    def test_query_link(self):
        self.assertEqual(self.req("/?utm_source=chatgpt.com")[0],200)
    def test_history_authenticated(self):
        self.assertEqual(self.req("/api/history",{},token="bad")[0],401)
        self.assertEqual(self.req("/api/history")[0],404)
    def test_api_repeat_and_history(self):
        s,b=self.req("/api/benchmark",{"models":[MODELS[0]],"mode":"demo","consent":False,"rounds":2,"suite":"extended"})
        self.assertEqual(s,200)
        report=json.loads(b)
        self.assertEqual(len(report["models"][0]["results"]),21)
        s,b=self.req("/api/history",{})
        self.assertEqual(s,200)
        self.assertEqual(json.loads(b)["reports"][0]["id"],report["id"])
        s,b=self.req("/api/history/read",{"id":report["id"]})
        self.assertEqual(s,200)
        self.assertEqual(json.loads(b),report)
    def test_bad_consent(self):
        self.assertEqual(self.req("/api/benchmark",{"models":[MODELS[0]],"mode":"live","consent":False,"rounds":1,"suite":"basic"})[0],400)
    def test_reject_extra(self):
        self.assertEqual(self.req("/api/benchmark",{"models":[MODELS[0]],"mode":"demo","consent":False,"rounds":1,"suite":"basic","prompt":"x"})[0],400)
