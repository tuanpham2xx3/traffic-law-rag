"""Create a corrected, immutable source-relative revision for wave 7.

Q008 previously cited only the paragraph lead-in while its fact described item e).
This revision binds the question and quote to the exact item-e passage in the
already hash-pinned ND-151 source and physical PDF receipt.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.amendment_train_promotion import _verify_manifest

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
SOURCE = H / "source-relative-question-wave-v7-source-aligned-v10"
OUT = H / "source-relative-question-wave-v7-source-aligned-v11"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
TOKENIZER_SHA = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> dict:
    if OUT.exists():
        raise FileExistsError(OUT)
    errors = _verify_manifest(ROOT, ROOT / SOURCE)
    if errors:
        raise ValueError({"source_manifest_errors": errors})
    if sha(TOKENIZER) != TOKENIZER_SHA:
        raise ValueError("tokenizer_hash_mismatch")

    questions = read_jsonl(ROOT / SOURCE / "questions.jsonl")
    receipts = read_jsonl(ROOT / SOURCE / "page-review-receipts.jsonl")
    by_id = {r["question_id"]: r for r in receipts}
    if len(questions) != 50 or len(by_id) != 50:
        raise ValueError("expected_50_questions_and_pdf_receipts")

    row = next(r for r in questions if r["id"] == "wave6-train-008")
    passage = "e) Những nguy hiểm, hậu quả khi không tuân thủ quy định an toàn giao thông đường bộ."
    fact = "Nội dung giáo dục an toàn giao thông cho trẻ em tại cơ sở giáo dục mầm non bao gồm những nguy hiểm và hậu quả khi không tuân thủ quy định an toàn giao thông đường bộ."
    if passage not in (ROOT / row["source"]["source_md"]).read_text(encoding="utf-8"):
        raise ValueError("q008_item_e_not_in_hash_pinned_source")
    row["source"]["passage"] = passage
    row["source"]["passage_sha256"] = sha_bytes(passage.encode("utf-8"))
    row["required_facts"] = [{"fact": fact, "quote": passage}]
    row["source"]["chunk_id"] = "ND-151-2024-PART1::dieu_4::khoan_1::diem_e::0022::source-aligned-v7"
    row["source_review_state"] = "PASS_EXACT_ITEM_E_SOURCE_AND_PDF"

    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")
    for question in questions:
        encoded = tokenizer.encode(question["query"], question["source"]["passage"])
        passage_positions = [i for i, sequence in enumerate(encoded.sequence_ids) if sequence == 1]
        if not passage_positions:
            raise ValueError(f"pair384_passage_missing:{question['id']}")
        visible_end = max(encoded.offsets[i][1] for i in passage_positions)
        visible = question["source"]["passage"][:visible_end]
        if visible != question["source"]["passage"] or len(encoded.ids) > 384:
            raise ValueError(f"pair384_failed:{question['id']}")
        question["pair_tokens"] = len(encoded.ids)
        question["pair_limit"] = 384
        if any(f["quote"] not in visible for f in question["required_facts"]):
            raise ValueError(f"quote_not_visible:{question['id']}")

    OUT_ABS = ROOT / OUT
    OUT_ABS.mkdir(parents=True)
    qpath = OUT_ABS / "questions.jsonl"
    qpath.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in questions), encoding="utf-8", newline="\n")
    rpath = ROOT / SOURCE / "page-review-receipts.jsonl"
    (OUT_ABS / "page-review-receipts.jsonl").write_bytes(rpath.read_bytes())
    summary = {
        "schema": "source-relative-question-wave-v7-source-aligned-v1",
        "revision": OUT.name,
        "question_rows": 50,
        "source_aligned_rows": 50,
        "pdf_verified_rows": 50,
        "semantic_correction": "Q008 now uses the exact item-e passage describing dangers and consequences; the previous paragraph lead-in was insufficient evidence.",
        "q008_source_page": 3,
        "provider_calls": 0,
        "train_admitted": False,
        "whole_source_documents_approved": False,
        "current_law_certified": False,
    }
    spath = OUT_ABS / "summary.json"
    spath.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    inputs = [ROOT / SOURCE / "questions.jsonl", ROOT / SOURCE / "page-review-receipts.jsonl", ROOT / SOURCE / "manifest.json", TOKENIZER]
    manifest = {
        "schema": "source-relative-question-wave-v7-source-aligned-manifest-v1",
        "inputs": {str(p.resolve()): sha(p) for p in inputs},
        "outputs": {p.name: sha(p) for p in OUT_ABS.iterdir() if p.is_file()},
        "train_admitted": False,
    }
    (OUT_ABS / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
