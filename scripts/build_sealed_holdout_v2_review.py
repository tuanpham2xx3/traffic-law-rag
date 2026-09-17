"""Build a standalone, offline review page and deterministic human-review queue."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote

import yaml

from traffic_eval.holdout_v2.validation import required_human_sample_ids


def build_review_queue(merged: dict, *, seed: int = 20260918) -> tuple[str, ...]:
    all_pass = [case_id for case_id, row in merged.items() if not row.get("needs_human_review")]
    flagged = {case_id for case_id, row in merged.items() if row.get("needs_human_review")}
    return tuple(sorted(flagged | set(required_human_sample_ids(all_pass, seed=seed))))


def validate_decisions(decisions: list[dict], queue: list[str] | tuple[str, ...]) -> list[str]:
    """Content-valid decision gate; edited cases need both follow-up validations."""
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
            checks = decision.get("revalidated") or {}
            if checks.get("contamination") is not True or checks.get("structural") is not True:
                errors.append(f"{case_id}:revalidation_required")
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
        for cid in case.get("expected_citations") or []:
            chunk = chunks.get(str(cid)) or {}
            doc_id = str(chunk.get("doc_id") or "")
            page = chunk.get("page_start")
            path = pdf_paths.get(doc_id)
            link = f'<a href="{html.escape(quote(path, safe="/._-"))}#page={int(page)}">PDF page {int(page)}</a>' if path and page else "PDF unavailable"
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
<h1>Sealed holdout v2 human review</h1><p>Decisions are provisional. Edited cases require contamination and structural revalidation before freeze.</p>
<button onclick="exportDecisions()">Export decisions JSON</button>{''.join(cards)}
<script>const requiredIds={ids};function exportDecisions(){{let rows;try{{rows=[...document.querySelectorAll('.case')].map(el=>({{case_id:el.dataset.id,verdict:el.querySelector('select').value,note:el.querySelector('.note').value,corrected_fields:JSON.parse(el.querySelector('.corrected').value),revalidated:{{contamination:false,structural:false}}}}));}}catch(error){{alert('Corrected fields must be valid JSON');return}}const blob=new Blob([JSON.stringify(rows,null,2)],{{type:'application/json'}});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='review-decisions.json';a.click();URL.revokeObjectURL(a.href);}}</script></html>'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--merged", type=Path, required=True)
    parser.add_argument("--pdf-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    cases = yaml.safe_load(args.candidate.read_text(encoding="utf-8"))["cases"]
    chunks = {str(row["chunk_id"]): row for line in args.chunks.read_text(encoding="utf-8").splitlines() if line.strip() for row in [json.loads(line)]}
    merged = json.loads(args.merged.read_text(encoding="utf-8"))
    queue = build_review_queue(merged)
    pdf_paths = {path.stem: path.resolve().as_uri() for path in args.pdf_dir.glob("*.pdf")}
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "review-sample-ids.json").write_text(json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out_dir / "review.html").write_text(render_review_html(cases, chunks, merged, queue, pdf_paths), encoding="utf-8")


if __name__ == "__main__":
    main()
