"""Bind wave-v7 exact source excerpts to fresh chunk/split evidence.

Creates a draft TRAIN packet only. Admission remains false until zero-fact
negatives and the protected-scope/split audit pass.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.source_relative_negative_wave import TOKENIZER_SHA, pair_visible

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
SOURCE = H / "source-relative-question-wave-v7-source-aligned-v11"
ELIGIBILITY = H / "source-relative-authoring-eligibility-v2"
CHUNKS_V2 = H / "train-chunk-revision-v2"
SPLIT_V2 = H / "train-split-v2"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
OUT = H / "source-relative-question-wave-v7-train-packet-v2"


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows), encoding="utf-8", newline="\n")


def render_html(rows: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    e = html.escape
    cards = []
    for row in rows:
        positive = row["candidates"][0]
        facts = "".join(f"<li><b>Fact:</b> {e(f['fact'])}<details><summary>Quote</summary><pre>{e(f['quote'])}</pre></details></li>" for f in row["required_facts"])
        cards.append(f"<article><h2>{e(row['id'])} · {e(row['canonical_family'])}</h2><p><b>{e(row['query'])}</b></p><p>{e(row['topic'])} · {positive['pair_tokens']}/384 token · PDF p.{positive['page_start']}-{positive['page_end']}</p><ol>{facts}</ol><details><summary>Positive passage</summary><pre>{e(positive['passage'])}</pre></details></article>")
    return ("<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Wave 7 · TRAIN packet</title><style>body{font:16px/1.55 system-ui,sans-serif;max-width:1000px;margin:28px auto;padding:0 18px;background:#f4f7f8;color:#18313b}article{background:white;border:1px solid #cedbdd;border-radius:12px;padding:20px;margin:16px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f6f7;padding:14px;border-radius:8px}summary{cursor:pointer}</style>"
            f"<h1>Wave v7 — kiểm evidence trước admission</h1><p>{summary['question_rows']} câu; {summary['positive_rows']} positives source-bound; negatives: chưa có; TRAIN admission: 0.</p>"
            + "".join(cards) + "</html>\n")


def main() -> dict[str, Any]:
    if OUT.exists():
        raise FileExistsError(OUT)
    for folder in (SOURCE, ELIGIBILITY, CHUNKS_V2, SPLIT_V2):
        errors = _verify_manifest(ROOT, ROOT / folder)
        if errors:
            raise ValueError({"input_manifest_errors": str(folder), "errors": errors})
    if sha(TOKENIZER) != TOKENIZER_SHA:
        raise ValueError("tokenizer_sha_mismatch")

    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")
    questions = read_jsonl(SOURCE / "questions.jsonl")
    receipts = {r["question_id"]: r for r in read_jsonl(SOURCE / "page-review-receipts.jsonl")}
    eligible = {r["canonical_family"]: r for r in read_jsonl(ELIGIBILITY / "eligible-authoring-families.jsonl")}
    blocked = {r["canonical_family"] for r in read_jsonl(ELIGIBILITY / "blocked-families.jsonl")}
    chunks = {r["chunk_id"]: r for r in read_jsonl(CHUNKS_V2 / "chunks.jsonl")}
    split_rows = read_json(SPLIT_V2 / "split-decisions.json")
    split_by_id = {r["chunk_id"]: r for r in split_rows}
    if len(questions) != 50 or len(receipts) != 50 or len(split_by_id) != len(split_rows):
        raise ValueError("wave7_row_count_or_duplicate_split_id")

    positives: list[dict[str, Any]] = []
    independent_reviews: list[dict[str, Any]] = []
    chunk_additions: list[dict[str, Any]] = []
    updated_split = [dict(r) for r in split_rows]
    replacement_by_old: dict[str, tuple[str, str, dict[str, Any]]] = {}
    seen_families: set[str] = set()
    for q in questions:
        qid = q["id"]
        # Page markers are provenance, not text for a reranker passage.
        q["source"]["passage"] = re.sub(r"<!--\s*tc_page:.*?-->", "\n", q["source"]["passage"], flags=re.I | re.S).strip()
        q["source"]["passage_sha256"] = sha_bytes(q["source"]["passage"].encode("utf-8"))
        for fact in q["required_facts"]:
            fact["quote"] = re.sub(r"<!--\s*tc_page:.*?-->", "\n", fact["quote"], flags=re.I | re.S).strip()
        family = q["canonical_family"]
        if family in seen_families or family not in eligible or family in blocked:
            raise ValueError(f"family_eligibility_failure:{qid}:{family}")
        seen_families.add(family)
        source = q["source"]
        receipt = receipts.get(qid)
        if not receipt or not receipt["verdict"].startswith("PASS_") or receipt.get("train_admitted") is not False:
            raise ValueError(f"pdf_receipt_not_pass:{qid}")
        if Path(source["source_md"]).is_absolute():
            source_path = Path(source["source_md"])
        else:
            source_path = ROOT / source["source_md"]
        if not source_path.is_file() or sha(source_path) != source["source_revision_sha256"]:
            raise ValueError(f"source_file_hash_mismatch:{qid}")
        source_text = source_path.read_text(encoding="utf-8")
        norm_source = " ".join(source_text.casefold().split())
        norm_passage = " ".join(source["passage"].casefold().split())
        if norm_passage not in norm_source:
            # Page markers may occur within an excerpt; compare after removing
            # marker comments exactly as the source review uses them.
            norm_source = " ".join(re.sub(r"<!--\s*tc_page:.*?-->", " ", source_text, flags=re.I | re.S).casefold().split())
        if norm_passage not in norm_source:
            raise ValueError(f"passage_not_contiguous_in_exact_source:{qid}")
        visible, token_count = pair_visible(tokenizer, q["query"], source["passage"])
        if visible != source["passage"] or token_count <= 0 or token_count > 384:
            raise ValueError(f"pair384_failed:{qid}")
        for index, fact in enumerate(q["required_facts"]):
            quote_norm = " ".join(fact["quote"].casefold().split())
            visible_norm = " ".join(visible.casefold().split())
            plain = re.sub(r"<!--\s*tc_page:.*?-->", " ", source_text, flags=re.I | re.S)
            source_norm = " ".join(plain.casefold().split())
            if quote_norm not in visible_norm or quote_norm not in source_norm:
                    raise ValueError(f"exact_quote_not_in_visible_source:{qid}:{index}")
        old_id = source["chunk_id"].removesuffix("::source-aligned-v7")
        old_chunk = chunks.get(old_id)
        old_witness = split_by_id.get(old_id)
        if not old_chunk or not old_witness:
            raise ValueError(f"base_chunk_or_exact_split_witness_missing:{qid}:{old_id}")
        if old_witness.get("canonical_family") != family or old_witness.get("split") != "quarantine" or old_witness.get("train_admitted") is not False:
            raise ValueError(f"base_exact_split_state_mismatch:{qid}")
        if source["chunk_id"] != old_id:
            if source["chunk_id"] in split_by_id:
                raise ValueError(f"revised_chunk_id_collision:{qid}")
            chunk = dict(old_chunk)
            chunk.update({
                "chunk_id": source["chunk_id"], "text": source["passage"],
                "enriched_text": source["passage"], "content_hash": "sha256:" + sha_bytes(source["passage"].encode("utf-8")),
                "source_revision_sha256": source["source_revision_sha256"], "source_md": source["source_md"],
                "source_edition": source.get("source_edition"), "page_start": source["page_start"],
                "page_end": source["page_end"], "article_path": source["article_path"],
                "train_admitted": False,
            })
            chunk_additions.append(chunk)
            replacement_by_old[old_id] = (source["chunk_id"], source["source_revision_sha256"], chunk)

        fact_revision = sha_bytes(json.dumps(q["required_facts"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
        positive = {
            **source, "label": "positive", "verified": True, "verified_negative": False,
            "uncertain": False, "supported_fact_indexes": list(range(len(q["required_facts"]))),
            "facts_supported": [True] * len(q["required_facts"]), "fact_revision_sha256": fact_revision,
            "fact_strings": [f["fact"] for f in q["required_facts"]], "query": q["query"],
            "candidate_passage_visible": visible, "pair_tokens": token_count, "pair_limit": 384,
            "source_pdf_sha256": receipt["pdf_sha256"], "source_pdf_page_start": receipt["page_start"],
            "source_pdf_page_end": receipt["page_end"], "source_pdf_receipt_sha256": sha_bytes(json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")),
            "split": "quarantine", "train_admitted": False, "current_law_certified": False,
        }
        positives.append(positive)
        fact_reviews = [{
            "fact_index": i, "fact_sha256": sha_bytes(json.dumps(fact, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")),
            "quote_sha256": sha_bytes(fact["quote"].encode("utf-8")),
            "quote_visible_in_passage": fact["quote"] in visible,
            "quote_exact_in_source_excerpt": fact["quote"] in " ".join(source_text.split()) or fact["quote"] in " ".join(__import__("re").sub(r"<!--\s*tc_page:.*?-->", " ", source_text, flags=__import__("re").I | __import__("re").S).split()),
            "verdict": "PASS_EXACT_SOURCE_FACT_QUOTE",
            "reason": "The required fact is supported by its exact quote in the pair384-visible, PDF-verified source excerpt.",
        } for i, fact in enumerate(q["required_facts"])]
        independent_reviews.append({
            "id": qid, "raw_row_sha256": sha_bytes(json.dumps(q, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")),
            "query_sha256": sha_bytes(q["query"].encode("utf-8")), "required_facts_sha256": fact_revision,
            "source_passage_sha256": sha_bytes(visible.encode("utf-8")), "canonical_family": family,
            "source_revision_sha256": source["source_revision_sha256"], "exact_split_witness_chunk_id": source["chunk_id"],
            "base_split_witness_chunk_id": old_id, "fact_reviews": fact_reviews,
            "pdf_receipt_sha256": positive["source_pdf_receipt_sha256"],
            "verdict": "PASS_SOURCE_RELATIVE_QUESTION_AND_POSITIVE_DRAFT_ONLY",
            "reviewer": "Codex /root", "provider_calls": 0, "train_admitted": False,
            "current_law_certified": False,
        })

    # Replace source-corrected chunk witnesses in a new split revision while
    # preserving every other row and the original split artifact.
    revised_split: list[dict[str, Any]] = []
    for old in updated_split:
        if old["chunk_id"] not in replacement_by_old:
            revised_split.append(old)
            continue
        new_id, source_sha, chunk = replacement_by_old[old["chunk_id"]]
        row = dict(old)
        row.update({"chunk_id": new_id, "source_revision_sha256": source_sha,
                    "source_text_sha256": sha_bytes(chunk["text"].encode("utf-8")),
                    "revision_of_chunk_id": old["chunk_id"], "split_revision": "source-relative-question-wave-v7-train-packet-v2",
                    "split": "quarantine", "train_admitted": False})
        revised_split.append(row)
    if len(revised_split) != len(split_rows) or len({x["chunk_id"] for x in revised_split}) != len(revised_split):
        raise ValueError("revised_split_row_count_or_id_set_invalid")

    drafts = [{
        "id": q["id"], "query": q["query"], "required_facts": q["required_facts"],
        "canonical_family": q["canonical_family"], "topic": q["topic"],
        "intent": "source_relative_answer", "style": "natural_source_bound_question",
        "candidates": [positive], "verdict": "pass_positive_only_pending_negative_and_scope_gates",
        "split": "quarantine", "train_admitted": False, "current_law_certified": False,
        "reviewer": "Codex /root",
    } for q, positive in zip(questions, positives, strict=True)]
    summary = {
        "schema": "source-relative-question-wave-v7-train-packet-v2",
        "gate": "PASS_EXACT_SOURCE_POSITIVES; STOP_NOT_MET_NEGATIVE_AND_PROTECTED_SPLIT_ADMISSION",
        "question_rows": len(questions), "positive_rows": len(positives),
        "source_aligned_rows": len(questions), "pdf_verified_rows": len(questions),
        "new_chunk_rows": len(chunk_additions), "exact_split_rows_rebound": len(replacement_by_old),
        "negative_rows": 0, "current_train_admitted": 0, "current_split": "quarantine",
        "active_v72_question_rows_added": 0, "provider_calls": 0, "reviewer": "Codex /root",
        "complete_source_documents_train_eligible": False, "current_law_certified": False,
        "limitations": ["This packet verifies only the cited source excerpts, not the nine complete source documents or current legal effect.",
                        "No negative candidates have been reviewed; the 50 rows remain quarantined until negative and protected-scope gates pass.",
                        "The V72 controller is unchanged."],
    }
    OUT.mkdir(parents=True)
    write_jsonl(OUT / "questions.jsonl", questions)
    write_jsonl(OUT / "question-independent-reviews.jsonl", independent_reviews)
    write_jsonl(OUT / "positive-candidates.jsonl", positives)
    write_jsonl(OUT / "question-rows-positive-only.jsonl", drafts)
    write_jsonl(OUT / "chunk-additions.jsonl", chunk_additions)
    write_json(OUT / "split-decisions.json", revised_split)
    write_json(OUT / "source-binding-overlay.json", {
        "schema": "source-relative-pdf-verified-excerpt-binding-v1",
        "whole_documents_promoted": False,
        "bindings": [{"canonical_family": q["canonical_family"], "source_md": q["source"]["source_md"],
                      "source_revision_sha256": q["source"]["source_revision_sha256"],
                      "pdf_sha256": receipts[q["id"]]["pdf_sha256"], "page_start": q["source"]["page_start"],
                      "page_end": q["source"]["page_end"], "excerpt_sha256": sha_bytes(q["source"]["passage"].encode("utf-8")),
                      "verified": True, "train_admitted": False} for q in questions],
    })
    write_json(OUT / "summary.json", summary)
    (OUT / "review.html").write_text(render_html(drafts, summary), encoding="utf-8", newline="\n")
    inputs = [SOURCE / "questions.jsonl", SOURCE / "page-review-receipts.jsonl", ELIGIBILITY / "eligible-authoring-families.jsonl",
              ELIGIBILITY / "blocked-families.jsonl", CHUNKS_V2 / "chunks.jsonl", SPLIT_V2 / "split-decisions.json", TOKENIZER,
              Path(__file__).resolve()]
    manifest = {"schema": "source-relative-question-wave-v7-train-packet-manifest-v1",
                "inputs": {str((ROOT / p).resolve() if not p.is_absolute() else p.resolve()): sha(ROOT / p if not p.is_absolute() else p) for p in inputs},
                "outputs": {p.name: sha(p) for p in OUT.iterdir() if p.is_file()}, "train_admitted": False}
    write_json(OUT / "manifest.json", manifest)
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
