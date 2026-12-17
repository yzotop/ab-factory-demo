"""Read-only localhost demo. Requests select known cases, never filesystem paths."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from evidence.examples import SOURCE, examples, from_folder
from .report import review_text

HERE = Path(__file__).resolve().parent
SCENARIOS = examples()
CASES = {f.name: f for f in SOURCE.glob("case_*") if f.is_dir()}


def evaluate(payload):
    case, scenario = payload["case"], payload["scenario"]
    if case not in CASES or scenario not in SCENARIOS:
        raise ValueError("Нет такого эксперимента или сценария.")
    if scenario == "original":
        packet = from_folder(CASES[case], payload.get("periods"))
    elif case == "case_025" and payload.get("periods") == 4:
        packet = SCENARIOS[scenario]
    else:
        raise ValueError("Сценарии доступны для case_025 на четырёх периодах.")
    text = payload["text"]
    if not isinstance(text, str):
        raise ValueError("Ожидается текст записки.")
    report = review_text(packet, text)
    return dict(report=report, packet=packet)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_body(self, body, mime="application/json", code=200):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        assets = {"/": ("app.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                  "/app.css": ("app.css", "text/css")}
        if self.path not in assets:
            return self.send_error(404)
        filename, mime = assets[self.path]
        self.send_body((HERE / filename).read_bytes(), mime)

    def do_POST(self):
        if self.path != "/review" or self.headers.get_content_type() != "application/json":
            return self.send_error(400)
        host = self.headers.get("Host")
        if host not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}:
            return self.send_error(403)
        if self.headers.get("Origin", "http://" + host) != "http://" + host:
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 100000:
                return self.send_error(413)
            result = evaluate(json.loads(self.rfile.read(size)))
            self.send_body(json.dumps(result, ensure_ascii=False, allow_nan=False).encode())
        except (ValueError, KeyError, TypeError) as exc:
            self.send_body(json.dumps({"error": str(exc)}).encode(), code=400)


def serve(port):
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
