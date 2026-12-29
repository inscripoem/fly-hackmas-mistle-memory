#!/usr/bin/env python3
"""HTTP front end for Mistle-Memory."""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))

from santa import MistleMemory, PineconeGateway, StateStore  # noqa: E402

STATIC_DIR = APP_DIR / "static"
MAX_BODY = 64 * 1024
STATIC_ROUTES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}


def default_state_path() -> Path:
    configured = os.environ.get("MISTLE_STATE")
    if configured:
        return Path(configured)
    return APP_DIR.parent / "state.json"


def build_memory() -> MistleMemory:
    gateway = PineconeGateway()
    return MistleMemory(gateway, StateStore(default_state_path()))


class Handler(BaseHTTPRequestHandler):
    memory: MistleMemory
    server_version = "MistleMemory/1.0"

    def _log(self, event: str, **fields: Any) -> None:
        payload = {"event": event, **fields}
        print(json.dumps(payload, ensure_ascii=False), file=sys.stderr, flush=True)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, filename: str, content_type: str) -> None:
        path = STATIC_DIR / filename
        try:
            body = path.read_bytes()
        except FileNotFoundError:
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length <= 0 or length > MAX_BODY:
            return None
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            if path in STATIC_ROUTES:
                filename, content_type = STATIC_ROUTES[path]
                self._send_static(filename, content_type)
                return
            if path == "/healthz":
                self._send_json(200, {"ok": True, "index": self.memory.gateway.index})
                return
            if path == "/api/list":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "entries": self.memory.list_entries(),
                        "reroutes": self.memory.list_reroutes(),
                    },
                )
                return
            self._send_json(404, {"ok": False, "error": "not found"})
        except Exception as exc:  # pragma: no cover - defensive
            self._log("get_error", path=path, error=str(exc))
            self._send_json(500, {"ok": False, "error": "internal error"})

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"ok": False, "error": "invalid JSON body"})
                return
            if path == "/api/tell":
                text = payload.get("text")
                if not isinstance(text, str):
                    self._send_json(400, {"ok": False, "error": "text is required"})
                    return
                try:
                    result = self.memory.tell(text)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                    return
                self._log("tell", ok=result.get("ok"), kind=result["record"]["kind"])
                self._send_json(200, result)
                return
            if path == "/api/ask":
                question = payload.get("question")
                if not isinstance(question, str):
                    self._send_json(400, {"ok": False, "error": "question is required"})
                    return
                try:
                    result = self.memory.ask(question)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                    return
                self._log("ask", ok=result.get("ok"), matches=len(result.get("matches", [])))
                self._send_json(200, result)
                return
            if path == "/api/resolve":
                new_id = payload.get("new_id")
                old_id = payload.get("old_id")
                action = payload.get("action")
                if not all(isinstance(value, str) for value in (new_id, old_id, action)):
                    self._send_json(
                        400,
                        {"ok": False, "error": "new_id, old_id and action are required"},
                    )
                    return
                old_text = payload.get("old_text")
                if old_text is not None and not isinstance(old_text, str):
                    self._send_json(400, {"ok": False, "error": "old_text must be a string"})
                    return
                try:
                    result = self.memory.resolve(new_id, old_id, action, old_text=old_text)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                    return
                self._log(
                    "resolve",
                    ok=result.get("ok"),
                    action=result.get("action"),
                    candidates=len(result.get("reroute_candidates", [])),
                )
                self._send_json(200, result)
                return
            if path == "/api/reroute":
                old_id = payload.get("old_id")
                old_text = payload.get("old_text")
                to_id = payload.get("to_id")
                to_text = payload.get("to_text")
                to_person = payload.get("to_person")
                if not all(
                    isinstance(value, str)
                    for value in (old_id, old_text, to_id, to_text)
                ) or (to_person is not None and not isinstance(to_person, str)):
                    self._send_json(
                        400,
                        {"ok": False, "error": "old_id, old_text, to_id and to_text are required"},
                    )
                    return
                try:
                    result = self.memory.reroute(
                        old_id, old_text, to_id, to_text, to_person=to_person
                    )
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                    return
                self._log("reroute", ok=result.get("ok"))
                self._send_json(200, result)
                return
            self._send_json(404, {"ok": False, "error": "not found"})
        except Exception as exc:  # pragma: no cover - defensive
            self._log("post_error", path=path, error=str(exc))
            self._send_json(500, {"ok": False, "error": "internal error"})

    def log_message(self, fmt: str, *args: Any) -> None:
        self._log("http", client=self.client_address[0], message=fmt % args)


class MemoryHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    handler = type("MistleHandler", (Handler,), {"memory": build_memory()})
    server = MemoryHTTPServer((host, port), handler)
    print(
        json.dumps({"event": "startup", "host": host, "port": port}),
        file=sys.stderr,
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
