"""Local-only HTTPS form for installing a Gemini *sandbox* key outside the repo."""
from __future__ import annotations

import argparse
import hmac
import os
import secrets
import ssl
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs


PAGE = """<!doctype html><meta charset=utf-8><title>RF14 Sandbox Key Setup</title><style>body{font:16px system-ui;max-width:42rem;margin:4rem auto;padding:1rem}input{width:100%;padding:.7rem;box-sizing:border-box}button{margin-top:1rem;padding:.7rem 1rem}p{line-height:1.5}.warn{color:#8a3b00}</style><h1>RF14 Gemini sandbox setup</h1><p class=warn>Only paste a newly-issued sandbox key. Never paste a production key or a revoked key.</p><p>This local page stores the key only in the sandbox runtime secret file, outside the repository. It is not written to RF14 artifacts or logs.</p><form method=post action=/save><input type=hidden name=csrf value='{csrf}'><label>Gemini sandbox API key<input required autocomplete=off name=gemini_key type=password maxlength=512></label><label><input name=restart type=checkbox checked> Restart sandbox API after save</label><br><button>Save sandbox key</button></form>"""


def replace_env_value(path: Path, key: str, value: str) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    prefix = f"{key}="
    replaced = False
    result: list[str] = []
    for line in lines:
        if line.startswith(prefix):
            result.append(prefix + value)
            replaced = True
        else:
            result.append(line)
    if not replaced:
        result.append(prefix + value)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text("\n".join(result) + "\n", encoding="utf-8")
    temp.chmod(0o600)
    temp.replace(path)
    path.chmod(0o600)


class SetupHandler(BaseHTTPRequestHandler):
    csrf = ""
    env_file: Path
    supervisor_config: Path | None = None
    allow_restart = False

    def log_message(self, _format: str, *_args: object) -> None:
        return

    def do_GET(self) -> None:
        if self.path != "/":
            self.send_error(404)
            return
        page = PAGE.replace("{csrf}", self.csrf).encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(page))); self.end_headers(); self.wfile.write(page)

    def do_POST(self) -> None:
        if self.path != "/save":
            self.send_error(404); return
        size = int(self.headers.get("content-length", "0"))
        if size <= 0 or size > 2048:
            self.send_error(413); return
        fields = parse_qs(self.rfile.read(size).decode("utf-8"), keep_blank_values=True)
        if not hmac.compare_digest(str(fields.get("csrf", [""])[0]), self.csrf):
            self.send_error(403); return
        key = str(fields.get("gemini_key", [""])[0]).strip()
        if not key or len(key) > 512 or any(char.isspace() for char in key):
            self.send_error(422, "invalid key format"); return
        replace_env_value(self.env_file, "GEMINI_PROVIDER", "google_gemini")
        replace_env_value(self.env_file, "GEMINI_API_KEYS", key)
        restarted = False
        if self.allow_restart and fields.get("restart") and self.supervisor_config:
            completed = subprocess.run([str(self.env_file.parent.parent / "venv/bin/supervisorctl"), "-c", str(self.supervisor_config), "restart", "traffic-rag-api"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=30)
            restarted = completed.returncode == 0
        body = ("<p>Saved to sandbox runtime secret file. " + ("API restart requested." if restarted else "Restart the sandbox API before testing.") + "</p>").encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sandbox-root", type=Path, required=True)
    parser.add_argument("--cert", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8445)
    parser.add_argument("--allow-restart", action="store_true")
    args = parser.parse_args()
    root = args.sandbox_root.resolve()
    env_file = (root / "secrets/production.env").resolve()
    if not env_file.is_file() or root not in env_file.parents:
        raise SystemExit("sandbox runtime secret file is unavailable")
    SetupHandler.csrf = secrets.token_urlsafe(32); SetupHandler.env_file = env_file; SetupHandler.supervisor_config = root / "supervisor/supervisord.conf"; SetupHandler.allow_restart = args.allow_restart
    server = ThreadingHTTPServer(("127.0.0.1", args.port), SetupHandler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(args.cert, args.key); server.socket = context.wrap_socket(server.socket, server_side=True)
    server.serve_forever(); return 0

if __name__ == "__main__": raise SystemExit(main())
