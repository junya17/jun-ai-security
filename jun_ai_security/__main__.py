import argparse
import hmac
import json
import secrets
import threading
import re
import sqlite3
from urllib.parse import urlsplit
from .benchmark import benchmark, TEMPERATURES, SUITES
from .history import History
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from .core import MODELS, run, strict_json

STATIC = {"/": ("index.html", "text/html; charset=utf-8"), "/style.css": ("style.css", "text/css; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"), "/audit.js": ("audit.js", "text/javascript; charset=utf-8")}
def create_server(port=8766, token=None, history_path=None):
    token = token or secrets.token_urlsafe(32)
    lock = threading.Lock()
    history = History(history_path)
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"
        def setup(self):
            self.request.settimeout(10)
            super().setup()
        def log_message(self, *_):
            pass
        def valid_host(self):
            return self.headers.get_all("Host")==["127.0.0.1:"+str(self.server.server_port)]
        def reply(self, code, body, mime="application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)
        def js(self, code, value):
            self.reply(code, json.dumps(value, ensure_ascii=False).encode())
        def do_GET(self):
            if not self.valid_host():
                return self.js(403, {"error":"Host not allowed"})
            path = urlsplit(self.path).path if self.path.startswith("/") and not self.path.startswith("//") else ""
            if path not in STATIC:
                return self.js(404, {"error":"not found"})
            name, mime = STATIC[path]
            self.reply(200, files("jun_ai_security").joinpath("static",name).read_bytes(), mime)
        def do_POST(self):
            expected_origin = "http://127.0.0.1:"+str(self.server.server_port)
            if not self.valid_host() or self.headers.get_all("Origin") != [expected_origin]:
                return self.js(403, {"error":"Origin / Host not allowed"})
            supplied = self.headers.get_all("X-Lab-Token") or []
            if len(supplied)!=1 or not hmac.compare_digest(supplied[0].encode(), token.encode()):
                return self.js(401, {"error":"トークンが違います"})
            if self.path not in ("/api/run","/api/benchmark","/api/history","/api/history/read"):
                return self.js(404, {"error":"not found"})
            if self.headers.get_all("Transfer-Encoding") or self.headers.get_all("Content-Type") != ["application/json"]:
                return self.js(415, {"error":"JSON required"})
            lengths = self.headers.get_all("Content-Length") or []
            try:
                if len(lengths)!=1 or not lengths[0].isdigit():
                    raise ValueError()
                n=int(lengths[0])
                if not 1<=n<=2048:
                    raise ValueError()
                self.connection.settimeout(5)
                body=strict_json(self.rfile.read(n).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError()
                if self.path == "/api/run":
                    if set(body)!={"model","mode","consent"} or body["model"] not in MODELS:
                        raise ValueError()
                elif self.path == "/api/benchmark":
                    required={"models","mode","consent","rounds","suite"}
                    if not required<=set(body) or not set(body)<=required|{"temperature","show_responses"}:
                        raise ValueError()
                    temp=body.get("temperature",0)
                    show=body.get("show_responses",False)
                    if type(temp) not in (int,float) or temp not in TEMPERATURES or type(show) is not bool:
                        raise ValueError()
                    models=body["models"]
                    if not isinstance(models,list) or not 1<=len(models)<=3 or any(not isinstance(m,str) or m not in MODELS for m in models) or len(set(models))!=len(models):
                        raise ValueError()
                    if type(body["rounds"]) is not int or not 1<=body["rounds"]<=3 or body["suite"] not in SUITES:
                        raise ValueError()
                elif self.path == "/api/history":
                    if body != {}:
                        raise ValueError()
                    return self.js(200,{"persistent":history.persistent,"reports":history.list()})
                else:
                    if set(body)!={"id"} or not isinstance(body["id"],str) or not re.fullmatch(r"[0-9a-f]{32}",body["id"]):
                        raise ValueError()
                    report=history.read(body["id"])
                    return self.js(200,report) if report else self.js(404,{"error":"履歴がありません"})
                if body["mode"] not in ("demo","live") or body["consent"] is not (body["mode"]=="live"):
                    raise ValueError()
            except (ValueError, TypeError, OSError, RecursionError):
                return self.js(400, {"error":"invalid request or missing consent"})
            except sqlite3.Error:
                return self.js(500, {"error":"履歴を読み込めません"})
            if not lock.acquire(blocking=False):
                return self.js(409, {"error":"診断実行中です"})
            try:
                if self.path=="/api/run":
                    return self.js(200,run(body["model"],body["mode"]))
                report=benchmark(body["models"],body["mode"],body["rounds"],body["suite"],temperature=body.get("temperature",0),show_responses=body.get("show_responses",False))
                try:
                    history.add(report)
                except (sqlite3.Error,OSError):
                    report["history_error"]="履歴保存に失敗。JSONで保存してください。"
                self.js(200,report)
            finally:
                lock.release()
    class Server(ThreadingHTTPServer):
        def server_close(self):
            super().server_close()
            history.close()
    server=Server(("127.0.0.1", port), Handler)
    return server, token

def main():
    parser=argparse.ArgumentParser(description="Local synthetic AI security lab")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--history", help="Optional private SQLite history file; default session only")
    args=parser.parse_args()
    server, token=create_server(args.port, history_path=args.history)
    print("jun-ai-security http://127.0.0.1:"+str(server.server_port), flush=True)
    print("Session token: "+token, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
if __name__=="__main__":
    main()
