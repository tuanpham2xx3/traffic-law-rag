"""Build the next source-relative reranker question draft from pinned excerpts.

This creates a new immutable derivative only. It does not assign TRAIN labels
or change any source edition, split, question controller, or model.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
OUT = H / "source-relative-question-next50-followon-draft-v1"
TOKENIZER_PATH = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
TOKENIZER_SHA = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"

# Ten source-relative rows from the prior draft that were never admitted to
# TRAIN. They are re-used only after checking exact family/split/source lineage.
FRESH_DOMAIN_IDS = [
    "next50-domain-004", "next50-domain-012", "next50-domain-014", "next50-domain-022",
    "next50-domain-023", "next50-domain-028", "next50-domain-037", "next50-domain-041",
    "next50-domain-044", "next50-domain-045",
]

# Nineteen useful, source-contiguous proposals from the earlier replacement pass.
OLD_PROPOSAL_IDS = [
    "NEXT50-RP-01", "NEXT50-RP-05", "NEXT50-RP-06", "NEXT50-RP-09", "NEXT50-RP-10",
    "NEXT50-RP-11", "NEXT50-RP-14", "NEXT50-RP-15", "NEXT50-RP-17", "NEXT50-RP-18",
    "NEXT50-RP-20", "NEXT50-RP-22", "NEXT50-RP-25", "NEXT50-RP-27", "NEXT50-RP-28",
    "NEXT50-RP-31", "NEXT50-RP-32", "NEXT50-RP-35", "NEXT50-RP-36",
]

# Twenty-one reviewed source candidates; REPL-15 is a heading with no operative
# body and is deliberately held outside the draft.
NEW_PROPOSAL_IDS = [f"NEXT50-REPL-{i:02d}" for i in range(1, 23) if i != 15]


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def pair_visible(tokenizer: Tokenizer, query: str, passage: str) -> tuple[str, int]:
    encoded = tokenizer.encode(query, passage)
    indexes = [i for i, sequence in enumerate(encoded.sequence_ids) if sequence == 1]
    if not indexes or len(encoded.ids) > 384:
        raise ValueError("invalid_pair384")
    end = max(encoded.offsets[i][1] for i in indexes)
    return passage[:end], len(encoded.ids)


def verify_manifest(folder: Path) -> None:
    manifest_path = folder / "manifest.json"
    manifest = read_json(manifest_path)
    for path_text, expected in manifest.get("inputs", {}).items():
        path = Path(path_text)
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"input_manifest_mismatch:{manifest_path}:{path}")
    for name, expected in manifest.get("outputs", {}).items():
        path = folder / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"output_manifest_mismatch:{manifest_path}:{path}")


def base_doc(family: str) -> str:
    return family.split("::", 1)[0]


def make_case_row(identifier: str, query: str, facts: list[dict[str, str]], topic: str,
                  style: str, packet: dict[str, Any], author: str) -> dict[str, Any]:
    packet = dict(packet)
    packet["packet_id"] = f"source-{identifier}"
    packet["train_admitted"] = False
    packet["topic"] = topic
    packet["assigned_style"] = style
    return {
        "packet": packet,
        "case": {
            "id": identifier,
            "query": query,
            "answer": None,
            "intent": "source_relative_legal_question_answering",
            "topic": topic,
            "style": style,
            "required_facts": facts,
        },
        "source_visible": packet["source"]["passage"],
        "deterministic_errors": [],
        "author": author,
        "authoring_method": "source_bound_question_draft_then_root_review",
        "semantic_review": "PENDING_ROOT_REVIEW",
        "train_admitted": False,
        "current_law_certified": False,
    }


def packet_from_proposal(proposal: dict[str, Any], candidate: dict[str, Any], eligibility: dict[str, Any],
                         context_by_unit: dict[str, dict[str, Any]]) -> dict[str, Any]:
    source_path = Path(candidate["source_path"])
    family = candidate["canonical_family"]
    if sha(source_path) != candidate["source_sha256"]:
        raise ValueError(f"source_hash_mismatch:{proposal['proposal_id']}")
    if candidate["source_sha256"] != candidate["source_revision_sha256"]:
        raise ValueError(f"source_revision_hash_mismatch:{proposal['proposal_id']}")
    source_norm = " ".join(source_path.read_text(encoding="utf-8").split())
    passage_norm = " ".join(candidate["passage"].split())
    if not passage_norm or source_norm.count(passage_norm) != 1:
        raise ValueError(f"source_literal_missing:{proposal['proposal_id']}")
    if hashlib.sha256(candidate["passage"].encode("utf-8")).hexdigest() != proposal["source_passage_sha256"]:
        raise ValueError(f"source_passage_hash_mismatch:{proposal['proposal_id']}")
    if candidate["canonical_family"] != proposal["canonical_family"] or candidate["chunk_id"] != proposal["chunk_id"]:
        raise ValueError(f"candidate_binding_mismatch:{proposal['proposal_id']}")
    accepted = eligibility[family].get("accepted_source_files", [])
    if not any(Path(x.get("path", "")).as_posix().casefold() == source_path.as_posix().casefold()
               and x.get("sha256") == candidate["source_sha256"] for x in accepted):
        raise ValueError(f"accepted_source_binding_missing:{proposal['proposal_id']}")
    unit = context_by_unit.get(candidate.get("answer_unit_id", ""), {})
    context = unit.get("context", {})
    passage = candidate["passage"]
    return {
        "schema": "amendment-question-wave-packet-v1",
        "packet_id": candidate["proposal_id"],
        "canonical_family": family,
        "answer_unit_id": candidate["answer_unit_id"],
        "doc_id": base_doc(family),
        "topic": proposal.get("topic_suggestion", candidate["topic"]),
        "complexity_flags": ["source_relative_fact"],
        "assigned_style": "natural_language",
        "source": {
            "chunk_id": candidate["chunk_id"],
            "passage": passage,
            "passage_sha256": hashlib.sha256(passage.encode("utf-8")).hexdigest(),
            "source_revision_sha256": candidate["source_revision_sha256"],
            "source_edition": "train-source-edition-v3",
            "source_md": source_path.as_posix(),
            "page_start": candidate["page_start"],
            "page_end": candidate["page_end"],
            "article_path": candidate["article_path"],
        },
        "context_preflight": {
            "canonical_article_heading": context.get("canonical_article_heading", candidate["article_path"].get("article", "")),
            "source_chapter": context.get("source_chapter", ""),
            "passage_tokens": context.get("passage_tokens"),
            "reserved_query_tokens": 96,
            "semantic_scope_review_pending": False,
            "final_pair384_pending": False,
        },
        "eligibility": eligibility[family],
        "train_admitted": False,
    }


def main() -> None:
    if (ROOT / OUT).exists():
        raise FileExistsError(ROOT / OUT)
    h = ROOT / H
    old_draft = h / "source-relative-question-next50-domain-draft-v2"
    old_review = h / "source-relative-question-next50-domain-review-v2"
    old_candidate_dir = h / "source-relative-question-next50-replacements-proposal-v1"
    old_candidate_file = old_candidate_dir / "candidate-passages.jsonl"
    old_proposals_file = h / "source-relative-question-next50-replacement-drafts-agent-v1/proposals.jsonl"
    new_candidate_file = old_candidate_dir / "candidate-passages-v2.jsonl"
    new_proposals_file = h / "source-relative-question-next50-replacement-drafts-agent-v2/proposals.jsonl"
    eligibility_dir = h / "source-relative-authoring-eligibility-v2"
    chunk_dir = h / "train-chunk-revision-v2"
    expansion_split_dir = h / "train-split-v2"
    prior_dir = h / "source-relative-question-next50-train-admission-v2"
    tokenizer_path = TOKENIZER_PATH

    for folder in (old_draft, old_review, eligibility_dir, chunk_dir, expansion_split_dir, prior_dir):
        verify_manifest(folder)
    if sha(tokenizer_path).lower() != TOKENIZER_SHA:
        raise ValueError("tokenizer_hash_mismatch")

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")
    old_questions = {q["case"]["id"]: q for q in read_jsonl(old_draft / "questions.jsonl")}
    prior_train = read_jsonl(prior_dir / "train.jsonl")
    prior_families = {r.get("canonical_family") for r in prior_train}
    prior_ids = {r.get("id") for r in prior_train}
    eligibility_rows = read_jsonl(eligibility_dir / "eligible-authoring-families.jsonl")
    eligibility = {r["canonical_family"]: r for r in eligibility_rows}
    blocked = {r["canonical_family"] for r in read_jsonl(eligibility_dir / "blocked-families.jsonl")}
    chunks = {r["chunk_id"]: r for r in read_jsonl(chunk_dir / "chunks.jsonl")}
    latest_split = read_json(prior_dir / "split-decisions.json")
    latest_by_chunk = {r["chunk_id"]: r for r in latest_split}
    expansion_split = read_json(expansion_split_dir / "split-decisions.json")
    expansion_by_chunk = {r["chunk_id"]: r for r in expansion_split}
    units = read_jsonl(h / "source-relative-question-wave-plan-v5-50/unit-feasibility.jsonl")
    context_by_unit = {u["unit_id"]: u for u in units}

    old_candidates = {r["proposal_id"]: r for r in read_jsonl(old_candidate_file)}
    old_proposals = {r["proposal_id"]: r for r in read_jsonl(old_proposals_file)}
    new_candidates = {r["proposal_id"]: r for r in read_jsonl(new_candidate_file)}
    new_proposals = {r["proposal_id"]: r for r in read_jsonl(new_proposals_file)}
    rows: list[dict[str, Any]] = []

    # 10 fresh families retained from the earlier reviewed draft, never admitted.
    for idx, old_id in enumerate(FRESH_DOMAIN_IDS, start=51):
        original = old_questions[old_id]
        family = original["packet"]["canonical_family"]
        if family in prior_families:
            raise ValueError(f"fresh_domain_family_in_prior_train:{old_id}:{family}")
        source = original["packet"]["source"]
        visible = source["passage"]
        visible2, tokens = pair_visible(tokenizer, original["case"]["query"], visible)
        if visible2 != visible or visible != original["source_visible"]:
            raise ValueError(f"pair_or_source_visibility:{old_id}:{tokens}")
        if any(f["quote"] not in visible for f in original["case"]["required_facts"]):
            raise ValueError(f"old_quote_not_visible:{old_id}")
        packet = dict(original["packet"])
        packet["context_preflight"] = {**packet.get("context_preflight", {}),
                                        "semantic_scope_review_pending": False,
                                        "final_pair384_pending": False}
        case = dict(original["case"])
        rows.append(make_case_row(f"next50-{idx:03d}", case["query"], case["required_facts"],
                                  case["topic"], case.get("style", "natural_language"), packet,
                                  "Codex /root; rechecked from pinned earlier draft"))

    # 19 source-contiguous older proposals.
    for idx, proposal_id in enumerate(OLD_PROPOSAL_IDS, start=61):
        proposal, candidate = old_proposals[proposal_id], old_candidates[proposal_id]
        if proposal.get("draft_status") != "DRAFT_PENDING_ROOT_REVIEW":
            raise ValueError(f"old_proposal_not_draft:{proposal_id}")
        topic = proposal.get("topic_suggestion") or candidate["topic"]
        packet = packet_from_proposal(proposal, candidate, eligibility, context_by_unit)
        visible, tokens = pair_visible(tokenizer, proposal["query"], candidate["passage"])
        if visible != candidate["passage"]:
            raise ValueError(f"old_proposal_pair384:{proposal_id}:{tokens}")
        facts = proposal["required_facts"]
        if not facts or any(f.get("quote") not in visible for f in facts):
            raise ValueError(f"old_proposal_quote_gate:{proposal_id}")
        rows.append(make_case_row(f"next50-{idx:03d}", proposal["query"], facts, topic,
                                  "natural_language", packet, "Codex subagent draft; root review required"))

    # 21 source-contiguous new proposals; the heading-only REPL-15 is held.
    for idx, proposal_id in enumerate(NEW_PROPOSAL_IDS, start=80):
        proposal, candidate = new_proposals[proposal_id], new_candidates[proposal_id]
        if proposal.get("draft_status") != "DRAFT_PENDING_ROOT_REVIEW":
            raise ValueError(f"new_proposal_not_draft:{proposal_id}")
        topic = proposal.get("topic") or candidate["topic"]
        if topic == "insurance_motor_liability":
            topic = "fees_finance"
        if proposal_id == "NEXT50-REPL-21":
            topic = "state_management"  # Public database funding, not a user fee.
        packet = packet_from_proposal(proposal, candidate, eligibility, context_by_unit)
        visible, tokens = pair_visible(tokenizer, proposal["query"], candidate["passage"])
        if visible != candidate["passage"]:
            raise ValueError(f"new_proposal_pair384:{proposal_id}:{tokens}")
        facts = proposal["required_facts"]
        if not facts or any(f.get("quote") not in visible for f in facts):
            raise ValueError(f"new_proposal_quote_gate:{proposal_id}")
        rows.append(make_case_row(f"next50-{idx:03d}", proposal["query"], facts, topic,
                                  "natural_language", packet, "Codex subagent draft; root review required"))

    if len(rows) != 50:
        raise ValueError(f"expected_50_rows:{len(rows)}")
    ids = [r["case"]["id"] for r in rows]
    families = [r["packet"]["canonical_family"] for r in rows]
    if len(set(ids)) != 50 or set(ids) & prior_ids:
        raise ValueError("question_id_overlap_or_duplicate")
    if len(set(families)) != 50:
        dupes = [f for f, n in Counter(families).items() if n > 1]
        raise ValueError(f"family_duplicate:{dupes}")
    if set(families) & prior_families:
        raise ValueError("canonical_family_overlap_with_prior_train")
    for row in rows:
        family = row["packet"]["canonical_family"]
        if family not in eligibility or family in blocked:
            raise ValueError(f"family_not_eligible:{family}")
        source = row["packet"]["source"]
        cid = source["chunk_id"]
        c = chunks.get(cid)
        s, s2 = latest_by_chunk.get(cid), expansion_by_chunk.get(cid)
        if not c or c.get("text") != source["passage"] or c.get("source_revision_sha256") != source["source_revision_sha256"]:
            raise ValueError(f"exact_chunk_source_mismatch:{cid}")
        for label, witness in (("latest", s), ("expansion", s2)):
            if not witness or witness.get("canonical_family") != family or witness.get("split") != "quarantine" or witness.get("train_admitted") is not False:
                raise ValueError(f"exact_{label}_split_witness_mismatch:{cid}")
        path = ROOT / source["source_md"]
        if sha(path) != source["source_revision_sha256"]:
            raise ValueError(f"source_hash_mismatch:{cid}")
        source_norm = " ".join(path.read_text(encoding="utf-8").split())
        passage_norm = " ".join(source["passage"].split())
        if not passage_norm or source_norm.count(passage_norm) != 1:
            raise ValueError(f"source_literal_missing:{cid}")

    topic_counts = dict(Counter(r["case"]["topic"] for r in rows))
    OUT_DIR = ROOT / OUT
    OUT_DIR.mkdir(parents=True)
    write_jsonl(OUT_DIR / "questions.jsonl", rows)
    write_jsonl(OUT_DIR / "packets.jsonl", [r["packet"] for r in rows])
    write_json(OUT_DIR / "revision-notes.json", {
        "revision": OUT.as_posix(),
        "parent_drafts": [
            "source-relative-question-next50-domain-draft-v2",
            "source-relative-question-next50-replacement-drafts-agent-v1",
            "source-relative-question-next50-replacement-drafts-agent-v2",
        ],
        "reason": "Fresh source-family continuation after excluding the 182 active TRAIN rows; held the heading-only candidate and did not reuse pending rows without exact source review.",
        "source_editions_mutated": False,
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "train_admitted": False,
        "current_law_certified": False,
    })
    write_json(OUT_DIR / "summary.json", {
        "gate": "DRAFT_SOURCE_RELATIVE_NEXT50_FOLLOWON_PENDING_ROOT_REVIEW",
        "questions": len(rows),
        "unique_source_families": len(set(families)),
        "prior_train_family_overlap": 0,
        "exact_source_and_split_preflight": True,
        "pair384_full_passages_visible": True,
        "topic_counts": topic_counts,
        "topic_coverage": f"{len(topic_counts)}/9",
        "provider_calls": 0,
        "reviewer": "Codex /root",
        "train_admitted": False,
        "current_law_certified": False,
        "limitations": ["Draft only; semantic root review and negative mining/adjudication remain required.",
                         "Topic counts describe this batch only and do not prove corpus-wide coverage.",
                         "No model was trained or promoted."],
    })

    input_paths = [
        old_draft / "manifest.json", old_draft / "questions.jsonl", old_review / "manifest.json",
        old_review / "reviews.jsonl", old_candidate_file, old_proposals_file, new_candidate_file,
        new_proposals_file, eligibility_dir / "manifest.json", eligibility_dir / "eligible-authoring-families.jsonl",
        eligibility_dir / "blocked-families.jsonl", chunk_dir / "manifest.json", chunk_dir / "chunks.jsonl",
        expansion_split_dir / "manifest.json", expansion_split_dir / "split-decisions.json",
        prior_dir / "manifest.json", prior_dir / "train.jsonl", prior_dir / "split-decisions.json",
        h / "source-relative-question-wave-plan-v5-50/manifest.json", h / "source-relative-question-wave-plan-v5-50/unit-feasibility.jsonl",
        tokenizer_path, Path(__file__),
    ]
    for row in rows:
        input_paths.append(ROOT / row["packet"]["source"]["source_md"])
    outputs = {p.name: sha(p) for p in OUT_DIR.iterdir() if p.is_file() and p.name != "manifest.json"}
    write_json(OUT_DIR / "manifest.json", {
        "schema": OUT.name,
        "inputs": {str(p.resolve()): sha(p) for p in sorted(set(input_paths), key=str)},
        "outputs": outputs,
        "provider_calls": 0,
        "reviewer": "Codex /root",
        "train_admitted": False,
        "current_law_certified": False,
    })
    print(json.dumps({"draft": str(OUT_DIR), "questions": len(rows), "topic_counts": topic_counts,
                      "source_families": len(set(families)), "train_admitted": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
