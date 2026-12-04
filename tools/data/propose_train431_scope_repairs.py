"""Build a review-only proposal for four source-scope/alias repairs in the TRAIN handoff."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
HANDOFF = ROOT / "reports/train432-pretrain-v1/07-audited-stop-handoff"
REVIEWED = V3 / "03-reviewed-training-data/train.jsonl"
SOURCE_REGISTRY = ROOT / "reports/missing12-source-revision-bundle-v2/source-files.jsonl"
PAIR_FILE = HANDOFF / "pairs-content-reviewed.jsonl"
TOKENIZER = ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"
OUT = V3 / "02-semantic-repair-proposal-v2"
TARGETS = ("wave6-train-040", "wave6-train-041", "wave6-train-049", "wave8b-035")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build() -> tuple[list[dict], dict]:
    handoff_rows = {r["id"]: r for r in load_jsonl(HANDOFF / "questions-content-reviewed.jsonl")}
    reviewed_rows = {r["id"]: r for r in load_jsonl(REVIEWED)}
    pair_rows = load_jsonl(PAIR_FILE)
    registry = load_jsonl(SOURCE_REGISTRY)
    if any(qid not in handoff_rows or qid not in reviewed_rows for qid in TARGETS):
        raise ValueError("repair_target_missing")
    proposals = []
    for qid in TARGETS:
        source_q = handoff_rows[qid]
        proposed_q = reviewed_rows[qid]
        proposed_positive = proposed_q["candidates"][0]["passage"]
        family = proposed_q["canonical_family"]
        instrument = family.split("::", 1)[0]
        fact_quotes = [f["quote"] for f in proposed_q["required_facts"]]
        matches = []
        for item in registry:
            if item["instrument_id"] != instrument:
                continue
            path = Path(item["original_markdown_path"])
            raw = path.read_bytes()
            if sha(raw) != item["markdown_sha256"]:
                raise ValueError(f"source_registry_hash_mismatch:{item['markdown_path']}")
            text = raw.decode("utf-8")
            head = text.find(proposed_positive.splitlines()[0])
            quote_spans = []
            if head >= 0:
                for quote in fact_quotes:
                    before = len(quote_spans)
                    lines = [line.strip() for line in quote.splitlines() if line.strip()]
                    start = text.find(lines[0], head) if lines else -1
                    end_start = text.find(lines[-1], start) if start >= 0 and lines else -1
                    if end_start >= 0:
                        source_quote = text[start:end_start + len(lines[-1])]
                        if " ".join(source_quote.split()) == " ".join(quote.split()):
                            quote_spans.append((start, end_start + len(lines[-1]), source_quote))
                            continue
                    else:
                        break
                    if len(quote_spans) == before:
                        break
            if len(quote_spans) == len(fact_quotes):
                matches.append((item, path, raw, text, head, quote_spans))
        if len(matches) != 1:
            raise ValueError(f"expected_one_pinned_source_match:{qid}:{len(matches)}")
        item, path, raw, text, start, quote_spans = matches[0]
        end = max(span[1] for span in quote_spans)
        context = text[start:end]
        exact_quotes = [span[2] for span in quote_spans]
        if any(quote not in context for quote in exact_quotes):
            raise ValueError(f"quote_outside_source_context:{qid}")
        negatives = [p for p in pair_rows if p["query_id"] == qid and p["label"] == 0.0]
        proposals.append({
            "query_id": qid,
            "original_query": source_q["query"],
            "proposed_query": proposed_q["query"],
            "original_required_facts": source_q["required_facts"],
            "proposed_required_facts": proposed_q["required_facts"],
            "original_positive_passage": source_q.get("positive_passage") or source_q.get("positive", {}).get("passage") or source_q["candidates"][0].get("passage"),
            "proposed_source_context": context,
            "proposed_source_context_sha256": sha(context.encode("utf-8")),
            "source_id": item["source_id"], "source_path": item["original_markdown_path"],
            "source_file_sha256": item["markdown_sha256"],
            "source_char_start": start, "source_char_end": end,
            "source_quotes": exact_quotes,
            "proposed_negative_passages": [p["passage"] for p in negatives],
            "prior_proposal_input_sha256": sha(json.dumps(proposed_q, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")),
            "handoff_record_sha256": sha(json.dumps(source_q, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")),
            "review_required": ["query scope", "all required facts", "exact source context", "every retained negative under revised scope"],
            "admission_status": "PROPOSAL_NOT_REVIEWED_NOT_ADMITTED",
        })
    summary = {
        "schema": "train431-scope-repair-proposal-v1", "proposals": len(proposals),
        "targets": list(TARGETS), "all_source_quotes_exact": True,
        "provider_calls": 0, "train_admitted": False,
        "model_training_authorized": False, "current_law_certified": False,
    }
    return proposals, summary


def main() -> None:
    proposals, summary = build()
    write_stage(OUT, {"proposals.jsonl": proposals, "summary.json": summary},
                schema="train431-scope-repair-proposal-v1",
                inputs=[HANDOFF / "manifest.json", HANDOFF / "questions-content-reviewed.jsonl", PAIR_FILE,
                        REVIEWED, SOURCE_REGISTRY, TOKENIZER, Path(__file__)], passed=False)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
