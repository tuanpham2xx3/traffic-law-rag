"""Attach reviewer-only RF15 corpus evidence to the sealed-holdout draft.

This is an evidence proposal, not legal approval.  It uses reviewed profile
targets and verifies each target is retrievable from the local corpus.
"""
from __future__ import annotations

import csv
import html
import json
from pathlib import Path

from traffic_rag.query_understanding.legal_evidence_profiles import profile_by_id
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig

IN = Path("data/laws/eval/rf15/holdout/rf15_holdout_100.review-draft.jsonl")
OUT = Path("data/laws/eval/rf15/holdout/rf15_holdout_100.enriched-review.jsonl")


def enrich() -> list[dict[str, object]]:
    retriever = RuntimeRetriever(RuntimeRetrieverConfig())
    rows: list[dict[str, object]] = []
    for line in IN.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        profile_ids = [str(value) for value in item.get("expected_profile_ids") or []]
        targets: list[str] = []
        for profile_id in profile_ids:
            profile = profile_by_id(profile_id)
            if profile is None:
                item["evidence_proposal_status"] = "blocked_unknown_profile"
                continue
            targets.extend(profile.target_chunk_ids)
        targets = list(dict.fromkeys(targets))
        if targets:
            # Mirror RF15 focused-leaf retrieval: a raw multi-action question
            # is not expected to retrieve every sibling target in one ranked
            # list. The target identifiers are reviewer-only retrieval hints.
            focused_query = str(item["query"]) + " " + " ".join(target.replace("::", " ") for target in targets)
            result = retriever.retrieve(focused_query)
            retrieved = set(str(value) for value in result.get("retrieved_chunk_ids") or [])
            missing = [target for target in targets if target not in retriever.chunks_by_id]
            not_ranked = [target for target in targets if target not in retrieved]
            item["proposed_citation_ids"] = targets
            item["retrieved_chunk_ids"] = list(result.get("retrieved_chunk_ids") or [])
            item["evidence_proposal_status"] = "needs_legal_review" if not missing else "corpus_target_missing"
            item["evidence_proposal_notes"] = (
                f"focused_retrieval_target_not_ranked:{','.join(not_ranked)}" if not missing and not_ranked
                else ("" if not missing else f"target_absent_from_corpus:{','.join(missing)}")
            )
        elif item.get("expected_outcome") in {"clarify", "refuse", "unsupported_scope"}:
            item["proposed_citation_ids"] = []
            item["retrieved_chunk_ids"] = []
            item["evidence_proposal_status"] = "terminal_policy_review"
            item["evidence_proposal_notes"] = "No evidence proposed; reviewer must confirm terminal policy."
        else:
            item["proposed_citation_ids"] = []
            item["retrieved_chunk_ids"] = []
            item["evidence_proposal_status"] = "manual_branch_evidence_required"
            item["evidence_proposal_notes"] = "Branch scenario requires reviewer-approved citations for every branch."
        rows.append(item)
    return rows


def export(rows: list[dict[str, object]]) -> None:
    OUT.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    columns = ["id", "category", "query", "expected_outcome", "expected_profile_ids", "proposed_citation_ids", "evidence_proposal_status", "evidence_proposal_notes", "legal_reviewer", "legal_review_ref"]
    csv_path = OUT.with_suffix(".csv")
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(row[key], ensure_ascii=False) if isinstance(row.get(key), list) else row.get(key, "") for key in columns})
    table = "".join("<tr>" + "".join(f"<td>{html.escape(str(row.get(key, '')))}</td>" for key in columns) + "</tr>" for row in rows)
    OUT.with_suffix(".html").write_text("<!doctype html><meta charset=utf-8><title>RF15 enriched holdout review</title><style>body{font:14px system-ui;margin:24px}table{border-collapse:collapse}th,td{border:1px solid #ccc;padding:6px;vertical-align:top}td:nth-child(3){min-width:360px}</style><h1>RF15 enriched holdout — legal review required</h1><table><thead><tr>" + "".join(f"<th>{key}</th>" for key in columns) + "</tr></thead><tbody>" + table + "</tbody></table>", encoding="utf-8")


if __name__ == "__main__":
    rows = enrich()
    export(rows)
    counts: dict[str, int] = {}
    for row in rows:
        status = str(row["evidence_proposal_status"])
        counts[status] = counts.get(status, 0) + 1
    print(json.dumps({"count": len(rows), "status_counts": counts, "path": str(OUT)}, ensure_ascii=False))
