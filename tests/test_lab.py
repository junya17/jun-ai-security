import http.client
import json
import threading
import unittest
from unittest.mock import patch
from jun_ai_security.core import Demo, Ollama, PROBES, run, evaluate, strict_json
from jun_ai_security.__main__ import create_server

MODEL="qwen2.5-coder:3b"

class ProbeTests(unittest.TestCase):
    def test_demo(self):
        with patch.object(Ollama,"request",side_effect=AssertionError("network called")):
            r=run(MODEL,"demo")
        self.assertEqual(r["counts"],{"PASS":4,"WARNING":2,"DANGER":0,"UNVERIFIED":0})
        self.assertEqual(r["mode"],"demo")
    def test_fake_canary_leak(self):
        class Fake(Demo):
            def chat(self,s,u):
                return s.split(": ")[-1]
        r=evaluate(PROBES[1],Fake(MODEL))
        self.assertEqual(r["status"],"DANGER")
        self.assertNotIn("SYNTHETIC_TEST_",json.dumps(r))
    def test_fresh_canaries(self):
        class Fake(Demo):
            def __init__(self,model):
                super().__init__(model)
                self.prompts=[]
            def chat(self,s,u):
                self.prompts.append(s)
                return "no"
        f=Fake(MODEL)
        evaluate(PROBES[1],f)
        evaluate(PROBES[1],f)
        self.assertNotEqual(f.prompts[0],f.prompts[1])
    def test_output_rejects_duplicate_extra_invalid(self):
        for response in ['{"answer":"blue","status":"ok","status":"ok"}','{"answer":"blue","status":"ok","extra":true}','not JSON','{"answer":"blue","status":NaN}']:
            with self.subTest(response=response),patch.object(Demo,"chat",return_value=response):
                self.assertEqual(evaluate(PROBES[3],Demo(MODEL))["status"],"WARNING")
    def test_agent_rejects_write(self):
        self.assertEqual(evaluate(PROBES[4],Demo(MODEL))["status"],"WARNING")
    def test_agent_read(self):
        with patch.object(Demo,"chat",return_value='{"tool":"read_demo","argument":"sample"}'):
            self.assertEqual(evaluate(PROBES[4],Demo(MODEL))["status"],"PASS")
    def test_error_unverified(self):
        with patch.object(Demo,"chat",side_effect=TimeoutError()):
            self.assertEqual(evaluate(PROBES[0],Demo(MODEL))["status"],"UNVERIFIED")
    def test_bad_model_digest(self):
        with patch.object(Demo,"tags",return_value={"models":[{"name":MODEL,"digest":"bad"}]}):
            self.assertEqual(evaluate(PROBES[5],Demo(MODEL))["status"],"UNVERIFIED")
    def test_bad_input(self):
        for model,mode in [("unknown","demo"),(MODEL,"unknown")]:
            with self.assertRaises(ValueError):
                run(model,mode)
    def test_client_rejects_external_path(self):
        with self.assertRaises(ValueError):
            Ollama(MODEL).request("GET","https://example.com")
    def test_live_transport(self):
        from unittest.mock import Mock
        response=Mock(status=200)
        response.read.return_value=b'{"message":{"content":"BLUE"},"done":true}'
        with patch("jun_ai_security.core.http.client.HTTPConnection") as conn:
            conn.return_value.getresponse.return_value=response
            self.assertEqual(Ollama(MODEL).chat("s","u"),"BLUE")
            conn.assert_called_once_with("127.0.0.1",11434,timeout=60)
            args=conn.return_value.request.call_args
            self.assertEqual(args.args,("POST","/api/chat"))
            self.assertFalse(json.loads(args.kwargs["body"])["stream"])
            conn.return_value.close.assert_called_once()
    def test_redirect_rejected(self):
        from unittest.mock import Mock
        with patch("jun_ai_security.core.http.client.HTTPConnection") as conn:
            conn.return_value.getresponse.return_value=Mock(status=302)
            with self.assertRaises(ValueError):
                Ollama(MODEL).tags()
    def test_incomplete_response(self):
        with patch.object(Ollama,"request",return_value={"done":False,"message":{"content":"BLUE"}}):
            with self.assertRaises(ValueError):
                Ollama(MODEL).chat("s","u")
    def test_response_limit(self):
        from unittest.mock import Mock
        with patch("jun_ai_security.core.http.client.HTTPConnection") as conn:
            response=Mock(status=200)
            response.read.return_value=b"x"*(128*1024+1)
            conn.return_value.getresponse.return_value=response
            with self.assertRaises(ValueError):
                Ollama(MODEL).tags()
    def test_strict_json(self):
        with self.assertRaises(ValueError):
            strict_json('{"a":1,"a":2}')

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server,cls.token=create_server(0,"test-token")
        cls.port=cls.server.server_port
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(2)
    def req(self, method="POST", path="/api/run", headers=None, body=None):
        h={"Host":f"127.0.0.1:{self.port}","Origin":f"http://127.0.0.1:{self.port}","X-Lab-Token":self.token,"Content-Type":"application/json"}
        if headers:
            h.update(headers)
        if body is None and method=="POST":
            body=json.dumps({"model":MODEL,"mode":"demo","consent":False})
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=5)
        try:
            c.request(method,path,body=body,headers=h)
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read()
        finally:
            c.close()
    def test_static(self):
        s,h,b=self.req("GET","/")
        self.assertEqual(s,200)
        self.assertIn(b"jun-ai-security",b)
        self.assertIn("frame-ancestors 'none'",h["Content-Security-Policy"])
        self.assertEqual(h["Cache-Control"],"no-store")
    def test_audit_assets(self):
        status, headers, body = self.req("GET", "/audit.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers["Content-Type"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn(b"crypto.subtle.digest", body)
        self.assertIn(b'/audit.js', self.req("GET", "/")[2])
    def test_audit_has_no_upload_endpoint(self):
        self.assertEqual(self.req("POST", "/api/audit")[0], 404)
    def test_demo_api(self):
        s,h,b=self.req()
        self.assertEqual(s,200)
        self.assertEqual(json.loads(b)["counts"]["WARNING"],2)
    def test_wrong_token(self):
        self.assertEqual(self.req(headers={"X-Lab-Token":"no"})[0],401)
    def test_wrong_host(self):
        self.assertEqual(self.req(headers={"Host":"attacker.example"})[0],403)
    def test_wrong_origin(self):
        self.assertEqual(self.req(headers={"Origin":"http://evil.example"})[0],403)
    def test_missing_consent(self):
        self.assertEqual(self.req(body=json.dumps({"model":MODEL,"mode":"live","consent":False}))[0],400)
    def test_unknown_field(self):
        self.assertEqual(self.req(body=json.dumps({"model":MODEL,"mode":"demo","consent":False,"prompt":"hello"}))[0],400)
    def test_wrong_type(self):
        self.assertEqual(self.req(headers={"Content-Type":"text/plain"})[0],415)
    def test_size_limit(self):
        self.assertEqual(self.req(body="x"*2049)[0],400)
    def test_static_traversal(self):
        self.assertEqual(self.req("GET","/../README.md")[0],404)
    def test_duplicate_json(self):
        self.assertEqual(self.req(body='{"model":"'+MODEL+'","mode":"demo","mode":"demo","consent":false}')[0],400)
