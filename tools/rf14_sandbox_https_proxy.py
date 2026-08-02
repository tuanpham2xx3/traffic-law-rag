"""Local-only HTTPS proxy for the RF14 production-like sandbox.

Routes UI requests to the configured public host and `/v1`, `/health`, `/ops`
to the configured API host. It deliberately does not log request bodies.
"""
from __future__ import annotations

import argparse
import http.client
import mimetypes
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


class Proxy(BaseHTTPRequestHandler):
    upstream = "127.0.0.1:8014"
    public_host = "rf14-sandbox-public.example.test"
    api_host = "rf14-sandbox-api.example.test"
    frontend_dist: Path | None = None
    protocol_version = "HTTP/1.1"

    def log_message(self, _format: str, *_args: object) -> None:
        # Keep chat payloads out of terminal/log artifacts.
        return

    def _forward(self) -> None:
        path = urlsplit(self.path).path
        if not path.startswith(("/v1/", "/health/", "/ops/")):
            self._serve_frontend(path)
            return
        target_host = self.api_host if path.startswith(("/v1/", "/health/", "/ops/")) else self.public_host
        length = int(self.headers.get("content-length", "0"))
        body = self.rfile.read(length) if length else None
        upstream_host, upstream_port = self.upstream.rsplit(":", 1)
        connection = http.client.HTTPConnection(upstream_host, int(upstream_port), timeout=60)
        excluded = {"host", "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers", "transfer-encoding", "upgrade"}
        headers = {key: value for key, value in self.headers.items() if key.lower() not in excluded}
        headers["Host"] = target_host
        headers["X-Forwarded-Proto"] = "https"
        try:
            connection.request(self.command, self.path, body=body, headers=headers)
            response = connection.getresponse()
            payload = response.read()
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() not in excluded:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        finally:
            connection.close()

    def _serve_frontend(self, path: str) -> None:
        root = self.frontend_dist
        if root is None:
            self.send_error(503); return
        candidate = (root / path.lstrip("/")).resolve()
        if root not in candidate.parents or not candidate.is_file():
            candidate = root / "index.html"
        payload = candidate.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(candidate))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(payload)

    do_GET = _forward
    do_POST = _forward
    do_PATCH = _forward
    do_DELETE = _forward
    do_HEAD = _forward


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8444)
    parser.add_argument("--upstream", default="127.0.0.1:8014")
    parser.add_argument("--public-host", required=True)
    parser.add_argument("--api-host", required=True)
    parser.add_argument("--cert", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--frontend-dist", type=Path, required=True)
    args = parser.parse_args()
    Proxy.upstream, Proxy.public_host, Proxy.api_host, Proxy.frontend_dist = args.upstream, args.public_host, args.api_host, args.frontend_dist.resolve()
    server = ThreadingHTTPServer((args.bind, args.port), Proxy)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(args.cert, args.key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
