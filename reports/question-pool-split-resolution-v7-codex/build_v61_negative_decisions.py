from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
V56 = ROOT / "reports/question-pool-negative-remine-v56-codex"
V60 = HERE / "negative-shortlist-v60.jsonl"
TOKENIZER = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")

PICKS = {
    "coverage_5bf3ebf277c48b86": [
        "ND-156-2024::dieu_29::khoan_2::0164",
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
    ],
    "coverage_79fd41ef083731ed": [
        "ND-151-2024-PART1::dieu_13::khoan_1::diem_a::0144",
        "ND-184-2025-PART1::dieu_28::khoan_7::0427",
    ],
    "coverage_85d9145161926ff1": [
        "ND-156-2024::dieu_29::khoan_1::0135",
        "TT-12-2025-BCA-PART1::dieu_21::khoan_3::diem_b::0176",
    ],
    "coverage_9354827f4f107409": [
        "TT-12-2025-BXD-PART1::dieu_16::khoan_2::diem_c::0102",
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
    ],
    "s500_0039": [
        "ND-156-2024::dieu_29::0128",
        "ND-184-2025-PART1::dieu_28::khoan_7::0427",
    ],
    "s500_0180": [
        "ND-156-2024::dieu_29::khoan_1::0135",
        "ND-151-2024-PART1::dieu_13::khoan_1::diem_a::0144",
    ],
    "s500_0223": [
        "ND-156-2024::dieu_29::khoan_1::0135",
        "ND-184-2025-PART1::dieu_28::khoan_7::0427",
    ],
    "s500_0239": [
        "ND-156-2024::dieu_29::khoan_2::0164",
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
    ],
    "s500_0283": [
        "TT-12-2025-BCA-PART1::dieu_21::khoan_3::diem_b::0176",
        "ND-156-2024::dieu_29::0128",
    ],
    "s500_0348": [
        "ND-151-2024-PART1::dieu_13::khoan_1::diem_a::0144",
        "ND-184-2025-PART1::dieu_28::khoan_7::0427",
    ],
    "s500_0488": [
        "ND-156-2024::dieu_29::khoan_2::0164",
        "TT-12-2025-BXD-PART1::dieu_16::khoan_2::diem_c::0102",
    ],
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_text(text: str) -> str:
    return sha_bytes(text.encode("utf-8"))


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def capture(tokenizer: Tokenizer, query: str, passage: str) -> dict:
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=384)
    encoded = tokenizer.encode(query, passage)
    ends = {
        seq: max((end for got, (_, end) in zip(encoded.sequence_ids, encoded.offsets) if got == seq), default=0)
        for seq in (0, 1)
    }
    return {
        "pair_tokens": len(encoded.ids),
        "query_complete": ends[0] == len(query),
        "query_visible_end": ends[0],
        "passage_visible_end": ends[1],
        "query_visible": query[: ends[0]],
        "passage_visible": passage[: ends[1]],
        "pair_token_ids": list(encoded.ids),
        "sequence_ids": list(encoded.sequence_ids),
        "offsets": [list(x) for x in encoded.offsets],
    }


def reason_for(question_id: str, candidate_id: str) -> str:
    if candidate_id.startswith("ND-156-2024"):
        topic = "auction of vehicle license plates or the auction information system"
    elif candidate_id.startswith("ND-184-2025"):
        topic = "an immigration information request form"
    elif candidate_id.startswith("ND-151-2024"):
        topic = "updates to the road traffic database"
    elif candidate_id.startswith("TT-12-2025-BCA"):
        topic = "driver-license application processing"
    elif candidate_id.startswith("TT-12-2025-BXD"):
        topic = "cargo-height limits for open-bed trucks"
    else:
        raise ValueError("unreviewed_candidate_topic:" + candidate_id)
    return (f"Codex reviewed the exact runtime-visible passage: it concerns {topic}; "
            "it does not state or establish any of this question's required facts. "
            "No required fact is supported, even partially, and the label is limited "
            "to this visible passage and source-relative question.")


def main():
    shortlist = {r["question_id"]: r for r in jl(V60)}
    candidate_map = {}
    for q in jl(V56 / "candidate-shortlist.jsonl"):
        for c in q["candidates"]:
            candidate_map[c["chunk_id"]] = c
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tok_hash = sha(TOKENIZER)
    decisions = []
    for question_id, chunk_ids in sorted(PICKS.items()):
        q = shortlist[question_id]
        if len(chunk_ids) != 2 or len(set(chunk_ids)) != 2:
            raise ValueError("negative_floor_not_distinct:" + question_id)
        for ordinal, chunk_id in enumerate(chunk_ids, start=1):
            c = candidate_map.get(chunk_id)
            if not c:
                raise ValueError(f"candidate_not_in_verified_union:{question_id}:{chunk_id}")
            if c.get("train_admitted") is not True or c.get("split") != "train":
                raise ValueError("candidate_not_currently_admitted:" + chunk_id)
            if c["canonical_family"] == q["canonical_family"]:
                raise ValueError("candidate_same_family:" + chunk_id)
            if c["canonical_family"].split("::", 1)[0] == q["canonical_family"].split("::", 1)[0]:
                raise ValueError("candidate_same_document:" + chunk_id)
            visible = capture(tokenizer, q["query"], c["text"])
            if visible["pair_tokens"] > 384 or not visible["query_complete"]:
                raise ValueError(f"pair384_visibility_fail:{question_id}:{chunk_id}")
            reason = reason_for(question_id, chunk_id)
            decisions.append({
                "question_id": question_id,
                "question_split_disposition_sha256": q["question_split_disposition_sha256"],
                "positive_chunk_id": q["positive_chunk_id"],
                "positive_body_sha256": q["positive_body_sha256"],
                "canonical_family": q["canonical_family"],
                "source_group_id": q["source_group_id"],
                "query": q["query"],
                "query_sha256": sha_text(q["query"]),
                "required_facts": q["required_facts"],
                "fact_content_sha256": sha_text(json.dumps(q["required_facts"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))),
                "candidate_id": f"{question_id}::codex-split-v7::{ordinal}",
                "chunk_id": chunk_id,
                "candidate_canonical_family": c["canonical_family"],
                "candidate_source_group_id": c["source_group_id"],
                "candidate_body_sha256": c["body_sha256"],
                "source_revision_sha256": c["source_revision_sha256"],
                "source_md": c["source_md"],
                "page_start": c["page_start"],
                "page_end": c["page_end"],
                "source_decision_sha256": c["decision_sha256"],
                "candidate_visible_sha256": sha_text(visible["passage_visible"]),
                "candidate_visible_chars": visible["passage_visible_end"],
                "query_visible_sha256": sha_text(visible["query_visible"]),
                "query_complete": visible["query_complete"],
                "passage_visible_end": visible["passage_visible_end"],
                "candidate_passage_visible": visible["passage_visible"],
                "pair_tokens": visible["pair_tokens"],
                "pair_token_ids": visible["pair_token_ids"],
                "sequence_ids": visible["sequence_ids"],
                "offsets": visible["offsets"],
                "tokenizer_sha256": tok_hash,
                "label": "negative",
                "support": "none",
                "supported_fact_indices": [],
                "uncertain": False,
                "needs_external_context": False,
                "evidence_quotes": [],
                "reason": reason,
                "reviewer": "Codex /root",
                "provider_calls": 0,
                "train_admitted": False,
            })

    out = HERE / "codex-negative-decisions-v61.jsonl"
    out.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in decisions), encoding="utf-8")
    summary = {
        "schema": "question-pool-codex-negative-decisions-v61",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "decision_count": len(decisions),
        "question_count": len({d["question_id"] for d in decisions}),
        "all_candidates_from_verified_v56_admitted_union": True,
        "pair384_count": sum(d["pair_tokens"] <= 384 and d["query_complete"] for d in decisions),
        "train_admitted": False,
        "limitations": [
            "These are Codex decisions, not independent second-reviewer receipts.",
            "They remain proposals until the controller consumes this exact revision and the independent semantic audit gate passes.",
            "The 25 external-dependency split quarantine rows remain untouched.",
        ],
    }
    (HERE / "summary-v61.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": summary["schema"] + "-manifest",
        "inputs": {
            str((V56 / "manifest.json").relative_to(ROOT)): sha(V56 / "manifest.json"),
            str((V56 / "candidate-shortlist.jsonl").relative_to(ROOT)): sha(V56 / "candidate-shortlist.jsonl"),
            str(V60.relative_to(ROOT)): sha(V60),
            str((HERE / "manifest-v60.json").relative_to(ROOT)): sha(HERE / "manifest-v60.json"),
            str((HERE / "duplicate-dispositions-v60.jsonl").relative_to(ROOT)): sha(HERE / "duplicate-dispositions-v60.jsonl"),
            str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__).resolve()),
            str((HERE / "build_v60_negative_shortlist.py").relative_to(ROOT)): sha(HERE / "build_v60_negative_shortlist.py"),
            str((HERE / "build_v59.py").relative_to(ROOT)): sha(HERE / "build_v59.py"),
            str(TOKENIZER): tok_hash,
        },
        "outputs": {out.name: sha(out), "summary-v61.json": sha(HERE / "summary-v61.json")},
        "provider_calls": 0,
        "train_admitted": False,
    }
    (HERE / "manifest-v61.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
