"""Answers in place of automatio.ai while GitHub Actions opens the real Ulauncher. Prints what it was asked."""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RESULT = """Desk B costs least, and Desk C suits a small person best.

Desk A: 62 to 127 cm, 399
Desk B: 70 to 120 cm, 289
Desk C: 60 to 125 cm, 549"""
JOBS = [
    {"jobId": "desks", "status": "completed", "title": "Compare the prices and heights of three standing desks"},
    {"jobId": "trains", "status": "awaiting_input", "title": "Find train times from Tallinn to Tartu on Friday"},
    {"jobId": "release", "status": "completed", "title": "Summarize the changes in the newest Python release"},
]
started = {}


class Handler(BaseHTTPRequestHandler):
    def answer(self, body):
        data = json.dumps(body).encode()
        self.send_response(200 if self.headers["Authorization"] == "Bearer test-key" else 401)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        print("GET", self.path, flush=True)
        if self.path.startswith("/api/v1/agent/jobs"):
            return self.answer({"jobs": JOBS})
        job = self.path.rsplit("/", 1)[-1]
        is_running = time.time() - started.get(job, 0) < 6
        return self.answer({"jobId": job, "status": "running" if is_running else "completed", "result": None if is_running else RESULT})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        print("POST", self.path, {name: value for name, value in body.items() if name != "idempotencyKey"}, flush=True)
        if self.path.endswith("web_search"):
            return self.answer(
                {
                    "data": {
                        "results": [
                            {"title": "Standing desks compared", "url": "https://example.com/desks", "description": "Twelve desks, measured and tried for a month each."},
                            {"title": "How high should a desk be?", "url": "https://example.com/height", "description": "Elbow height, sitting and standing, with a table."},
                        ]
                    }
                }
            )
        if self.path.endswith("web_read_url"):
            return self.answer({"data": {"title": "Desks", "content": "Twelve desks."}})
        started["new"] = time.time()
        return self.answer({"jobId": "new", "status": "running"})

    def log_message(self, *_):
        pass


ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
