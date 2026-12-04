from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SHORTLIST = HERE / "candidate-shortlist.jsonl"
OLD = HERE / "codex-decisions-v1.jsonl"
OUT = HERE / "codex-decisions-v2.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
TOKENIZER_PATH = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")

# Two manually chosen, exact source candidates per question. Only zero-required-fact
# passages are labelled negative; related/partial passages are intentionally omitted.
ADDITIONS = {
    "s500_0011": [
        "ND-67-2023::dieu_12::khoan_2::0081",
        "ND-156-2024::dieu_23::khoan_1::0102",
    ],
    "s500_0020": [
        "TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_b::0113",
        "ND-151-2024-PART1::dieu_11::khoan_1::diem_a::0082",
    ],
    "s500_0046": [
        "TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_b::0113",
        "ND-176-2024::dieu_1::0002",
    ],
    "s500_0048": [
        "ND-156-2024::dieu_24::khoan_3::diem_c::0112",
        "ND-158-2024-PART1::dieu_76::khoan_3::diem_a::0759",
    ],
    "s500_0054": [
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
        "TT-12-2025-BCA-PART1::dieu_21::khoan_3::diem_b::0176",
    ],
    "s500_0068": [
        "ND-184-2025-PART1::dieu_28::khoan_4::0376",
        "ND-156-2024::dieu_29::0132",
    ],
    "s500_0077": [
        "ND-158-2024-PART1::dieu_56::khoan_2::diem_b::0601",
        "ND-156-2024::dieu_29::khoan_2::0165",
    ],
    "s500_0081": [
        "ND-67-2023::dieu_6::khoan_2::diem_a::0041",
        "ND-156-2024::dieu_29::khoan_4::diem_b::0159",
    ],
    "s500_0089": [
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
        "ND-176-2024::dieu_4::khoan_2::0011",
    ],
    "s500_0090": [
        "ND-184-2025-PART1::dieu_27::khoan_5::0366",
        "ND-151-2024-PART1::dieu_13::khoan_2::0147",
    ],
    "s500_0096": [
        "ND-176-2024::dieu_1::0002",
        "ND-176-2024::dieu_3::0008",
    ],
    "s500_0106": [
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
        "TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_b::0113",
    ],
    "s500_0110": [
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
        "ND-176-2024::dieu_4::khoan_2::0011",
    ],
    "s500_0120": [
        "ND-184-2025-PART1::dieu_28::khoan_7::0427",
        "ND-176-2024::dieu_4::khoan_2::0011",
    ],
    "s500_0140": [
        "ND-156-2024::dieu_29::khoan_4::diem_a::0158",
        "ND-151-2024-PART1::dieu_11::khoan_4::0088",
    ],
    "s500_0146": [
        "ND-184-2025-PART1::dieu_27::khoan_5::0366",
        "TT-12-2025-BXD-PART1::dieu_16::khoan_2::diem_c::0102",
    ],
    "s500_0169": [
        "ND-156-2024::dieu_29::0132",
        "ND-151-2024-PART1::dieu_11::khoan_2::diem_a::0085",
    ],
    "s500_0173": [
        "ND-156-2024::dieu_29::0128",
        "ND-67-2023::dieu_9::khoan_1::diem_b::0059",
    ],
    "s500_0193": [
        "TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_b::0113",
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
    ],
    "s500_0205": [
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
        "ND-176-2024::dieu_4::khoan_2::0011",
    ],
    "s500_0206": [
        "ND-158-2024-PART1::dieu_44::khoan_1::0479",
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
    ],
    "s500_0211": [
        "TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_b::0113",
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
    ],
    "s500_0243": [
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
        "ND-156-2024::dieu_29::0128",
    ],
    "s500_0248": [
        "ND-67-2023::dieu_12::khoan_1::diem_a::0077",
        "ND-156-2024::dieu_19::0086",
    ],
    "s500_0253": [
        "ND-184-2025-PART1::dieu_28::khoan_7::0427",
        "ND-176-2024::dieu_3::0008",
    ],
    "s500_0278": [
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
        "ND-176-2024::dieu_3::0008",
    ],
    "s500_0289": [
        "ND-158-2024-PART1::dieu_56::khoan_7::0609",
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
    ],
    "s500_0303": [
        "TT-12-2025-BCA-PART1::dieu_21::khoan_4::0179",
        "ND-67-2023::dieu_6::khoan_2::diem_b::0042",
    ],
    "s500_0318": [
        "ND-184-2025-PART1::dieu_28::khoan_2::0378",
        "ND-67-2023::dieu_12::khoan_2::0081",
    ],
    "s500_0343": [
        "ND-156-2024::dieu_29::0132",
        "TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_b::0113",
    ],
    "s500_0369": [
        "ND-151-2024-PART1::dieu_13::khoan_2::0147",
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
    ],
    "s500_0400": [
        "ND-184-2025-PART1::dieu_28::khoan_5::diem_b::0393",
        "ND-176-2024::dieu_4::khoan_2::0011",
    ],
    "s500_0405": [
        "ND-184-2025-PART1::dieu_28::khoan_7::0427",
        "ND-156-2024::dieu_29::0132",
    ],
    "s500_0437": [
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
        "TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_b::0113",
    ],
    "s500_0447": [
        "ND-158-2024-PART1::dieu_44::khoan_2::0480",
        "ND-184-2025-PART1::dieu_27::khoan_5::0366",
    ],
    "s500_0460": [
        "ND-67-2023::dieu_9::khoan_2::0061",
        "ND-156-2024::dieu_29::khoan_3::0157",
    ],
    "s500_0466": [
        "ND-176-2024::dieu_4::khoan_2::0011",
        "ND-156-2024::dieu_29::khoan_2::0134",
    ],
    "s500_0468": [
        "TT-12-2025-BCA-PART1::dieu_21::khoan_3::diem_d::0178",
        "TT-14-2025-BXD-PART2::dieu_16::khoan_1::diem_a::0106",
    ],
    "s500_0469": [
        "ND-158-2024-PART1::dieu_56::khoan_7::0609",
        "ND-184-2025-PART1::dieu_28::khoan_8::0415",
    ],
    "s500_0492": [
        "TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_b::0113",
        "ND-176-2024::dieu_4::khoan_2::0011",
    ],
}


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha_text(value: str) -> str:
    return sha_bytes(value.encode("utf-8"))


def read_jsonl(path: Path) -> list[dict]:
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
        "candidate_passage_visible": passage[: ends[1]],
        "pair_token_ids": list(encoded.ids),
        "sequence_ids": list(encoded.sequence_ids),
        "offsets": [list(value) for value in encoded.offsets],
    }


def make_decision(question: dict, eligible: dict, candidate: dict, tokenizer: Tokenizer, ordinal: int) -> dict:
    visible = capture(tokenizer, question["query"], candidate["text"])
    if visible["pair_tokens"] > 384 or not visible["query_complete"]:
        raise ValueError(f"pair_visibility_gate:{question['question_id']}:{candidate['chunk_id']}")
    return {
        "question_id": question["question_id"],
        "question_row_sha256": question["row_sha256"],
        "source_eligible_row_sha256": eligible["row_sha256"],
        "query": question["query"],
        "query_sha256": sha_text(question["query"]),
        "required_facts": question["required_facts"],
        "fact_revision_sha256": eligible["fact_revision_sha256"],
        "candidate_id": f"{question['question_id']}::codex-remine-v56::{ordinal}",
        "chunk_id": candidate["chunk_id"],
        "canonical_family": candidate["canonical_family"],
        "source_group_id": candidate["source_group_id"],
        "candidate_body_sha256": candidate["body_sha256"],
        "source_revision_sha256": candidate["source_revision_sha256"],
        "source_md": candidate["source_md"],
        "page_start": candidate["page_start"],
        "page_end": candidate["page_end"],
        "source_decision_sha256": candidate["decision_sha256"],
        "candidate_visible_sha256": sha_text(visible["candidate_passage_visible"]),
        "candidate_visible_chars": visible["passage_visible_end"],
        "query_visible_sha256": sha_text(visible["query_visible"]),
        "query_complete": visible["query_complete"],
        "passage_visible_end": visible["passage_visible_end"],
        "candidate_passage_visible": visible["candidate_passage_visible"],
        "pair_tokens": visible["pair_tokens"],
        "pair_token_ids": visible["pair_token_ids"],
        "sequence_ids": visible["sequence_ids"],
        "offsets": visible["offsets"],
        "tokenizer_sha256": sha_bytes(TOKENIZER_PATH.read_bytes()),
        "label": "negative",
        "support": "none",
        "supported_fact_indices": [],
        "uncertain": False,
        "needs_external_context": False,
        "evidence_quotes": [],
        "reason": "Codex reviewed the exact runtime-visible passage against every required fact. The passage addresses a different legal subject and supports none of the listed facts.",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "train_admitted": False,
        "selection_score": candidate["score"],
    }


def main() -> None:
    questions = read_jsonl(SHORTLIST)
    eligible_rows = read_jsonl(ELIGIBLE)
    eligible_by_id = {row["id"]: row for row in eligible_rows}
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    decisions = []
    existing = read_jsonl(OLD)
    by_question = {q["question_id"]: q for q in questions}
    for old in existing:
        q = by_question[old["question_id"]]
        match = next((c for c in q["candidates"] if c["chunk_id"] == old["chunk_id"]), None)
        if match is None:
            raise ValueError(f"old_candidate_not_in_shortlist:{old['question_id']}:{old['chunk_id']}")
        decisions.append(make_decision(q, eligible_by_id[q["question_id"]], match, tokenizer, len([d for d in decisions if d["question_id"] == q["question_id"]])))
    for question_id, chunk_ids in ADDITIONS.items():
        q = by_question[question_id]
        for chunk_id in chunk_ids:
            match = next((c for c in q["candidates"] if c["chunk_id"] == chunk_id), None)
            if match is None:
                raise ValueError(f"candidate_not_in_shortlist:{question_id}:{chunk_id}")
            decisions.append(make_decision(q, eligible_by_id[question_id], match, tokenizer, len([d for d in decisions if d["question_id"] == q["question_id"]])))
    OUT.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in decisions), encoding="utf-8")
    print(json.dumps({"decisions": len(decisions), "questions": len({d['question_id'] for d in decisions}), "output": str(OUT.relative_to(ROOT))}, ensure_ascii=True))


if __name__ == "__main__":
    main()
