"""Two independent, fixture-friendly 9Router audits of a provisional holdout."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.request
from pathlib import Path
from typing import Any, Callable

import yaml


PROMPTS = {
    1: "Audit source correctness only. Check vehicle and subject scope, direct citation support for each fact, exceptions, cross-references, and amendment effect. Use only supplied evidence. Return JSON verdict pass|risk|fail and reasons array.",
    2: "Audit question-answer scope and grading only. Check answerability, atomic fact granularity, insufficient-context branching, and citation minimality. Use only supplied evidence. Return JSON verdict pass|risk|fail and reasons array.",
}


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


def router_request(*, prompt: str, payload: dict, model: str) -> dict:
    key = os.environ.get("NINE_ROUTER_API_KEY")
    if not key:
        raise RuntimeError("Set NINE_ROUTER_API_KEY for a real audit; fixtures need no key")
    base = os.environ.get("NINE_ROUTER_BASE_URL", "http://127.0.0.1:20128/v1")
    body = {"model": model, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]}
    request = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=json.dumps(body, ensure_ascii=False).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(request, timeout=120) as response:
        raw = json.load(response)
    result = json.loads(raw["choices"][0]["message"]["content"])
    result["usage"] = raw.get("usage") or {}
    return result


def audit_cases(cases: list[dict], chunks_by_id: dict[str, dict], *, model: str, requester: Callable = router_request):
    _unique_case_ids(cases)
    outputs = ([], [])
    for audit_pass in (1, 2):
        prompt = PROMPTS[audit_pass]
        for case in cases:
            case_id = str(case["id"])
            evidence = [chunks_by_id.get(cid, {"chunk_id": cid, "missing": True}) for cid in case_citation_ids(case)]
            result = requester(prompt=prompt, payload={"case": case, "evidence": evidence}, model=model)
            verdict = result.get("verdict")
            reasons = result.get("reasons")
            if verdict not in {"pass", "risk", "fail"} or not isinstance(reasons, list) or any(not isinstance(reason, str) for reason in reasons):
                raise ValueError(f"invalid audit response for {case_id}, pass {audit_pass}")
            outputs[audit_pass - 1].append({"case_id": case_id, "audit_pass": audit_pass, "verdict": verdict,
                                            "reasons": reasons, "model_id": model,
                                            "case_sha256": hashlib.sha256(json.dumps(case, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
                                            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                                            "usage": result.get("usage") or {}})
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    args = parser.parse_args()
    cases = yaml.safe_load(args.candidate.read_text(encoding="utf-8"))["cases"]
    chunks = {str(row["chunk_id"]): row for line in args.chunks.read_text(encoding="utf-8").splitlines() if line.strip() for row in [json.loads(line)]}
    one, two = audit_cases(cases, chunks, model=args.model)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for number, rows in ((1, one), (2, two)):
        (args.out_dir / f"audit-pass-{number}.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    merged = merge_audits([str(case["id"]) for case in cases], {row["case_id"]: row for row in one}, {row["case_id"]: row for row in two})
    (args.out_dir / "merged-risk.json").write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
