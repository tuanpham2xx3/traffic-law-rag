"""Build a standalone, offline review page and deterministic human-review queue."""

from __future__ import annotations

import argparse
import html
import json
import math
import random
import re
from pathlib import Path

import yaml

from scripts.audit_sealed_holdout_v2_9router import case_citation_ids, merge_audits, _unique_case_ids


def resolve_pdf_paths(pdf_dir: Path, doc_ids: set[str]) -> dict[str, str]:
    """Map corpus document IDs to existing PDFs, including verified part names."""
    result = {}
    for doc_id in sorted(doc_ids):
        part = re.fullmatch(r"(.+)-P([1-9][0-9]*)", doc_id)
        name = f"{part.group(1)}__phan{part.group(2)}.pdf" if part else f"{doc_id}.pdf"
        path = pdf_dir / name
        if not path.is_file():
            raise ValueError(f"PDF mapping missing for {doc_id}: {path}")
        result[doc_id] = path.resolve().as_uri()
    return result


def load_review_inputs(candidate: Path, audit_1: Path, audit_2: Path):
    cases = yaml.safe_load(candidate.read_text(encoding="utf-8"))["cases"]
    case_ids = _unique_case_ids(cases)
    passes = []
    for number, path in ((1, audit_1), (2, audit_2)):
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        ids = [str(row.get("case_id") or "") for row in rows]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate audit rows in pass {number}")
        if set(ids) != set(case_ids):
            raise ValueError(f"audit coverage mismatch in pass {number}")
        if any(row.get("audit_pass") != number or row.get("verdict") not in {"pass", "risk", "fail"}
               or not isinstance(row.get("reasons"), list) or any(not isinstance(reason, str) for reason in row["reasons"])
               for row in rows):
            raise ValueError(f"invalid audit row schema in pass {number}")
        passes.append({row["case_id"]: row for row in rows})
    return cases, merge_audits(case_ids, *passes)


def build_review_queue(merged: dict, *, seed: int = 20260918) -> tuple[str, ...]:
    if any(not isinstance(row, dict) or row.get("case_id", case_id) != case_id
           or row.get("pass_1_verdict") not in {"pass", "risk", "fail"}
           or row.get("pass_2_verdict") not in {"pass", "risk", "fail"}
           for case_id, row in merged.items()):
        raise ValueError("invalid merged audit schema")
    all_pass = [case_id for case_id, row in merged.items() if not row.get("needs_human_review")]
    flagged = {case_id for case_id, row in merged.items() if row.get("needs_human_review")}
    sample_count = math.ceil(len(merged) * 0.20)
    if len(all_pass) < sample_count:
        raise ValueError(
            f"both-pass pool has {len(all_pass)} cases; {sample_count} required for human sample"
        )
    sample = random.Random(seed).sample(sorted(all_pass), sample_count)
    return tuple(sorted(flagged | set(sample)))


def validate_decisions(decisions: list[dict], queue: list[str] | tuple[str, ...]) -> list[str]:
    """Check decision form completeness, NOT proof of revalidation or freeze approval.

    Task 5 must apply corrections, exclude rejects, then independently rerun
    contamination and structural validation. Self-reported flags are ignored.
    """
    errors = []
    seen = set()
    for decision in decisions:
        case_id = str(decision.get("case_id") or "")
        if not case_id or case_id in seen or case_id not in queue:
            errors.append(f"{case_id}:invalid_case_id")
        seen.add(case_id)
        verdict = decision.get("verdict")
        if verdict not in {"approve", "edit", "reject"} or not str(decision.get("note") or "").strip():
            errors.append(f"{case_id}:invalid_decision")
        if verdict == "edit":
            corrected = decision.get("corrected_fields")
            if not isinstance(corrected, dict) or not corrected:
                errors.append(f"{case_id}:missing_correction")
    for missing in set(queue) - seen:
        errors.append(f"{missing}:decision_missing")
    return sorted(errors)


def render_review_html(cases: list[dict], chunks: dict, merged: dict, queue, pdf_paths: dict[str, str]) -> str:
    cards = []
    for case in cases:
        case_id = str(case["id"])
        if case_id not in queue:
            continue
        risk = merged[case_id]
        citations = []
        for cid in case_citation_ids(case):
            chunk = chunks.get(str(cid)) or {}
            doc_id = str(chunk.get("doc_id") or "")
            page = chunk.get("page_start")
            path = pdf_paths.get(doc_id)
            link = f'<a href="{html.escape(path, quote=True)}#page={int(page)}">PDF page {int(page)}</a>' if path and page else "PDF unavailable"
            citations.append(f'<li><code>{html.escape(str(cid))}</code> {link}<pre>{html.escape(str(chunk.get("text") or "MISSING EVIDENCE"))}</pre></li>')
        facts = "".join(f"<li>{html.escape(str(fact.get('text') if isinstance(fact, dict) else fact))}</li>" for fact in case.get("required_facts") or [])
        cards.append(f'''<section class="case" data-id="{html.escape(case_id)}"><h2>{html.escape(case_id)}</h2>
<p><b>Question:</b> {html.escape(str(case.get('question') or ''))}</p>
<p><b>Expected answer:</b> {html.escape(str(case.get('expected_answer') or ''))}</p>
<h3>Required facts</h3><ul>{facts}</ul><h3>Citations</h3><ul>{''.join(citations)}</ul>
<p>Pass 1: {html.escape(str(risk.get('pass_1_verdict')))} — {html.escape(str(risk.get('pass_1_reasons') or []))}<br>
Pass 2: {html.escape(str(risk.get('pass_2_verdict')))} — {html.escape(str(risk.get('pass_2_reasons') or []))}</p>
<label>Decision <select><option value="">Choose</option><option>approve</option><option>edit</option><option>reject</option></select></label>
<label>Note <textarea class="note"></textarea></label>
<label>Corrected fields JSON (edit only) <textarea class="corrected">{{}}</textarea></label></section>''')
    ids = json.dumps(list(queue), ensure_ascii=False).replace("<", "\\u003c")
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>Sealed holdout v2 review</title>
<style>body{{font:16px system-ui;max-width:1000px;margin:auto;padding:2rem;background:#f8f7f3;color:#222}}section{{background:white;border:1px solid #bbb;padding:1.5rem;margin:1.5rem 0}}pre{{white-space:pre-wrap}}label{{display:block;margin:.6rem 0}}textarea{{display:block;width:95%;min-height:3rem}}</style>
<h1>Sealed holdout v2 human review</h1><p>Decisions are provisional, not revalidation proof. Edited cases require independently rerun contamination and structural validation before freeze; rejected cases must be excluded.</p>
<button onclick="exportDecisions()">Export decisions JSON</button>{''.join(cards)}
<script>const requiredIds={ids};function exportDecisions(){{let rows;try{{rows=[...document.querySelectorAll('.case')].map(el=>({{case_id:el.dataset.id,verdict:el.querySelector('select').value,note:el.querySelector('.note').value,corrected_fields:JSON.parse(el.querySelector('.corrected').value),requires_revalidation:el.querySelector('select').value==='edit'}}));}}catch(error){{alert('Corrected fields must be valid JSON');return}}const blob=new Blob([JSON.stringify(rows,null,2)],{{type:'application/json'}});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='review-decisions.json';a.click();URL.revokeObjectURL(a.href);}}</script></html>'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--audit-1", type=Path, required=True)
    parser.add_argument("--audit-2", type=Path, required=True)
    parser.add_argument("--pdf-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20260918)
    args = parser.parse_args()
    cases, merged = load_review_inputs(args.candidate, args.audit_1, args.audit_2)
    chunks = {str(row["chunk_id"]): row for line in args.chunks.read_text(encoding="utf-8").splitlines() if line.strip() for row in [json.loads(line)]}
    if any(cid not in chunks for case in cases for cid in case_citation_ids(case)):
        raise ValueError("citation missing from corpus")
    doc_ids = {str(chunks[cid].get("doc_id") or "") for case in cases for cid in case_citation_ids(case)}
    pdf_paths = resolve_pdf_paths(args.pdf_dir, doc_ids)
    queue = build_review_queue(merged, seed=args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_name("review-sample-ids.json").write_text(json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8")
    args.out.write_text(render_review_html(cases, chunks, merged, queue, pdf_paths), encoding="utf-8")


if __name__ == "__main__":
    main()
