"""Evidence-based recovery check for the persistent provider failure counter."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_completed_response(result_path: Path, expected_model: str) -> bool:
    """Treat a failed client parse as recovered only with replayable wire proof.

    This affects only the consecutive-failure stop counter. It does not mark a
    semantic verdict PASS, admit data, or overwrite any original receipt.
    """
    result_path = Path(result_path)
    index_path = result_path.with_suffix(".recovery.json")
    try:
        index = _read(index_path)
        if index.get("status") != "VERIFIED_COMPLETE_RESPONSE":
            return False
        paths = {name: Path(index[name]).resolve() for name in ("request_path", "result_path", "sse_path", "wire_path", "parsed_response_path", "evidence_receipt_path")}
        hashes = index.get("hashes", {})
        if paths["result_path"] != result_path.resolve():
            return False
        if any(not p.is_file() or _sha(p) != hashes.get(name) for name, p in paths.items()):
            return False
        request, failed, wire, parsed, receipt = (
            _read(paths["request_path"]), _read(paths["result_path"]), _read(paths["wire_path"]),
            _read(paths["parsed_response_path"]), _read(paths["evidence_receipt_path"]),
        )
        if request.get("model") != expected_model or failed.get("ok") is not False:
            return False
        prompt = request.get("prompt")
        prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest() if isinstance(prompt, str) else None
        if prompt_hash != request.get("prompt_sha256") or prompt_hash != index.get("prompt_sha256"):
            return False
        if receipt.get("prompt_sha256") != prompt_hash or receipt.get("verified_wire_model") != wire.get("model"):
            return False
        if wire.get("model") != index.get("verified_wire_model") or index.get("finish_reason") != "stop":
            return False
        choices = wire.get("choices")
        if not isinstance(choices, list) or len(choices) != 1 or choices[0].get("finish_reason") != "stop":
            return False
        content = choices[0].get("message", {}).get("content")
        if not isinstance(content, str):
            return False
        from tools.data.question_pool_coverage_execution_v3_2 import parse_json_response
        if parse_json_response(content) != parsed:
            return False
        if index.get("sse_sha256") != _sha(paths["sse_path"]):
            return False
        text = paths["sse_path"].read_text(encoding="utf-8")
        if not text.endswith("\n\n"):
            return False
        models, reasons, chunks = set(), set(), []
        for event in text.replace("\r\n", "\n").split("\n\n"):
            data = "\n".join(line[5:].lstrip() for line in event.split("\n") if line.startswith("data:"))
            if not data or data.strip() == "[DONE]":
                continue
            item = json.loads(data)
            if isinstance(item.get("model"), str):
                models.add(item["model"])
            for choice in item.get("choices", []):
                if isinstance(choice.get("finish_reason"), str):
                    reasons.add(choice["finish_reason"])
                delta = choice.get("delta", {})
                if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                    chunks.append(delta["content"])
        if models != {wire["model"]} or reasons != {"stop"} or "".join(chunks).strip() != content.strip():
            return False
        return True
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        return False
