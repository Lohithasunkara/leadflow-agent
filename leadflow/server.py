"""Tiny stdlib webhook receiver:  POST /webhook/instagram | /webhook/website ,  GET /leads"""
import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from .actions import SimulatedChannel
from .config import Config
from .db import DB
from .llm import load_llm
from .pipeline import process_event

DB_ = DB(os.getenv("LEADFLOW_DB", "leadflow.db"))
LLM, CFG, CH = load_llm(os.getenv("LEADFLOW_MODEL", "rules-v2")), Config(), SimulatedChannel()


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj, default=str).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        src = self.path.rsplit("/", 1)[-1]
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except ValueError:
            return self._send(400, {"error": "invalid json"})
        payload.setdefault("source", src)
        self._send(200, process_event(DB_, payload, LLM, CFG, CH))

    def do_GET(self):
        rows = DB_.q("SELECT id,source,status,score,confidence,last_action,owner,reason FROM leads")
        self._send(200, [dict(r) for r in rows])


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", int(os.getenv("PORT", "8000"))), H).serve_forever()
