#!/usr/bin/env python3
"""CareGuide AI — local web server.

Stdlib http.server only, so the prototype runs with `python3 app.py` on any machine with
Python 3.10+ and numpy. No pip install, no virtualenv, no build step.

    python3 app.py            # http://127.0.0.1:8000
    python3 app.py --port 9000
"""

import argparse
import json
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from careguide import config
from careguide.engine import CareGuideEngine
from careguide.prompts import PROMPT_LIBRARY

ENGINE: CareGuideEngine | None = None


class Handler(BaseHTTPRequestHandler):
    server_version = "CareGuideAI/1.0"

    # --- helpers ------------------------------------------------------------------------------
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:  # quieter console
        sys.stderr.write(f"  {self.address_string()} — {fmt % args}\n")

    # --- routes -------------------------------------------------------------------------------
    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path in ("/", "/index.html"):
            html = (config.STATIC_DIR / "index.html").read_bytes()
            return self._send(200, html, "text/html; charset=utf-8")

        if path == "/api/stats":
            assert ENGINE is not None
            return self._json(200, ENGINE.stats)

        if path == "/api/prompts":
            return self._json(200, {"prompts": PROMPT_LIBRARY})

        if path == "/api/health":
            from careguide.llm import health_check

            ok, message = health_check()
            return self._json(200 if ok else 503, {"ok": ok, "message": message})

        return self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/chat":
            return self._json(404, {"error": "Not found"})

        try:
            length = int(self.headers.get("Content-Length", 0))
            if length <= 0 or length > 20_000:
                return self._json(400, {"error": "Message must be between 1 and 20,000 bytes."})
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            question = (payload.get("message") or "").strip()
            if not question:
                return self._json(400, {"error": "Please enter a question."})

            assert ENGINE is not None
            answer = ENGINE.answer(question)
            return self._json(200, answer.to_dict())

        except json.JSONDecodeError:
            return self._json(400, {"error": "Invalid JSON."})
        except Exception:
            traceback.print_exc()
            return self._json(500, {"error": "Something went wrong on the server."})


def main() -> None:
    global ENGINE

    parser = argparse.ArgumentParser(description="Run the CareGuide AI prototype.")
    parser.add_argument("--port", type=int, default=config.PORT)
    parser.add_argument("--host", default=config.HOST)
    args = parser.parse_args()

    print(f"\n  {config.PRODUCT_NAME} — {config.ORGANIZATION} ({config.PROJECT_CODE})")
    print("  " + "─" * 58)
    print("  Building knowledge index…")

    ENGINE = CareGuideEngine()
    stats = ENGINE.stats
    print(f"  Indexed {stats['chunks']} chunks from {stats['documents']} documents "
          f"({stats['vocabulary_terms']} terms) in {stats['index_build_ms']} ms")
    print(f"  Retrieval: {stats['retrieval']}, top-k={stats['top_k']}")
    print(f"  Model:     {stats['model']} via Groq")

    if not config.GROQ_API_KEY:
        print("\n  WARNING: GROQ_API_KEY is not set. Retrieval will work; answers will not.")
        print("           Copy .env.example to .env and add your key.")

    print(f"\n  Ready at  http://{args.host}:{args.port}")
    print("  Press Ctrl+C to stop.\n")

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Shutting down.\n")
        server.shutdown()


if __name__ == "__main__":
    main()
