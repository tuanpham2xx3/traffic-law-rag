"""Two independent, fixture-friendly 9Router audits of a provisional holdout."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from functools import partial
from pathlib import Path
from typing import Any, Callable

import yaml

from scripts.generate_gold_provisional_9router import parse_router_wire
from scripts.audit_gold_v2_9router import active_router_key


PROMPTS = {
    1: "Audit source correctness only. Check vehicle and subject scope, direct citation support for each fact, exceptions, cross-references, and amendment effect. Use only supplied evidence. Return JSON verdict pass|risk|fail and reasons array.",
    2: "Audit question-answer scope and grading only. Check answerability, atomic fact granularity, insufficient-context branching, and citation minimality. Use only supplied evidence. Return JSON verdict pass|risk|fail and reasons array.",
}
MAX_RETRIES = 5
TRANSIENT_HTTP_STATUSES = {408, 409, 425, 429}


def case_citation_ids(case: dict) -> tuple[str, ...]:
    ids = list(case.get("expected_citations") or []) + list(case.get("relevant_chunk_ids") or [])
    for field in ("required_facts", "answer_units"):
        for item in case.get(field) or []:
            if isinstance(item, dict):
                ids.extend(item.get("supported_by") or [])
    return tuple(dict.fromkeys(str(cid) for cid in ids))


def _unique_case_ids(cases: list[dict]) -> list[str]:
    ids = [str(case.get("id") or "") for case in cases]
    if not all(ids) or len(ids) != len(set(ids)):
        raise ValueError("missing or duplicate case IDs")
    return ids


def merge_audits(case_ids, pass_1, pass_2):
    case_ids = list(case_ids)
    if not all(case_ids) or len(case_ids) != len(set(case_ids)):
        raise ValueError("missing or duplicate case IDs")
    if (set(pass_1) | set(pass_2)) - set(case_ids):
        raise ValueError("stale audit case IDs")
    merged = {}
    for case_id in case_ids:
        one = pass_1.get(case_id) or {}
        two = pass_2.get(case_id) or {}
        v1, v2 = one.get("verdict"), two.get("verdict")
        merged[case_id] = {
            "case_id": case_id, "pass_1_verdict": v1, "pass_2_verdict": v2,
            "pass_1_reasons": one.get("reasons", []), "pass_2_reasons": two.get("reasons", []),
            "disagreement": v1 != v2,
            "needs_human_review": v1 != "pass" or v2 != "pass",
        }
    return merged


def router_request(*, prompt: str, payload: dict, model: str, retries: int = 2, key: str | None = None) -> dict:
    if not isinstance(retries, int) or not 0 <= retries <= MAX_RETRIES:
        raise ValueError(f"retries must be between 0 and {MAX_RETRIES}")
    key = key or os.environ.get("NINE_ROUTER_API_KEY")
    if not key:
        raise RuntimeError("Set NINE_ROUTER_API_KEY for a real audit; fixtures need no key")
    base = os.environ.get("NINE_ROUTER_BASE_URL", "http://127.0.0.1:20128/v1")
    body = {"model": model, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]}
    request = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=json.dumps(body, ensure_ascii=False).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                result, usage = parse_router_wire(response.read().decode("utf-8"))
            result["usage"] = usage
            return result
        except urllib.error.HTTPError as error:
            if error.code not in TRANSIENT_HTTP_STATUSES and not 500 <= error.code <= 599:
                raise
            last_error = error
            if attempt < retries:
                time.sleep(min(2 ** attempt, 4))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError,
                urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = error
            if attempt < retries:
                time.sleep(min(2 ** attempt, 4))
    raise RuntimeError(f"9Router audit failed after {retries + 1} attempts") from last_error


def _case_sha256(case: dict) -> str:
    return hashlib.sha256(json.dumps(case, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _atomic_write_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         prefix=path.name + ".", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
        try:
            directory_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _resume_rows(path: Path, cases: list[dict], *, audit_pass: int, model: str, prompt_sha256: str) -> dict[str, dict]:
    expected = {str(case["id"]): _case_sha256(case) for case in cases}
    candidates: dict[str, list[dict]] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict):
                continue
            case_id = str(row.get("case_id") or "")
            if (case_id in expected
                    and row.get("audit_pass") == audit_pass
                    and row.get("model_id") == model
                    and row.get("prompt_sha256") == prompt_sha256
                    and row.get("case_sha256") == expected[case_id]
                    and row.get("verdict") in {"pass", "risk", "fail"}
                    and isinstance(row.get("reasons"), list)
                    and all(isinstance(reason, str) for reason in row["reasons"])):
                candidates.setdefault(case_id, []).append(row)
    return {case_id: rows[0] for case_id, rows in candidates.items() if len(rows) == 1}


def _require_official_rows(cases: list[dict], pass_1: list[dict], pass_2: list[dict]) -> list[str]:
    case_ids = _unique_case_ids(cases)
    if len(case_ids) != 60:
        raise ValueError("official audit requires exactly 60 unique candidate IDs")
    expected = set(case_ids)
    for number, rows in ((1, pass_1), (2, pass_2)):
        row_ids = [str(row.get("case_id") or "") for row in rows]
        if len(rows) != 60 or len(set(row_ids)) != 60 or set(row_ids) != expected:
            raise ValueError(f"audit pass {number} requires exactly 60 current rows")
    return case_ids


def audit_cases(cases: list[dict], chunks_by_id: dict[str, dict], *, model: str,
                requester: Callable = router_request,
                checkpoint_paths: tuple[Path, Path] | None = None):
    _unique_case_ids(cases)
    outputs = ([], [])
    for audit_pass in (1, 2):
        prompt = PROMPTS[audit_pass]
        prompt_sha256 = hashlib.sha256(prompt.encode()).hexdigest()
        checkpoint = checkpoint_paths[audit_pass - 1] if checkpoint_paths else None
        resumed = _resume_rows(checkpoint, cases, audit_pass=audit_pass, model=model,
                               prompt_sha256=prompt_sha256) if checkpoint else {}
        if checkpoint:
            _atomic_write_rows(checkpoint, [resumed[str(case["id"])] for case in cases if str(case["id"]) in resumed])
        for case in cases:
            case_id = str(case["id"])
            if case_id in resumed:
                outputs[audit_pass - 1].append(resumed[case_id])
                continue
            evidence = [chunks_by_id.get(cid, {"chunk_id": cid, "missing": True}) for cid in case_citation_ids(case)]
            result = requester(prompt=prompt, payload={"case": case, "evidence": evidence}, model=model)
            verdict = result.get("verdict")
            reasons = result.get("reasons")
            if verdict not in {"pass", "risk", "fail"} or not isinstance(reasons, list) or any(not isinstance(reason, str) for reason in reasons):
                raise ValueError(f"invalid audit response for {case_id}, pass {audit_pass}")
            outputs[audit_pass - 1].append({"case_id": case_id, "audit_pass": audit_pass, "verdict": verdict,
                                            "reasons": reasons, "model_id": model,
                                            "case_sha256": _case_sha256(case),
                                            "prompt_sha256": prompt_sha256,
                                            "usage": result.get("usage") or {}})
            if checkpoint:
                _atomic_write_rows(checkpoint, outputs[audit_pass - 1])
        if checkpoint:
            _atomic_write_rows(checkpoint, outputs[audit_pass - 1])
    return outputs


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    parser.add_argument("--retries", type=int, choices=range(MAX_RETRIES + 1), default=2)
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    args = parser.parse_args(argv)
    payload = yaml.safe_load(args.candidate.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("cases"), list):
        raise ValueError("candidate must contain a cases list")
    cases = payload["cases"]
    case_ids = _unique_case_ids(cases)
    if len(case_ids) != 60:
        raise ValueError("official audit requires exactly 60 unique candidate IDs")
    chunks = {str(row["chunk_id"]): row for line in args.chunks.read_text(encoding="utf-8").splitlines() if line.strip() for row in [json.loads(line)]}
    args.out_dir.mkdir(parents=True, exist_ok=True)
    paths = (args.out_dir / "audit-pass-1.jsonl", args.out_dir / "audit-pass-2.jsonl")
    key = active_router_key(args.router_db)
    one, two = audit_cases(cases, chunks, model=args.model,
                           requester=partial(router_request, retries=args.retries, key=key),
                           checkpoint_paths=paths)
    case_ids = _require_official_rows(cases, one, two)
    merged = merge_audits(case_ids, {row["case_id"]: row for row in one}, {row["case_id"]: row for row in two})
    (args.out_dir / "merged-risk.json").write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
