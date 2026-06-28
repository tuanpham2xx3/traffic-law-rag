"""Small local HTTP API for E5 dense search."""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from traffic_eval.retrieval.embedding_vector_ablation import (
    DEFAULT_E5_BATCH_SIZE,
    DEFAULT_E5_CACHE_DIR,
    DEFAULT_E5_MAX_SEQ_LENGTH,
    DEFAULT_E5_MODEL,
    DEFAULT_E5_MODEL_CACHE_DIR,
    E5BuildConfig,
    build_sentence_transformer_retriever,
)
from traffic_eval.retrieval.ablation import load_jsonl


def make_handler(retriever):
    class E5Handler(BaseHTTPRequestHandler):
        server_version = "TrafficRAGE5/0.1"

        def send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/health":
                self.send_json(
                    200,
                    {
                        "ok": True,
                        "method": retriever.method,
                        "chunk_count": len(retriever.chunks),
                        "stats": retriever.stats.__dict__,
                    },
                )
                return
            self.send_json(404, {"error": "not_found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path != "/search":
                self.send_json(404, {"error": "not_found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                query = str(payload.get("query") or "").strip()
                if not query:
                    self.send_json(400, {"error": "query_required"})
                    return
                top_k = int(payload.get("top_k", 10))
                doc_id = payload.get("doc_id") or None
                topic = payload.get("topic") or None
                rows = retriever.search(query, top_k=top_k, doc_id=doc_id, topic=topic)
                self.send_json(200, {"query": query, "results": rows})
            except Exception as exc:  # pragma: no cover - local server guard
                self.send_json(500, {"error": type(exc).__name__, "message": str(exc)})

        def log_message(self, fmt: str, *args) -> None:
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    return E5Handler


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Serve local E5 dense search over corpus_v1 chunks.")
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--model", default=DEFAULT_E5_MODEL)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_E5_CACHE_DIR)
    parser.add_argument("--model-cache-dir", type=Path, default=DEFAULT_E5_MODEL_CACHE_DIR)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_E5_BATCH_SIZE)
    parser.add_argument("--max-seq-length", type=int, default=DEFAULT_E5_MAX_SEQ_LENGTH)
    parser.add_argument("--device", default=None, help="Optional SentenceTransformer device, for example cuda or cpu.")
    parser.add_argument("--local-files-only", action="store_true")
    parser.add_argument("--force-rebuild", action="store_true")
    parser.add_argument("--no-progress", action="store_true")
    args = parser.parse_args(argv)

    chunks = load_jsonl(args.chunks)
    config = E5BuildConfig(
        model_name=args.model,
        cache_dir=args.cache_dir,
        model_cache_dir=args.model_cache_dir,
        batch_size=args.batch_size,
        max_seq_length=args.max_seq_length,
        device=args.device,
        local_files_only=args.local_files_only,
        force_rebuild=args.force_rebuild,
        show_progress_bar=not args.no_progress,
    )
    retriever = build_sentence_transformer_retriever(chunks, config=config)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(retriever))
    print(f"Serving {retriever.method} on http://{args.host}:{args.port}")
    print("POST /search with JSON: {\"query\":\"...\", \"top_k\":10}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
