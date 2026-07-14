"""Export the RF15 v2 review draft as reviewer-friendly CSV and HTML.

The export deliberately keeps every legal-review field editable but blank when
the draft is unreviewed. It never promotes or changes the runnable contract.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DRAFT_FIXTURE = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl"
DRAFT = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.review-draft.jsonl"
OUT_CSV = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.review.csv"
OUT_HTML = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.review.html"

FIELDS = (
    "id", "category", "query", "template_family", "split_group", "split_strategy", "expected_outcome", "expected_completion", "expected_applicability", "expected_terminal_disposition", "expected_required_evidence", "expected_policy_reason", "source_verdict_scope", "supported_branch_axis",
    "source_document_ids", "source_chunk_ids", "negative_retrieval_basis", "proposed_mode", "expected_route",
    "policy_reason", "action_occurrences", "profile_ids", "citation_ids",
    "validity_required", "contract_expected_outcome", "source_verdict",
    "review_decision", "reviewer", "review_ref", "review_notes",
)


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return str(value)


def flatten(row: dict[str, Any], fixture: dict[str, Any]) -> dict[str, str]:
    proposed = dict(row.get("proposed_contract") or {})
    route = dict(proposed.get("route_contract") or {})
    evidence = dict(proposed.get("evidence_contract") or {})
    outcome = dict(proposed.get("outcome_contract") or {})
    review = dict(row.get("legal_review") or {})
    basis = dict(row.get("candidate_source_basis") or {})
    return {
        "id": _text(row.get("id")), "category": _text(fixture.get("category")),
        "query": _text(fixture.get("query")), "expected_outcome": _text(fixture.get("expected_outcome")),
        "template_family": _text(fixture.get("template_family")), "split_group": _text(fixture.get("split_group")), "split_strategy": _text(fixture.get("split_strategy")),
        "expected_completion": _text(fixture.get("expected_completion")),
        "expected_applicability": _text(fixture.get("expected_applicability")),
        "expected_terminal_disposition": _text(fixture.get("expected_terminal_disposition")),
        "expected_required_evidence": _text(fixture.get("expected_required_evidence")),
        "source_verdict_scope": _text(fixture.get("source_verdict_scope")),
        "supported_branch_axis": _text(fixture.get("supported_branch_axis")),
        "expected_policy_reason": _text(fixture.get("expected_policy_reason")),
        "source_document_ids": _text(basis.get("document_ids")),
        "source_chunk_ids": _text(basis.get("chunk_ids")), "negative_retrieval_basis": _text(fixture.get("negative_retrieval_basis")), "proposed_mode": _text(proposed.get("mode")),
        "expected_route": _text(route.get("expected_route")), "policy_reason": _text(route.get("policy_reason")),
        "action_occurrences": _text(route.get("required_action_occurrences")),
        "profile_ids": _text(evidence.get("profile_ids")), "citation_ids": _text(evidence.get("citation_ids")),
        "validity_required": _text(evidence.get("validity_required")),
        "contract_expected_outcome": _text(outcome.get("expected_outcome")),
        "source_verdict": _text(outcome.get("source_verdict")),
        "review_decision": _text(review.get("decision")), "reviewer": _text(review.get("reviewer")),
        "review_ref": _text(review.get("review_ref")), "review_notes": _text(review.get("notes")),
    }


def _page(rows: list[dict[str, str]]) -> str:
    body = "\n".join(
        "<tr data-category=\"{category}\" data-status=\"{status}\">{cells}</tr>".format(
            category=html.escape(row["category"], quote=True),
            status=html.escape(row["review_decision"] or "pending", quote=True),
            cells="".join(f"<td>{html.escape(row[field])}</td>" for field in FIELDS),
        ) for row in rows
    )
    headers = "".join(f"<th>{html.escape(field)}</th>" for field in FIELDS)
    counts = Counter(row["review_decision"] or "pending" for row in rows)
    summary = " · ".join(f"{html.escape(key)}: {value}" for key, value in sorted(counts.items()))
    return f"""<!doctype html>
<html lang=\"vi\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">
<title>RF15 v2 — Legal Contract Review</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#172033;background:#f8fafc}} h1{{margin-bottom:4px}} .note{{color:#4b5563;max-width:1100px}} .tools{{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0}} input,select{{padding:8px;border:1px solid #cbd5e1;border-radius:6px;background:white}} .count{{font-weight:600}} .table-wrap{{overflow:auto;background:white;border:1px solid #dbe3ee;border-radius:8px}} table{{border-collapse:collapse;min-width:2500px;font-size:13px}} th{{position:sticky;top:0;background:#0f172a;color:white;text-align:left;padding:9px;white-space:nowrap}} td{{padding:8px;border-bottom:1px solid #e5e7eb;vertical-align:top;max-width:420px;white-space:pre-wrap;word-break:break-word}} tr:nth-child(even){{background:#f8fafc}} tr[data-status=\"pending\"] td:nth-last-child(-n+4){{background:#fff7ed}} tr[data-status=\"approved\"] td:nth-last-child(-n+4){{background:#ecfdf5}} tr[data-status=\"rejected\"] td:nth-last-child(-n+4){{background:#fef2f2}}
</style></head><body>
<h1>RF15 v2 — Legal execution-contract review</h1>
<p class=\"note\">Nguồn là draft không-runnable. Điền/sửa các cột review trong CSV; sau đó chuyển lại thành review-draft JSONL trước khi promotion. HTML này chỉ để đọc và lọc.</p>
<p class=\"count\">{len(rows)} cases · {summary}</p>
<div class=\"tools\"><input id=\"search\" placeholder=\"Tìm ID, câu hỏi, citation…\" size=\"36\"><select id=\"category\"><option value=\"\">Mọi nhóm</option>{''.join(f'<option>{html.escape(c)}</option>' for c in sorted(set(row['category'] for row in rows)))}</select><select id=\"status\"><option value=\"\">Mọi trạng thái</option><option>pending</option><option>approved</option><option>rejected</option></select><span id=\"visible\"></span></div>
<div class=\"table-wrap\"><table id=\"cases\"><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div>
<script>const rows=[...document.querySelectorAll('#cases tbody tr')],q=document.querySelector('#search'),c=document.querySelector('#category'),s=document.querySelector('#status'),v=document.querySelector('#visible');function apply(){{let n=0;rows.forEach(r=>{{const ok=(!q.value||r.innerText.toLowerCase().includes(q.value.toLowerCase()))&&(!c.value||r.dataset.category===c.value)&&(!s.value||r.dataset.status===s.value);r.hidden=!ok;n+=ok}});v.textContent=`Hiển thị ${{n}} case`}}[q,c,s].forEach(x=>x.addEventListener('input',apply));apply();</script>
</body></html>"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=DRAFT_FIXTURE)
    parser.add_argument("--draft", type=Path, default=DRAFT)
    parser.add_argument("--csv", type=Path, default=OUT_CSV)
    parser.add_argument("--html", type=Path, default=OUT_HTML)
    args = parser.parse_args(argv)
    fixtures = [json.loads(line) for line in args.fixture.read_text(encoding="utf-8").splitlines() if line.strip()]
    fixture_by_id = {str(item["id"]): item for item in fixtures}
    drafts = [json.loads(line) for line in args.draft.read_text(encoding="utf-8").splitlines() if line.strip()]
    missing = [str(item.get("id")) for item in drafts if str(item.get("id")) not in fixture_by_id]
    if missing:
        raise ValueError(f"draft rows not found in fixture: {','.join(missing[:5])}")
    rows = [flatten(item, fixture_by_id[str(item["id"])]) for item in drafts]
    with args.csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
    args.html.write_text(_page(rows), encoding="utf-8")
    print(json.dumps({"rows": len(rows), "csv": str(args.csv), "html": str(args.html)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
