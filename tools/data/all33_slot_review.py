"""Prepare a bounded source-unit review packet before question authoring.

All decisions are review suggestions. No TRAIN admission or authoring permission
is granted by a lexical similarity score.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, sha_bytes, write_stage

STOP = set("và của các có là được theo trong cho tại đối với này về để một phải hoặc thì khi những như thực hiện quy định việc cơ quan tổ chức cá nhân".split())
REFERENCE = re.compile(r"(?:Điều|khoản|điểm)\s+[\da-zđ]+", re.I)
SUBSTANTIVE = re.compile(r"phải|không được|không quá|tối thiểu|tối đa|được miễn|được cấp|có trách nhiệm|thời hạn|niên hạn|hoàn phí|\d", re.I)


@lru_cache(maxsize=12000)
def tokens(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w+", text.casefold())) - STOP


def similarity(a: str, b: str) -> float:
    aa, bb = tokens(a), tokens(b)
    return len(aa & bb) / math.sqrt(len(aa) * len(bb)) if aa and bb else 0.0


@lru_cache(maxsize=12000)
def phrase_windows(text: str, width: int = 12) -> frozenset[tuple[str, ...]]:
    words = re.findall(r"\w+", text.casefold())
    return frozenset(tuple(words[i:i+width]) for i in range(max(0, len(words)-width+1)))


def old_facts(rows: list[dict]) -> list[dict]:
    facts = []
    for row in rows:
        required = row.get("required_facts") or (row.get("positive") or {}).get("required_facts")
        if not required:
            raise ValueError(f"existing_train_required_facts_missing:{row.get('id')}")
        for index, fact in enumerate(required):
            if not isinstance(fact, dict) or not fact.get("fact") or not fact.get("quote"):
                raise ValueError(f"existing_train_fact_schema_invalid:{row.get('id')}:{index}")
            facts.append({"query_id": row["id"], "fact_index": index,
                          "family": row.get("canonical_family"), "fact": fact["fact"], "quote": fact["quote"]})
    return facts


def exact_overlap(text: str, facts: list[dict]) -> list[dict]:
    target = normalized(text).casefold()
    matches = []
    for fact in facts:
        quote = normalized(fact["quote"]).casefold()
        proposition = normalized(fact["fact"]).casefold()
        # A substring is only an overlap warning. It never certifies full unit
        # coverage; mixed-content units need later atomic-fact refinement.
        if (len(quote.split()) >= 5 and (quote in target or target in quote)) or (len(proposition.split()) >= 5 and proposition in target):
            matches.append({"query_id": fact["query_id"], "fact_index": fact["fact_index"],
                            "kind": "literal_fact_overlap_requires_refinement"})
    return matches


def prepare_packet(base: Path, train_path: Path, count: int) -> tuple[list[dict], list[dict], dict]:
    units = {row["unit_id"]: row for row in load_jsonl(base / "02-answer-units/answer-units.jsonl")}
    slots = load_jsonl(base / "05-allocation/question-slots.jsonl")
    membership = {row["unit_id"]: row["component_id"] for row in load_jsonl(base / "03-components/unit-membership.jsonl")}
    splits = {row["component_id"]: row["split"] for row in load_jsonl(base / "04-split/component-split.jsonl")}
    train = load_jsonl(train_path)
    facts = old_facts(train)
    source_counts = Counter(str(row.get("canonical_family", "")).split("::")[0] for row in train)
    eval_units = [row for row in units.values() if row["disposition"] == "eligible" and splits[membership[row["unit_id"]]] in {"validation", "test"}]
    groups = defaultdict(list)
    screened = []
    for slot in slots:
        unit = units[slot["unit_id"]]
        context = unit["inherited_clause_context"]
        quote = unit["quote"]
        text = (context + " " + quote).strip()
        reason = None
        overlaps = []
        if unit["type"] != "normative":
            reason = "effect_or_other_type_requires_relation_review"
        elif len(text.split()) > 160 or len(quote.split()) < 15:
            reason = "unit_requires_scope_refinement"
        elif not SUBSTANTIVE.search(quote) or re.search(r"^\d+\.\s+(?:Tổ chức thực hiện|Nội dung|Tổ chức, cá nhân có liên quan)", quote, re.I):
            reason = "generic_or_structural_text_without_useful_answer_fact"
        elif REFERENCE.search(quote) and not quote.startswith(("Điều", "## Điều")):
            reason = "cross_reference_context_requires_resolution"
        elif quote.endswith(":") or "[Bảng" in quote:
            reason = "incomplete_list_or_semantic_table_placeholder"
        else:
            overlaps = exact_overlap(text, facts)
            if overlaps:
                reason = "existing_train_literal_fact_overlap"
        nearest_train = sorted(((similarity(text, fact["fact"] + " " + fact["quote"]), fact) for fact in facts),
                               key=lambda item: (-item[0], item[1]["query_id"], item[1]["fact_index"]))[:3]
        nearest_eval = sorted(((similarity(text, other["inherited_clause_context"] + " " + other["quote"]), other) for other in eval_units),
                              key=lambda item: (-item[0], item[1]["unit_id"]))[:3]
        if not reason and nearest_train and nearest_train[0][0] >= .68:
            reason = "existing_train_high_lexical_similarity_requires_separate_review"
        if not reason and nearest_eval and nearest_eval[0][0] >= .68:
            reason = "new_evaluation_high_lexical_similarity_requires_component_review"
        shared_eval = [other["unit_id"] for other in eval_units if phrase_windows(quote) & phrase_windows(other["quote"])] if not reason else []
        if shared_eval:
            reason = "shared_12word_source_span_with_new_evaluation_requires_closure"
        screened.append({"unit_id": unit["unit_id"], "slot_id": slot["slot_id"], "reason": reason or "candidate_for_manual_source_review",
                         "literal_overlaps": overlaps, "max_train_similarity": round(nearest_train[0][0], 6) if nearest_train else 0,
                         "max_eval_similarity": round(nearest_eval[0][0], 6) if nearest_eval else 0,
                         "shared_eval_span_units": shared_eval})
        if reason:
            continue
        packet = {"slot": slot, "unit": unit, "prior_training_queries_for_instrument": source_counts[unit["instrument_id"]],
                  "nearest_train_facts": [{"score": round(score, 6), **fact} for score, fact in nearest_train],
                  "nearest_new_evaluation_units": [{"score": round(score, 6), **{k: other[k] for k in ("unit_id", "family", "heading_context", "inherited_clause_context", "quote")}} for score, other in nearest_eval],
                  "semantic_verdict": "pending", "authoring_authorized": False, "train_admitted": False}
        groups[unit["instrument_id"]].append(packet)
    for group in groups.values():
        group.sort(key=lambda packet: (-len(SUBSTANTIVE.findall(packet["unit"]["quote"])),
                                       packet["nearest_train_facts"][0]["score"], packet["unit"]["unit_id"]))
    selected = []
    documents = sorted(groups, key=lambda doc: (source_counts[doc], doc))
    while len(selected) < count and any(groups.values()):
        for doc in documents:
            if groups[doc] and len(selected) < count:
                selected.append(groups[doc].pop(0))
    for index, row in enumerate(selected, 1):
        row["review_id"] = f"SR-{index:03d}"
        row["source_packet_sha256"] = sha_bytes(json.dumps(row["unit"], ensure_ascii=False, sort_keys=True).encode())
    summary = {"schema": "all33-bounded-slot-source-review-v1", "passed": len(selected) == count,
               "status": "SOURCE_REVIEW_PACKET_PREPARED_NOT_AUTHORIZED", "screened_proposed_slots": len(slots),
               "existing_train_queries": len(train), "existing_train_facts": len(facts),
               "screening_reasons": dict(Counter(row["reason"] for row in screened)),
               "review_packet_rows": len(selected), "review_packet_instruments": len({row["unit"]["instrument_id"] for row in selected}),
               "review_packet_instrument_counts": dict(Counter(row["unit"]["instrument_id"] for row in selected)),
               "review_packet_topic_counts": dict(Counter(row["unit"]["topic"] for row in selected)),
               "semantic_reviewed": 0, "authoring_authorized": 0, "new_questions": 0,
               "limits": ["Lexical screening cannot certify absence of paraphrased semantic overlap.",
                          "Sources belong to a proposed split; no authoring permission is granted.",
                          "Nearest evaluation rows are source-unit candidates, not authored heldout questions."]}
    return selected, screened, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT / "reports/all33-coverage-v2-r4")
    parser.add_argument("--train", type=Path, default=ROOT / "reports/train332-freeze-v1/train.jsonl")
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--out", type=Path, default=ROOT / "reports/all33-slot-source-review-v1")
    args = parser.parse_args()
    packet, screened, summary = prepare_packet(args.base, args.train, args.count)
    inputs = [args.base / "02-answer-units/answer-units.jsonl", args.base / "05-allocation/question-slots.jsonl",
              args.base / "03-components/unit-membership.jsonl", args.base / "04-split/component-split.jsonl", args.train, Path(__file__)]
    write_stage(args.out, {"source-review-packet.jsonl": packet, "screening.jsonl": screened, "summary.json": summary},
                schema="all33-slot-source-review-manifest-v1", inputs=inputs, passed=summary["passed"])
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
