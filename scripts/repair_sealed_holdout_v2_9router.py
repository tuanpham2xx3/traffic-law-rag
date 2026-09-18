"""Repair only audit-flagged sealed-holdout-v2 cases before freeze.

The deterministic path fixes unambiguous fact-to-chunk citation over-assignment.
All semantic edits are delegated to 9Router with the complete, closed evidence set.
This command never freezes, tunes, or runs the holdout.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

import yaml

from scripts.audit_sealed_holdout_v2_9router import case_citation_ids, router_request


EDITABLE_FIELDS = (
    "question", "expected_answer", "answerable", "clarification_fields",
    "covered_scenarios", "required_facts", "expected_citations",
)
DEFAULT_MODEL = "ag/gemini-3.1-pro-low"
REPAIR_PROMPT = """Repair one sealed Vietnamese traffic-law holdout case using ONLY the supplied
corpus evidence and BOTH audit passes' reasons. Do not use memory or the web. Preserve the case
intent unless an audit identifies question scope, vehicle, subject, or procedure ambiguity.
Return JSON with `repair` containing only: question, expected_answer, answerable,
clarification_fields, covered_scenarios, required_facts, expected_citations; or return
`status: unresolved`. Every required_fact must have 1-3 directly supporting chunk IDs and
expected_citations must be exactly their minimal union. Never invent a chunk ID."""


@dataclass
class RepairResult:
    candidate: dict
    report: dict


def canonical_hash(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def audit_hashes(audit_bundle: Mapping[str, Any]) -> dict[str, str]:
    return {
        "pass_1": canonical_hash({"verdict": audit_bundle.get("pass_1_verdict"),
                                  "reasons": audit_bundle.get("pass_1_reasons") or []}),
        "pass_2": canonical_hash({"verdict": audit_bundle.get("pass_2_verdict"),
                                  "reasons": audit_bundle.get("pass_2_reasons") or []}),
    }


def cache_key(case: Mapping[str, Any], audit_bundle: Mapping[str, Any], *, prompt: str, model: str) -> str:
    return canonical_hash({"original_case_sha256": canonical_hash(case), "audit_hashes": audit_hashes(audit_bundle),
                           "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(), "model": model})


def _tokens(text: Any) -> set[str]:
    return {token for token in re.findall(r"\w+", str(text).casefold(), re.UNICODE) if len(token) > 2}


def deterministic_citation_repair(case: Mapping[str, Any], chunks: Mapping[str, Mapping[str, Any]]) -> dict | None:
    """Return a citation-only repair when each fact has one uniquely strongest cited chunk."""
    citations = [str(item) for item in case.get("expected_citations") or []]
    if not citations or any(cid not in chunks for cid in citations):
        return None
    repaired = {field: deepcopy(case.get(field)) for field in EDITABLE_FIELDS}
    changed = False
    for fact in repaired.get("required_facts") or []:
        old = [str(item) for item in fact.get("supported_by") or []]
        fact_tokens = _tokens(fact.get("text"))
        if not fact_tokens:
            return None
        scored = []
        for cid in citations:
            chunk_tokens = _tokens(chunks[cid].get("text"))
            scored.append((len(fact_tokens & chunk_tokens) / len(fact_tokens), cid))
        scored.sort(reverse=True)
        if not scored or scored[0][0] < 0.5 or (len(scored) > 1 and scored[0][0] == scored[1][0]):
            return None
        chosen = [scored[0][1]]
        fact["supported_by"] = chosen
        changed |= old != chosen
    union = list(dict.fromkeys(cid for fact in repaired.get("required_facts") or [] for cid in fact["supported_by"]))
    changed |= union != citations
    repaired["expected_citations"] = union
    return repaired if changed else None


def validate_repair(original: Mapping[str, Any], repair: Mapping[str, Any],
                    chunks: Mapping[str, Mapping[str, Any]]) -> None:
    if set(repair) != set(EDITABLE_FIELDS):
        raise ValueError("repair must contain exactly the editable fields")
    if not str(repair.get("question") or "").strip() or not str(repair.get("expected_answer") or "").strip():
        raise ValueError("question and expected_answer are required")
    if not isinstance(repair.get("answerable"), bool):
        raise ValueError("answerable must be boolean")
    facts = repair.get("required_facts")
    citations = [str(item) for item in repair.get("expected_citations") or []]
    if not isinstance(facts, list) or not facts or not citations or len(citations) != len(set(citations)):
        raise ValueError("required_facts and unique expected_citations are required")
    union: list[str] = []
    for fact in facts:
        sources = [str(item) for item in fact.get("supported_by") or []] if isinstance(fact, Mapping) else []
        if not isinstance(fact, Mapping) or not str(fact.get("text") or "").strip() or not 1 <= len(sources) <= 3:
            raise ValueError("each required fact needs text and 1-3 sources")
        if any(cid not in chunks for cid in sources):
            raise ValueError("fact source is outside corpus evidence")
        if any(cid not in citations for cid in sources):
            raise ValueError("fact source is outside expected_citations")
        union.extend(sources)
    if list(dict.fromkeys(union)) != citations:
        raise ValueError("expected_citations must be the minimal ordered union of fact sources")
    if original.get("question_type") == "insufficient_context":
        if repair["answerable"] is not False or not repair.get("clarification_fields") or len(set(repair.get("covered_scenarios") or [])) < 2:
            raise ValueError("invalid insufficient-context schema")


def _is_flagged(audit: Mapping[str, Any]) -> bool:
    return audit.get("pass_1_verdict") != "pass" or audit.get("pass_2_verdict") != "pass"


def repair_candidate(payload: Mapping[str, Any], audits: Mapping[str, Mapping[str, Any]],
                     chunks: Mapping[str, Mapping[str, Any]], *, router: Callable[..., dict],
                     model: str, prompt: str = REPAIR_PROMPT, cache_dir: Path | None = None,
                     deterministic: bool = True) -> RepairResult:
    candidate = deepcopy(payload)
    rows = []
    unresolved = []
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    seen = set()
    for index, original in enumerate(payload.get("cases") or []):
        case_id = str(original.get("id") or "")
        if not case_id or case_id in seen:
            raise ValueError("candidate has missing or duplicate case IDs")
        seen.add(case_id)
        audit = audits.get(case_id)
        if not audit or not _is_flagged(audit):
            continue
        evidence_ids = list(case_citation_ids(original))
        evidence = {cid: chunks[cid] for cid in evidence_ids if cid in chunks}
        fixed = deterministic_citation_repair(original, evidence) if deterministic else None
        method = "deterministic_citation_remap" if fixed else "9router"
        entry_usage: dict = {}
        failure = None
        if fixed is None:
            key = cache_key(original, audit, prompt=prompt, model=model)
            cache_path = cache_dir / f"{key}.json" if cache_dir else None
            cached = None
            if cache_path and cache_path.is_file():
                candidate_cache = json.loads(cache_path.read_text(encoding="utf-8"))
                if (candidate_cache.get("original_case_sha256") == canonical_hash(original)
                        and candidate_cache.get("audit_hashes") == audit_hashes(audit)
                        and candidate_cache.get("prompt_sha256") == hashlib.sha256(prompt.encode()).hexdigest()
                        and candidate_cache.get("model") == model):
                    cached = candidate_cache.get("response")
            response = cached if cached is not None else router(
                prompt=prompt, payload={"case": original, "audit": audit, "evidence": list(evidence.values())}, model=model)
            if cache_path and cached is None:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                record = {"original_case_sha256": canonical_hash(original), "audit_hashes": audit_hashes(audit),
                          "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(), "model": model, "response": response}
                atomic_write_json(cache_path, record)
            entry_usage = response.get("usage") or {}
            fixed = response.get("repair")
            if not isinstance(fixed, Mapping):
                failure = str(response.get("status") or "unresolved")
        if fixed is not None:
            try:
                validate_repair(original, fixed, evidence)
                updated = deepcopy(original)
                for field in EDITABLE_FIELDS:
                    updated[field] = deepcopy(fixed[field])
                # This equality check is the immutable metadata/provenance guard.
                for key_name in set(original) - set(EDITABLE_FIELDS):
                    if updated.get(key_name) != original.get(key_name):
                        raise ValueError(f"immutable field changed: {key_name}")
                candidate["cases"][index] = updated
            except ValueError as error:
                failure = str(error)
        if failure:
            unresolved.append(case_id)
        for name in usage:
            usage[name] += int(entry_usage.get(name) or 0)
        rows.append({"case_id": case_id, "before_sha256": canonical_hash(original),
                     "after_sha256": canonical_hash(candidate["cases"][index]), "method": method,
                     "audit_reasons": {"pass_1": audit.get("pass_1_reasons") or [],
                                       "pass_2": audit.get("pass_2_reasons") or []},
                     "usage": entry_usage, "unresolved": failure})
    return RepairResult(candidate, {"flagged_count": len(rows), "repaired_count": len(rows) - len(unresolved),
                                    "unresolved": unresolved, "usage": usage, "cases": rows})


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=path.name + ".",
                                         suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(text); handle.flush(); os.fsync(handle.fileno())
        os.replace(temporary, path); temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def atomic_write_yaml(path: Path, value: Any) -> None:
    _atomic_write(path, yaml.safe_dump(value, allow_unicode=True, sort_keys=False))


def atomic_write_json(path: Path, value: Any) -> None:
    _atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def archive_and_invalidate(out_dir: Path, round_number: int) -> list[str]:
    archive = out_dir / "archive" / f"round-{round_number}"
    names = ("audit-pass-1.jsonl", "audit-pass-2.jsonl", "merged-risk.json", "human-review.json", "review.json")
    moved = []
    for name in names:
        source = out_dir / name
        if source.exists():
            archive.mkdir(parents=True, exist_ok=True)
            target = archive / name
            if target.exists():
                raise FileExistsError(f"round archive already contains {name}")
            shutil.move(str(source), str(target)); moved.append(name)
    return moved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--merged-risk", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args(argv)
    if args.round < 1:
        raise ValueError("--round must be positive")
    payload = yaml.safe_load(args.candidate.read_text(encoding="utf-8"))
    audits = json.loads(args.merged_risk.read_text(encoding="utf-8"))
    chunks = {str(row["chunk_id"]): row for line in args.chunks.read_text(encoding="utf-8").splitlines()
              if line.strip() for row in [json.loads(line)]}
    result = repair_candidate(payload, audits, chunks,
                              router=lambda **kwargs: router_request(retries=args.retries, **kwargs),
                              model=args.model, cache_dir=args.cache_dir or args.out.parent / "repair-cache")
    # No filesystem mutation before all candidate repairs have been validated.
    result.report["round"] = args.round
    result.report["archived"] = archive_and_invalidate(args.out.parent, args.round)
    atomic_write_yaml(args.out, result.candidate)
    atomic_write_json(args.out.with_suffix(".repair-report.json"), result.report)
    print(json.dumps({key: result.report[key] for key in ("flagged_count", "repaired_count", "unresolved")}, ensure_ascii=False))
    return 0 if not result.report["unresolved"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
