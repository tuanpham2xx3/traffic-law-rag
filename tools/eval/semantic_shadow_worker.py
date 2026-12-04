"""Run isolated semantic jobs against the existing loopback Antigravity provider."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from urllib.parse import urlsplit

from traffic_rag.runtime.gemini import (
    AntigravityProvider,
    GeminiRuntimeError,
    config_from_env,
    usage_projection,
)


MODEL_ID = "gemini-3.7-flash-medium"
SCHEMA_VERSION = "semantic-shadow-worker-v1"


def _atomic_output(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=path.name + ".", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _error_class(exc: Exception) -> str:
    if isinstance(exc, GeminiRuntimeError):
        return exc.error_class if exc.error_class in {
            "rate_limit", "quota_exceeded", "provider_error", "timeout",
            "malformed_response",
        } else "provider_error"
    if isinstance(exc, TimeoutError):
        return "timeout"
    return "worker_error"


def run(jobs_path: Path, output_path: Path) -> int:
    if jobs_path.resolve() == output_path.resolve():
        raise ValueError("Invalid input/output paths")
    jobs = json.loads(jobs_path.read_text(encoding="utf-8"))
    if not isinstance(jobs, list):
        raise ValueError("Invalid jobs")
    identifiers: set[str] = set()
    for job in jobs:
        if (
            not isinstance(job, dict)
            or not isinstance(job.get("id"), str)
            or not job["id"]
            or not isinstance(job.get("prompt"), str)
            or not job["prompt"].strip()
            or job["id"] in identifiers
        ):
            raise ValueError("Invalid jobs")
        identifiers.add(job["id"])

    cfg = config_from_env(env_path="/dev/null")
    endpoint = urlsplit(cfg.antigravity_base_url)
    if (
        cfg.provider != "antigravity"
        or cfg.model_id != MODEL_ID
        or endpoint.scheme != "http"
        or endpoint.hostname not in {"127.0.0.1", "::1"}
        or endpoint.port != 8877
        or endpoint.username is not None
        or endpoint.password is not None
        or endpoint.query
        or endpoint.fragment
        or endpoint.path.rstrip("/") != "/v1"
    ):
        raise ValueError("Provider configuration drift")
    provider = AntigravityProvider(
        base_url=cfg.antigravity_base_url, max_output_tokens=3072,
    )
    payload = {
        "schema_version": SCHEMA_VERSION,
        "provider": "antigravity",
        "model": MODEL_ID,
        "max_output_tokens": 3072,
        "timeout_seconds": 60,
        "results": [],
    }
    prompt_hashes = {
        job["id"]: hashlib.sha256(job["prompt"].encode("utf-8")).hexdigest()
        for job in jobs
    }
    completed: set[str] = set()
    if output_path.exists():
        previous = json.loads(output_path.read_text(encoding="utf-8"))
        if (
            not isinstance(previous, dict)
            or any(previous.get(key) != value for key, value in payload.items() if key != "results")
            or not isinstance(previous.get("results"), list)
        ):
            raise ValueError("Invalid partial output")
        for record in previous["results"]:
            if (
                not isinstance(record, dict)
                or not isinstance(record.get("id"), str)
                or record["id"] in completed
                or record["id"] not in prompt_hashes
                or record.get("prompt_sha256") != prompt_hashes[record["id"]]
                or not isinstance(record.get("ok"), bool)
            ):
                raise ValueError("Invalid partial output")
            completed.add(record["id"])
        payload["results"] = previous["results"]
    # Completed errors are also retained: resume never retries an attempted job.
    _atomic_output(output_path, payload)
    failures = sum(not record["ok"] for record in payload["results"])
    for job in jobs:
        if job["id"] in completed:
            continue
        started = time.perf_counter()
        response = None
        record = {"id": job["id"], "prompt_sha256": prompt_hashes[job["id"]], "ok": False, "response": None}
        try:
            response = provider.generate(
                prompt=job["prompt"], model_id=MODEL_ID,
                api_key=cfg.api_keys[0] if cfg.api_keys else "",
                timeout_seconds=60.0,
            )
            record.update(ok=True, response=dict(response), error_class=None)
        except Exception as exc:
            failures += 1
            record["error_class"] = _error_class(exc)
        record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 3)
        record["usage"] = usage_projection(response)
        payload["results"].append(record)
        _atomic_output(output_path, payload)
        print(json.dumps({"completed": len(payload["results"]), "total": len(jobs), "ok": record["ok"]}), flush=True)
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        return run(args.jobs, args.output)
    except Exception as exc:
        print(json.dumps({"ok": False, "error_class": _error_class(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
