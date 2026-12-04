"""Create a corrected, immutable follow-on 50-question source draft.

The v1 draft remains untouched. This revision replaces four unbound passages,
one out-of-scope border proposition, and one OCR-corrupted fact, then repairs
three semantic issues from the independent review. It does not admit TRAIN.
"""
from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.build_source_relative_next50_followon_draft_v1 import (
    H, TOKENIZER_PATH, TOKENIZER_SHA, pair_visible, read_jsonl, sha, sha_bytes,
    verify_manifest, write_json, write_jsonl,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = H / "source-relative-question-next50-followon-draft-v3"


def main() -> None:
    if (ROOT / OUT).exists():
        raise FileExistsError(ROOT / OUT)
    h = ROOT / H
    v1 = h / "source-relative-question-next50-followon-draft-v1"
    eligibility_dir = h / "source-relative-authoring-eligibility-v2"
    latest_split_dir = h / "source-relative-question-next50-train-admission-v2"
    expansion_split_dir = h / "train-split-v2"
    chunk_dir = h / "train-chunk-revision-v2"
    prior_dir = latest_split_dir
    proposal_dir = h / "source-relative-question-next50-followon-replacements-agent-v1"
    for folder in (v1, eligibility_dir, latest_split_dir, expansion_split_dir, chunk_dir):
        verify_manifest(folder)
    if sha(TOKENIZER_PATH).lower() != TOKENIZER_SHA:
        raise ValueError("tokenizer_hash_mismatch")
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")

    source_rows = read_jsonl(v1 / "questions.jsonl")
    if len(source_rows) != 50:
        raise ValueError("v1_question_count_not_50")
    rows_by_id = {r["case"]["id"]: copy.deepcopy(r) for r in source_rows}
    proposals = read_jsonl(proposal_dir / "proposals.jsonl")
    proposal_by_id = {r["proposal_id"]: r for r in proposals}
    if len(proposal_by_id) != len(proposals):
        raise ValueError("duplicate_replacement_proposal_id")

    # These six proposal-to-question bindings were manually selected after
    # source/split verification. RP-24 is deliberately excluded: it failed the
    # exact-source literal gate even though its split witness matched.
    replacements = {
        "next50-052": "NEXT50-RP-07",
        "next50-053": "NEXT50-RP-26",
        "next50-063": "NEXT50-RP-40",
        "next50-071": "NEXT50-RP-39",
        "next50-094": "NEXT50-RP-03",
    }
    for target_id, proposal_id in replacements.items():
        proposal = copy.deepcopy(proposal_by_id[proposal_id])
        source = proposal["packet"]["source"]
        family = proposal["packet"]["canonical_family"]
        path = ROOT / source["source_md"]
        if not path.is_file() or sha(path) != source["source_revision_sha256"]:
            raise ValueError(f"replacement_source_hash_mismatch:{proposal_id}")
        text = source["passage"]
        normalized = " ".join(text.split())
        if " ".join(path.read_text(encoding="utf-8").split()).count(normalized) != 1:
            raise ValueError(f"replacement_source_not_unique_literal:{proposal_id}")
        if family != proposal["packet"]["canonical_family"]:
            raise ValueError(f"replacement_family_mismatch:{proposal_id}")
        # Correct the stale answer-unit locator in the author proposal from
        # the exact chunk's parent-unit ID (drop only the terminal chunk index).
        proposal["packet"]["answer_unit_id"] = source["chunk_id"].rsplit("::", 1)[0]
        proposal["packet"]["packet_id"] = f"source-{target_id}"
        proposal["packet"]["train_admitted"] = False
        proposal["case"]["id"] = target_id
        proposal["case"]["answer"] = None
        proposal["case"]["topic"] = proposal["packet"].get("topic", proposal["case"].get("topic"))
        proposal["case"]["style"] = proposal["case"].get("style", "natural_language")
        if proposal_id == "NEXT50-RP-26":
            # The source chunk breaks the statutory cross-reference after
            # "khoản 1"; bind the quote to the exact passage bytes.
            proposal["case"]["required_facts"][0]["quote"] = (
                "Đơn vị kinh doanh vận tải sử dụng xe bốn bánh có gắn động cơ phải đáp ứng các điều kiện tham gia giao thông theo quy định tại điểm đ khoản 1\n"
                "Điều 34 và khoản 1 Điều 48 của Luật Trật tự, an toàn giao thông đường bộ"
            )
        proposal["source_visible"] = text
        proposal["train_admitted"] = False
        proposal["current_law_certified"] = False
        proposal["semantic_review"] = "PENDING_ROOT_REVIEW"
        proposal["author"] = "Codex /root; source-bound replacement, pending independent root review"
        rows_by_id[target_id] = proposal

    # Replace the remaining false-bound case with a clean, accepted fee source.
    family = "TT-155-2025-BTC::dieu_5"
    chunk_id = "TT-155-2025-BTC::dieu_5::khoan_2::0019"
    chunks = {r["chunk_id"]: r for r in read_jsonl(chunk_dir / "chunks.jsonl")}
    chunk = chunks[chunk_id]
    eligible = {r["canonical_family"]: r for r in read_jsonl(eligibility_dir / "eligible-authoring-families.jsonl")}
    if family not in eligible:
        raise ValueError("tt155_fee_family_not_eligible")
    source_file = ROOT / chunk["source_md"]
    if not source_file.is_file() or sha(source_file) != chunk["source_revision_sha256"]:
        raise ValueError("tt155_fee_source_hash_mismatch")
    source_passage = chunk["text"]
    if " ".join(source_passage.split()) not in " ".join(source_file.read_text(encoding="utf-8").split()):
        raise ValueError("tt155_fee_chunk_not_in_source")
    fee_query = "Lệ phí đăng ký xe và biển số xe được tính theo khu vực nào; trường hợp biển số trúng đấu giá áp dụng khu vực nào?"
    fee_facts = [{
        "fact": "Tổ chức, cá nhân nộp lệ phí theo mức tương ứng với khu vực đặt trụ sở hoặc nơi cư trú.",
        "quote": "Tổ chức, cá nhân có trụ sở, nơi cư trú ở khu vực nào thì nộp lệ phí cấp chứng nhận đăng ký xe và biển số xe cơ giới theo mức thu lệ phí quy định tương ứng với khu vực đó.",
    }, {
        "fact": "Người trúng đấu giá nộp lệ phí theo khu vực mà họ lựa chọn để cấp biển số trúng đấu giá.",
        "quote": "Tổ chức, cá nhân trúng đấu giá biển phương tiện giao thông nộp lệ phí cấp chứng nhận đăng ký xe và biển số xe cơ giới theo mức thu lệ phí của khu vực tổ chức, cá nhân lựa chọn cấp biển phương tiện giao thông trúng đấu giá theo quy định pháp luật.",
    }]
    fee_packet = {
        "schema": "amendment-question-wave-packet-v1",
        "packet_id": "source-next50-055",
        "canonical_family": family,
        "answer_unit_id": chunk_id.rsplit("::", 1)[0],
        "doc_id": "TT-155-2025-BTC",
        "topic": "fees_finance",
        "complexity_flags": ["direct_eligibility_rule"],
        "assigned_style": "natural_language",
        "source": {
            "chunk_id": chunk_id, "passage": source_passage,
            "passage_sha256": sha_bytes(source_passage.encode("utf-8")),
            "source_revision_sha256": chunk["source_revision_sha256"],
            "source_edition": "train-source-edition-v3", "source_md": chunk["source_md"],
            "page_start": chunk["page_start"], "page_end": chunk["page_end"],
            "article_path": chunk["article_path"],
        },
        "context_preflight": {
            "canonical_article_heading": "Điều 5. Mức thu lệ phí",
            "source_chapter": "", "passage_tokens": None, "reserved_query_tokens": 96,
            "semantic_scope_review_pending": False, "final_pair384_pending": False,
        },
        "eligibility": eligible[family], "train_admitted": False,
    }
    rows_by_id["next50-055"] = {
        "packet": fee_packet,
        "case": {"id": "next50-055", "query": fee_query, "answer": None,
                 "intent": "source_relative_legal_question_answering", "topic": "fees_finance",
                 "style": "natural_language", "required_facts": fee_facts},
        "source_visible": source_passage, "deterministic_errors": [],
        "author": "Codex /root", "authoring_method": "manual_question_from_exact_accepted_chunk",
        "semantic_review": "PENDING_ROOT_REVIEW", "train_admitted": False,
        "current_law_certified": False,
        "replacement_provenance": {"replaces": "next50-055", "source_chunk": chunk_id,
                                   "reviewer": "Codex /root", "provider_calls": 0},
    }

    # Replace the OCR-corrupted time connector rather than admitting an answer
    # whose runtime passage still contains "kế từ".
    unit_candidate_path = h / "source-relative-question-next50-replacements-proposal-v1" / "candidate-passages.jsonl"
    unit_candidate = next(r for r in read_jsonl(unit_candidate_path) if r["proposal_id"] == "NEXT50-RP-21")
    unit_chunk_id = unit_candidate["chunk_id"]
    unit_chunk = chunks[unit_chunk_id]
    unit_family = unit_candidate["canonical_family"]
    unit_source_file = ROOT / unit_candidate["source_path"]
    if (unit_candidate["exact_split_witness"].get("split") != "quarantine"
            or unit_candidate["exact_split_witness"].get("train_admitted") is not False
            or unit_candidate["exact_split_witness"].get("canonical_family") != unit_family
            or unit_chunk["text"] != unit_candidate["passage"]
            or sha(unit_source_file) != unit_candidate["source_sha256"]
            or unit_candidate["passage"] not in unit_source_file.read_text(encoding="utf-8")):
        raise ValueError("rp21_exact_source_or_split_gate_failed")
    unit_query = "Khoản đóng góp của doanh nghiệp bảo hiểm phải gắn với nghiệp vụ bảo hiểm bắt buộc nào?"
    unit_fact = [{
        "fact": "Đoạn này nêu khoản đóng góp của doanh nghiệp bảo hiểm được phép triển khai bảo hiểm bắt buộc trách nhiệm dân sự của chủ xe cơ giới.",
        "quote": "Đóng góp của các doanh nghiệp bảo hiểm được phép triển khai bảo hiểm bắt buộc trách nhiệm dân sự của chủ xe cơ giới.",
    }]
    unit_packet = {
        "schema": "amendment-question-wave-packet-v1", "packet_id": "source-next50-066",
        "canonical_family": unit_family,
        "answer_unit_id": unit_chunk_id.rsplit("::", 1)[0],
        "doc_id": "ND-67-2023", "topic": "fees_finance", "complexity_flags": ["source_relative_fact"],
        "assigned_style": "natural_language",
        "source": {"chunk_id": unit_chunk_id, "passage": unit_candidate["passage"],
                    "passage_sha256": unit_candidate["passage_sha256"],
                    "source_revision_sha256": unit_candidate["source_sha256"],
                    "source_edition": "train-source-edition-v3", "source_md": unit_candidate["source_path"],
                    "page_start": unit_candidate["page_start"], "page_end": unit_candidate["page_end"],
                    "article_path": unit_candidate["article_path"]},
        "context_preflight": {"canonical_article_heading": "Điều 15. Nguồn hình thành Quỹ bảo hiểm xe cơ giới",
                              "source_chapter": "Chương II", "passage_tokens": None,
                              "reserved_query_tokens": 96, "semantic_scope_review_pending": False,
                              "final_pair384_pending": False},
        "eligibility": eligible[unit_family], "train_admitted": False,
    }
    rows_by_id["next50-066"] = {
        "packet": unit_packet,
        "case": {"id": "next50-066", "query": unit_query, "answer": None,
                 "intent": "source_relative_legal_question_answering", "topic": "fees_finance",
                 "style": "natural_language", "required_facts": unit_fact},
        "source_visible": unit_candidate["passage"], "deterministic_errors": [],
        "author": "Codex /root", "authoring_method": "manual_question_from_exact_accepted_chunk",
        "semantic_review": "PENDING_ROOT_REVIEW", "train_admitted": False,
        "current_law_certified": False,
        "replacement_provenance": {"replaces": "next50-066", "source_chunk": unit_chunk_id,
                                   "reviewer": "Codex /root", "provider_calls": 0},
    }

    # Semantic repairs, each scoped to a new derivative; v1/v2 remain immutable.
    row = rows_by_id["next50-075"]
    row["case"]["query"] = "Riêng xe bốn bánh gắn động cơ kinh doanh vận tải hành khách phải thuộc quyền sở hữu hoặc sử dụng hợp pháp theo căn cứ nào; xe của thành viên hợp tác xã cần hợp đồng gì?"
    row["root_adjudication_note"] = "Retained as a deliberate contrastive case with next50-074: passenger four-wheel motor vehicles versus freight cars. Similar wording is legally material because vehicle class and permitted transport purpose select distinct source families. These two passages must not be paired as negatives for each other."
    row = rows_by_id["next50-087"]
    row["case"]["required_facts"][0]["fact"] = "Không cấp lại nếu thông tin giấy phép lái xe không có trong hệ thống thông tin tại Cục Cảnh sát giao thông hoặc không có trong bảng kê danh sách cấp giấy phép lái xe (sổ quản lý)."
    row = rows_by_id["next50-091"]
    row["case"]["required_facts"] = row["case"]["required_facts"][:4]
    row["root_adjudication_note"] = "Removed the Appendix X locator fact because the query asks for load-placement requirements, not where illustrative equipment is described."

    ordered = [rows_by_id[f"next50-{i:03d}"] for i in range(51, 101)]
    if len(ordered) != 50 or len({r["case"]["id"] for r in ordered}) != 50:
        raise ValueError("followon_revision_not_50_unique_ids")
    prior = read_jsonl(prior_dir / "train.jsonl")
    prior_ids = {r["id"] for r in prior}
    prior_families = {r["canonical_family"] for r in prior}
    families = [r["packet"]["canonical_family"] for r in ordered]
    if len(set(families)) != 50 or set(families) & prior_families:
        raise ValueError("family_duplicate_or_prior_train_overlap")
    latest = {r["chunk_id"]: r for r in json.loads((latest_split_dir / "split-decisions.json").read_text(encoding="utf-8"))}
    expansion = {r["chunk_id"]: r for r in json.loads((expansion_split_dir / "split-decisions.json").read_text(encoding="utf-8"))}
    for r in ordered:
        case, packet = r["case"], r["packet"]
        src = packet["source"]
        family, cid = packet["canonical_family"], src["chunk_id"]
        if case.get("answer") is not None or r.get("train_admitted") is not False:
            raise ValueError(f"draft_admission_flag_invalid:{case['id']}")
        if family not in eligible or family in prior_families:
            raise ValueError(f"family_not_eligible_or_prior:{case['id']}:{family}")
        current_witness, expansion_witness = latest.get(cid), expansion.get(cid)
        for name, witness in (("latest", current_witness), ("expansion", expansion_witness)):
            if not witness or witness.get("canonical_family") != family or witness.get("split") != "quarantine" or witness.get("train_admitted") is not False:
                raise ValueError(f"exact_{name}_split_witness_failed:{case['id']}:{cid}")
        if cid not in chunks or chunks[cid]["text"] != src["passage"]:
            raise ValueError(f"exact_chunk_mismatch:{case['id']}:{cid}")
        if chunks[cid]["source_revision_sha256"] != src["source_revision_sha256"]:
            raise ValueError(f"chunk_source_hash_mismatch:{case['id']}")
        bindings = eligible[family]["accepted_source_files"]
        if not any(Path(b["path"]).as_posix().casefold() == Path(src["source_md"]).as_posix().casefold()
                   and b["sha256"] == src["source_revision_sha256"] for b in bindings):
            raise ValueError(f"accepted_source_binding_failed:{case['id']}")
        source_file = ROOT / src["source_md"]
        if sha(source_file) != src["source_revision_sha256"]:
            raise ValueError(f"accepted_source_hash_changed:{case['id']}")
        if " ".join(src["passage"].split()) not in " ".join(source_file.read_text(encoding="utf-8").split()):
            raise ValueError(f"passage_not_in_source:{case['id']}")
        visible, token_count = pair_visible(tokenizer, case["query"], src["passage"])
        if visible != src["passage"] or visible != r["source_visible"]:
            raise ValueError(f"pair384_truncated:{case['id']}:{token_count}")
        if not case.get("required_facts") or any(f.get("quote") not in visible for f in case["required_facts"]):
            raise ValueError(f"required_fact_quote_not_visible:{case['id']}")
        packet["context_preflight"]["passage_tokens"] = token_count
        packet["context_preflight"]["final_pair384_pending"] = False
        packet["context_preflight"]["semantic_scope_review_pending"] = False
        r["semantic_review"] = "PENDING_ROOT_REVIEW"
        r["current_law_certified"] = False

    OUT.mkdir(parents=True)
    write_jsonl(ROOT / OUT / "questions.jsonl", ordered)
    write_jsonl(ROOT / OUT / "packets.jsonl", [r["packet"] for r in ordered])
    notes = {
        "revision": OUT.name,
        "parent": str(v1.relative_to(ROOT)).replace("\\", "/"),
        "parent_questions_sha256": sha(v1 / "questions.jsonl"),
        "reason": "Replaces exact-source binding failures, out-of-domain/OCR-risk propositions, and the time-connector OCR error; corrects OR logic and removes an unasked appendix locator.",
        "replacements": replacements,
        "custom_replacements": ["next50-055 <- TT-155-2025-BTC::dieu_5::khoan_2", "next50-066 <- ND-67-2023::dieu_15::khoan_1"],
        "rejected_candidate": "NEXT50-RP-24 excluded: accepted source literal occurrence was zero despite a matching quarantine witness.",
        "invalidated_parent_revision": "source-relative-question-next50-followon-draft-v2; stale answer-unit locators, TT-155 Article 2 passage did not occur literally in accepted source, and corrupted `kế từ` passage remained.",
        "answer_unit_locator_repairs": ["NEXT50-RP-07", "NEXT50-RP-26", "NEXT50-RP-39"],
        "source_editions_mutated": False,
        "provider_calls": 0,
        "train_admitted": False,
        "current_law_certified": False,
    }
    write_json(ROOT / OUT / "revision-notes.json", notes)
    topics = Counter(r["case"]["topic"] for r in ordered)
    summary = {
        "schema": "source-relative-next50-followon-draft-v2",
        "gate": "DRAFT_SOURCE_RELATIVE_NEXT50_FOLLOWON_PENDING_ROOT_REVIEW",
        "questions": 50, "unique_source_families": len(set(families)),
        "prior_train_family_overlap": len(set(families) & prior_families),
        "exact_source_and_split_preflight": True,
        "pair384_full_passages_visible": True,
        "max_pair_tokens": max(r["packet"]["context_preflight"]["passage_tokens"] for r in ordered),
        "topic_counts": dict(topics), "topic_coverage": f"{len(topics)}/9",
        "provider_calls": 0, "reviewer": "Codex /root; root review still pending",
        "train_admitted": False, "current_law_certified": False,
        "limitations": ["Draft only; independent review of this exact revision and fact-by-fact negative mining remain required.", "Topic counts describe this batch and do not prove corpus-wide representativeness.", "No model was trained or promoted."],
    }
    write_json(ROOT / OUT / "summary.json", summary)
    v2 = h / "source-relative-question-next50-followon-draft-v2"
    inputs = [v1 / "manifest.json", v1 / "questions.jsonl", v2 / "manifest.json", v2 / "questions.jsonl", proposal_dir / "proposals.jsonl",
              proposal_dir / "manifest.json", eligibility_dir / "manifest.json",
              eligibility_dir / "eligible-authoring-families.jsonl", eligibility_dir / "blocked-families.jsonl",
              latest_split_dir / "manifest.json", latest_split_dir / "split-decisions.json", latest_split_dir / "train.jsonl",
              expansion_split_dir / "manifest.json", expansion_split_dir / "split-decisions.json",
              chunk_dir / "manifest.json", chunk_dir / "chunks.jsonl", unit_candidate_path, TOKENIZER_PATH, Path(__file__)]
    for r in ordered:
        inputs.append(ROOT / r["packet"]["source"]["source_md"])
    outputs = {p.name: sha(p) for p in (ROOT / OUT).iterdir() if p.is_file()}
    manifest = {
        "schema": "source-relative-next50-followon-draft-manifest-v2",
        "inputs": {str(p.resolve()): sha(p) for p in sorted(set(inputs), key=str)},
        "outputs": outputs, "train_admitted": False, "provider_calls": 0,
    }
    write_json(ROOT / OUT / "manifest.json", manifest)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
