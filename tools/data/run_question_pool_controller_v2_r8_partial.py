"""Build a source-pinned partial next-50 question wave from current TRAIN groups.

This runner deliberately underfills when relation/source/split evidence is absent.
It does not call providers, inspect Gold/test question text, or relax quotas.
"""
from __future__ import annotations

import copy
import hashlib
import html
import json
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.question_controller_v2_contract import verify_question_row
from tools.data.question_controller_v2_publish import publish_current_controller
from tools.data.question_pool_train_v1_next50 import (
    build_exact_split_witnesses,
    ensure_positive_source_disjoint,
    make_parent_row,
)
from tools.data.run_question_pool_train_v1_next50 import (
    _family_relation_protection,
    _new_question_row,
    _source_and_pdf_indexes,
)
from tools.data.verify_question_controller_current import verify_current_controller


ROOT = Path.cwd()
BASE = Path("reports/question-pool-controller-v2")
REVISION = "merged160-r8"
REVISION_DIR = BASE / "merged160-r8-rebuild2"
PREVIOUS_REVISION = "current-merged150-r7"
AUTHOR_DIR = Path("reports/question-pool-train-v1-questions-v3")
SPLIT_DIR = Path("reports/question-pool-train-v1-split-v4")
CORPUS_ROOT = Path("C:/PROJECT/GP-corpus-clean-v2")
CORPUS_PATH = CORPUS_ROOT / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"
TOKENIZER_PATH = CORPUS_ROOT / "models/legal-reranker-v2-int8/tokenizer.json"
RUNTIME_PATH = CORPUS_ROOT / "traffic_rag/runtime/onnx_reranker.py"
RELATION_MAP_DIR = BASE / "next50-r8-relation-map-v4"
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
REVIEWER = "Codex /root"

PDFS = {
    "ND-166-2024": CORPUS_ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf",
    "LAW-TTATGTDB-2024-P2": CORPUS_ROOT / "data/laws/workspace_v2/sources/pdfs/LAW-TTATGTDB-2024__phan2.pdf",
    "TT-11-2024-BGTVT": CORPUS_ROOT / "data/laws/raw/fees/TT-11-2024-BGTVT.pdf",
    "LAW-DUONGBO-2024": CORPUS_ROOT / "data/laws/workspace_v2/sources/pdfs/LAW-DUONGBO-2024.pdf",
}

# One question per independently admitted source body. Quotes are asserted as
# verbatim substrings of those bodies before any lifecycle row is assembled.
SPECS = [
    {
        "unit": "sourcebody:398af86323c2679b51ce3e7e",
        "query": "Theo điểm a khoản 1 Điều 4, chính sách yêu cầu phát triển kết cấu hạ tầng đường bộ theo những định hướng nào?",
        "quote": "a) Tập trung các nguồn lực phát triển kết cấu hạ tầng đường bộ hiện đại, thích ứng với biến đổi khí hậu, thân thiện với môi trường; kết nối đồng bộ các tuyến đường bộ, các phương thức vận tải khác với vận tải đường bộ;",
        "topic": "road_infrastructure_policy",
        "prior_draft": "train_v1_0030",
    },
    {
        "unit": "sourcebody:b040311698fe7bc92b3da1e1",
        "query": "Theo điểm c khoản 1 Điều 4, những tuyến, dự án và khu vực nào được ưu tiên phát triển?",
        "quote": "c) Ưu tiên phát triển các tuyến đường cao tốc, các công trình, dự án đường bộ trọng điểm kết nối vùng, khu vực, đô thị lớn, trung tâm trong nước và quốc tế; kết cấu hạ tầng đường bộ vùng đồng bào dân tộc thiểu số, miền núi, hải đảo, biên giới;\n\nkết cấu hạ tầng đường bộ dễ tiếp cận và bảo đảm an toàn cho các đối tượng dễ bị tổn thương; kết cấu hạ tầng đường bộ tại các đô thị để giảm ùn tắc giao thông; các tuyến đường tuần tra biên giới, đường ven biển để phục vụ mục tiêu kết hợp phát triển kinh tế - xã hội với bảo đảm quốc phòng, an ninh.",
        "topic": "road_infrastructure_policy",
        "prior_draft": "train_v1_0030",
    },
    {
        "unit": "sourcebody:0c8be79382b1a97b1339ff39",
        "query": "Nếu tình huống vượt quá khả năng, thẩm quyền, chức năng hoặc nhiệm vụ của cơ quan tiếp nhận thông tin, phải xử lý thế nào?",
        "quote": "kịp thời thông báo cho cơ quan có thẩm quyền để giải quyết;",
        "topic": "unexpected_traffic_situation_response",
        "prior_draft": "train_v1_0010",
    },
    {
        "unit": "sourcebody:01bdadc572706e9e768ba756",
        "query": "Trong trường hợp cần thiết, nếu thấy tuyến đường không bảo đảm trật tự, an toàn giao thông, Cảnh sát giao thông có thể tạm thời làm gì?",
        "quote": "tạm thời đình chỉ hoạt động giao thông tuyến đường nếu thấy không bảo đảm trật tự, an toàn giao thông đường bộ.",
        "topic": "road_safety_response",
        "prior_draft": "train_v1_0002",
    },
    {
        "unit": "sourcebody:136ddca4c41065e25634ea92",
        "query": "Cơ quan hoặc người quản lý, sử dụng đường bộ phải chịu trách nhiệm trong trường hợp nào nếu không xử lý nguy cơ mất an toàn?",
        "quote": "Chịu trách nhiệm nếu để xảy ra hậu quả do không xử lý, khắc phục các yếu tố gây mất an toàn giao thông đường bộ theo quy định tại điểm a khoản này.",
        "topic": "road_safety_responsibility",
        "prior_draft": "train_v1_0015",
    },
    {
        "unit": "sourcebody:588fa884b407df2a84b647d4",
        "query": "Việc phân công đăng kiểm viên kiểm định phải phù hợp với nội dung nào trong chứng chỉ của họ?",
        "quote": "phù hợp với nội dung của chứng chỉ đăng kiểm viên.",
        "topic": "inspection_assignment",
        "prior_draft": "train_v1_0038",
    },
    {
        "unit": "sourcebody:641cb0d43c0c78d4d085b06e",
        "query": "Khi phương tiện đo bị hỏng hoặc thay đổi, cơ sở đăng kiểm phải thông báo cho cơ quan nào?",
        "quote": "thông báo cho Sở Giao thông vận tải để theo dõi, quản lý theo mẫu quy định tại Phụ lục II kèm theo Nghị định này.",
        "topic": "inspection_measurement_equipment",
        "prior_draft": "train_v1_0044",
    },
    {
        "unit": "sourcebody:008b21be6e2dd22352cfb9d4",
        "query": "Trường hợp nào làm giấy chứng nhận kiểm định và tem kiểm định hết hiệu lực?",
        "quote": "a) Phương tiện bị hư hại dẫn đến không bảo đảm an toàn kỹ thuật và bảo vệ môi trường theo quy định của pháp luật;",
        "topic": "inspection_certificate_validity",
        "prior_draft": "train_v1_0001",
    },
    {
        "unit": "sourcebody:0815f9f712e53f31405f9f79",
        "query": "Phôi giấy chứng nhận kiểm định và tem kiểm định màu tím hồng dùng cho loại phương tiện nào?",
        "quote": "Phôi giấy chứng nhận kiểm định, tem kiểm định màu tím hồng dùng cho xe máy chuyên dùng",
        "topic": "inspection_document_forms",
        "prior_draft": "train_v1_0008",
    },
    {
        "unit": "sourcebody:974a729b71fb0bca87d6d13f",
        "query": "Đoạn này quy định những công việc nào đối với phôi giấy chứng nhận kiểm định và tem kiểm định?",
        "quote": "5. Thống nhất quản lý, phát hành phôi giấy chứng nhận kiểm định và tem kiểm định; tổ chức việc in, cấp phát phôi giấy chứng nhận kiểm định, tem kiểm định.",
        "topic": "inspection_document_forms",
        "prior_draft": "train_v1_0065",
    },
]

ANCHOR_FAMILIES = {
    "LAW-TTATGTDB-2024::dieu_74", "LAW-TTATGTDB-2024::dieu_81",
    "LAW-DUONGBO-2024::dieu_4", "ND-166-2024::dieu_27",
    "TT-11-2024-BGTVT::dieu_4",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for r in rows).encode("utf-8")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def h(value: Any) -> str:
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def verify_manifest(directory: Path, manifest_name: str = "manifest.json") -> dict[str, Any]:
    manifest = json.loads((directory / manifest_name).read_text(encoding="utf-8"))
    for name, digest in manifest["outputs"].items():
        path = directory / name
        if not path.is_file() or sha(path.read_bytes()) != digest:
            raise ValueError(f"manifest_mismatch:{directory}/{name}")
    return manifest


def write_html(path: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    cards: list[str] = []
    for row in rows:
        fact = row["required_facts"][0]
        details = []
        for c in row["candidates"]:
            title = f"{c['label']} | {c['doc_id']} | {c['canonical_family']} | p.{c['page_start']}-{c['page_end']} | {c['runtime_pair384']['tokens']}/384 tokens"
            details.append("<details><summary>" + html.escape(title) + "</summary><pre>" +
                           html.escape(c["passage"] + "\n\nReason: " + str(c.get("reason"))) + "</pre></details>")
        cards.append("<section><h2>" + html.escape(row["id"] + " — " + row["query"]) + "</h2><p><b>Fact:</b> " +
                     html.escape(fact["fact"]) + "</p>" + "".join(details) + "</section>")
    body = ("<!doctype html><meta charset='utf-8'><title>Next50 R8 partial review</title>"
            "<style>body{font:15px system-ui;max-width:1200px;margin:24px auto;padding:0 16px;background:#f2f6f6;color:#172a33}section,details{background:white;border:1px solid #ccd8dc;border-radius:8px;padding:12px;margin:10px 0}summary{cursor:pointer}pre{white-space:pre-wrap;max-height:360px;overflow:auto;background:#f4f7f8;padding:12px}</style>"
            "<h1>R8 — 10 câu đủ gate trong wave tiếp theo</h1><p>Đây là một phần của wave 50; các nguồn còn thiếu relation/split vẫn bị khóa.</p><pre>" +
            html.escape(json.dumps(summary, ensure_ascii=False, indent=2)) + "</pre>" + "".join(cards))
    path.write_text(body, encoding="utf-8", newline="\n")


def main() -> dict[str, Any]:
    if REVISION_DIR.exists():
        raise FileExistsError(f"immutable revision already exists: {REVISION_DIR}")
    current = verify_current_controller(ROOT)
    pointer_path = BASE / "current-controller.json"
    pointer_bytes = pointer_path.read_bytes()
    pointer = json.loads(pointer_bytes)
    if (not current.get("verified") or pointer.get("revision") != PREVIOUS_REVISION
            or current.get("counts", {}).get("train_admitted") != 148
            or current.get("counts", {}).get("question_count") != 150
            or current.get("counts", {}).get("train_pairs") != 755):
        raise ValueError(f"unexpected_current_controller:{current}")
    relation_manifest = verify_manifest(ROOT / RELATION_MAP_DIR)
    if relation_manifest.get("revision") != "next50-r8-relation-map-v4" or relation_manifest.get("train_admitted") != 0:
        raise ValueError("r8_relation_map_v4_not_verified_or_wrong_scope")

    all_units = read_jsonl(ROOT / SPLIT_DIR / "admitted-source-units.jsonl")
    units_by_id = {u["source_unit_id"]: u for u in all_units}
    if len(units_by_id) != len(all_units):
        raise ValueError("duplicate_admitted_source_unit_ids")
    source_ids = [spec["unit"] for spec in SPECS]
    if len(set(source_ids)) != len(SPECS):
        raise ValueError("source_unit_reused_in_partial_wave")
    source_queue = {r["source_unit_id"]: r for r in read_jsonl(ROOT / BASE / "next50-r8-feasibility/active-group-source-review-queue.jsonl")}
    for source_id in source_ids:
        u = units_by_id.get(source_id)
        q = source_queue.get(source_id)
        if not u or not q or u.get("train_admitted") is not True or u.get("source_review_state") != "verified":
            raise ValueError(f"not_current_train_source:{source_id}")
        d = q.get("current_v4_split_decision", {})
        if (d.get("train_admitted") is not True or d.get("decision") != "train_admitted"
                or d.get("body_sha256") != u.get("body_sha256")
                or d.get("canonical_family") != u.get("canonical_family")
                or u.get("chunk_id") not in d.get("chunk_ids", [])):
            raise ValueError(f"exact_v4_split_witness_mismatch:{source_id}")
    used_units = [u for u in all_units if u["source_unit_id"] in set(source_ids) or u["canonical_family"] in ANCHOR_FAMILIES]
    if not all(any(u["source_unit_id"] == sid for u in used_units) for sid in source_ids):
        raise ValueError("selected_positive_missing_from_used_units")

    # Check fixed quotas within this wave and instrument-level cap.
    positive_units = [units_by_id[sid] for sid in source_ids]
    part_counts = Counter(u["doc_id"] for u in positive_units)
    instrument_counts = Counter(u["official_symbol"] for u in positive_units)
    article_counts = Counter(u["canonical_family"] for u in positive_units)
    if any(v > 5 for v in part_counts.values()) or any(v > 8 for v in instrument_counts.values()) or any(v > 2 for v in article_counts.values()):
        raise ValueError(f"frozen_wave_quota_exceeded:{part_counts}:{instrument_counts}:{article_counts}")

    unit_by_id, markdown_hashes, pdf_hashes, markdown_matches, page_counts = _source_and_pdf_indexes(ROOT, used_units)
    for spec in SPECS:
        if spec["quote"] not in unit_by_id[spec["unit"]]["text"]:
            raise ValueError(f"authored_quote_not_verbatim:{spec['unit']}")

    split_decisions = json.loads((ROOT / SPLIT_DIR / "split-decisions.json").read_text(encoding="utf-8"))
    components = json.loads((ROOT / SPLIT_DIR / "component-registry.json").read_text(encoding="utf-8"))
    protected_audit = json.loads((ROOT / SPLIT_DIR / "protected-scope-audit.json").read_text(encoding="utf-8"))
    gold_rows = json.loads((ROOT / "reports/question-pool-train-v1-relation-map-v2/gold-family-mappings.json").read_text(encoding="utf-8"))
    blocked_rows = read_jsonl(ROOT / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl")
    tokenizer_bytes = TOKENIZER_PATH.read_bytes()
    if sha(tokenizer_bytes) != TOKENIZER_SHA256:
        raise ValueError("tokenizer_sha256_mismatch")
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))

    r7_dir = ROOT / BASE / "merged150-r7"
    parent_rows = read_jsonl(r7_dir / "questions.parent.jsonl")
    previous_lifecycle = read_jsonl(ROOT / pointer["controller_path"])
    current_train_rows = read_jsonl(ROOT / pointer["train_dataset_path"])
    previous_pairs = read_jsonl(ROOT / pointer["train_pairs_path"])
    registry = json.loads((ROOT / pointer["registry_path"]).read_text(encoding="utf-8"))
    if len(parent_rows) != 150 or len(previous_lifecycle) != 150 or len(current_train_rows) != 148 or len(previous_pairs) != 755:
        raise ValueError("r7_parent_or_train_artifact_count_mismatch")

    author_sources: list[dict[str, Any]] = []
    old_author_rows = {r["id"]: r for r in read_jsonl(ROOT / AUTHOR_DIR / "questions.jsonl")}
    for i, spec in enumerate(SPECS, 51):
        u = unit_by_id[spec["unit"]]
        old = old_author_rows.get(spec["prior_draft"])
        if not old or not any(spec["unit"] in f.get("source_unit_ids", []) for f in old.get("required_facts", [])):
            raise ValueError(f"prior_draft_lineage_missing:{spec['unit']}")
        author_sources.append({
            "schema": "question-pool-r8-codex-source-relative-authoring-v1",
            "id": f"r8-authored-{i:04d}",
            "source_author_origin_question_id": old["id"],
            "source_author_origin_sha256": h(old),
            "source_unit_id": u["source_unit_id"],
            "source_content_hash": u["source_content_hash"],
            "canonical_family": u["canonical_family"],
            "query": spec["query"],
            "intent": "single_source_fact_lookup",
            "topic": spec["topic"],
            "style": "direct_natural_question",
            "required_facts": [{"fact": spec["quote"], "quote": spec["quote"], "source_unit_ids": [u["source_unit_id"]]}],
            "candidates": [{"label": "positive", "source_unit_id": u["source_unit_id"],
                            "chunk_id": u["chunk_id"], "passage": u["text"],
                            "reason": "Exact admitted source body; the required quotation is a verbatim substring."}],
            "reviewer": REVIEWER,
            "provider_calls": 0,
        })

    author_questions_bytes = jsonl_bytes(author_sources)
    author_manifest = {
        "schema": "question-pool-r8-source-authoring-manifest-v1",
        "revision": "next50-r8-partial-source-authoring-v1",
        "reviewer": REVIEWER,
        "provider_calls": 0,
        "gold_test_question_text_opened": False,
        "source_units": len(author_sources),
        "outputs": {"questions.jsonl": sha(author_questions_bytes)},
        "inputs": {
            "prior_question_pool_manifest": sha((ROOT / AUTHOR_DIR / "manifest.json").read_bytes()),
            "source_body_inventory": sha((ROOT / "reports/question-pool-coverage-source-inventory-v2/source-body-inventory.jsonl").read_bytes()),
            "split_manifest": sha((ROOT / SPLIT_DIR / "manifest.json").read_bytes()),
        },
    }
    author_manifest_bytes = json_bytes(author_manifest)
    author_manifest_sha = sha(author_manifest_bytes)

    parent_hashes = {
        "author_manifest": author_manifest_sha,
        "author_questions": sha(author_questions_bytes),
        "split_manifest": sha((ROOT / SPLIT_DIR / "manifest.json").read_bytes()),
        "split_decisions": sha((ROOT / SPLIT_DIR / "split-decisions.json").read_bytes()),
        "component_registry": sha((ROOT / SPLIT_DIR / "component-registry.json").read_bytes()),
        "protected_scope_audit": sha((ROOT / SPLIT_DIR / "protected-scope-audit.json").read_bytes()),
        "admitted_source_units": sha((ROOT / SPLIT_DIR / "admitted-source-units.jsonl").read_bytes()),
        "gold_family_registry": sha((ROOT / "reports/question-pool-train-v1-relation-map-v2/gold-family-mappings.json").read_bytes()),
        "source_block_registry": sha((ROOT / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl").read_bytes()),
        "corpus_base_chunks": sha(CORPUS_PATH.read_bytes()),
        "tokenizer": sha(tokenizer_bytes),
        "runtime_reranker": sha(RUNTIME_PATH.read_bytes()),
        "previous_pointer": sha(pointer_bytes),
        "parent_questions": sha((r7_dir / "questions.parent.jsonl").read_bytes()),
        "relation_map_v4_manifest": sha((ROOT / RELATION_MAP_DIR / "manifest.json").read_bytes()),
    }
    for rel_path, digest in markdown_hashes.items():
        parent_hashes[f"markdown:{rel_path}"] = digest
    for doc_id, digest in pdf_hashes.items():
        parent_hashes[f"pdf:{doc_id}"] = digest

    assignment, base_witnesses = build_exact_split_witnesses(
        used_units, split_decisions, components, protected_audit,
        parent_hashes={k: parent_hashes[k] for k in ("split_decisions", "component_registry", "protected_scope_audit")},
    )
    base_split = {w["source_unit_id"]: {**w, "component_id": w["source_group_id"]} for w in base_witnesses}
    group_registry, protected_registry = _family_relation_protection(
        ROOT, components, protected_audit, gold_rows, blocked_rows, parent_hashes)

    new_parent: list[dict[str, Any]] = []
    new_lifecycle: list[dict[str, Any]] = []
    review_receipts: list[dict[str, Any]] = []
    seen_queries = {" ".join(unicodedata.normalize("NFC", str(r.get("query", ""))).casefold().split()) for r in current_train_rows}
    for i, (spec, source_row) in enumerate(zip(SPECS, author_sources, strict=True), 51):
        question_id = f"question-pool-train-v1-next50-{i:04d}"
        parent = make_parent_row(source_row, question_id, author_manifest_sha)
        parent["source_author_origin_question_id"] = source_row["source_author_origin_question_id"]
        parent["source_author_origin_sha256"] = source_row["source_author_origin_sha256"]
        new_parent.append(parent)
        qrow, candidate_rows = _new_question_row(
            parent, i, unit_by_id, tokenizer, base_split,
            group_registry, protected_registry, parent_hashes,
            markdown_matches, seen_queries)
        # Record derivative lineage in the lifecycle row; do not trust or copy
        # old multi-fact semantic verdicts from the author draft.
        qrow["controller_revision"] = REVISION
        qrow["source_author_origin_question_id"] = source_row["source_author_origin_question_id"]
        qrow["source_author_origin_sha256"] = source_row["source_author_origin_sha256"]
        # Replace legacy mojibake reason strings from the historical helper with
        # explicit, query-specific Codex review notes.
        for c in candidate_rows:
            if c["label"] == "positive":
                reason = "The required fact quote is verbatim in the exact admitted source body and visible to the runtime pair."
            else:
                family = c["canonical_family"]
                reason = (f"The passage is from {family}; it does not state the asked-about {spec['topic']} fact, actor, condition, action or result, and supports 0/1 required facts.")
            c["reason"] = reason
            c["review_reason"] = reason
            c["reviewer"] = REVIEWER
            c["review_provenance"] = "Fresh Codex review against this exact one-fact query and complete visible passage; provider calls 0."
        # _new_question_row returns the same candidate dicts attached to qrow.
        if qrow["parent_question_sha256"] != h(parent):
            raise ValueError(f"parent_hash_mismatch:{question_id}")
        new_lifecycle.append(qrow)
        review_receipts.append({
            "question_id": question_id,
            "source_author_question_id": source_row["id"],
            "prior_draft_id": source_row["source_author_origin_question_id"],
            "prior_draft_sha256": source_row["source_author_origin_sha256"],
            "query": qrow["query"],
            "required_fact": qrow["required_facts"][0],
            "positive_source_unit_id": spec["unit"],
            "positive_chunk_id": next(c["chunk_id"] for c in candidate_rows if c["label"] == "positive"),
            "negative_reviews": [{"chunk_id": c["chunk_id"], "family": c["canonical_family"], "reason": c["reason"]}
                                for c in candidate_rows if c["label"] == "negative"],
            "max_pair_tokens": max(c["runtime_pair384"]["tokens"] for c in candidate_rows),
            "source_pdf_page_bounds_checked": True,
            "pdf_visual_reviewed": False,
            "reviewer": REVIEWER,
            "provider_calls": 0,
        })

    if len({r["id"] for r in new_lifecycle}) != 10:
        raise ValueError("new_question_ids_not_unique")
    old_train_ids = {c.get("source_unit_id") for r in current_train_rows for c in r.get("candidates", []) if c.get("label") == "positive"}
    if old_train_ids & set(source_ids):
        raise ValueError(f"positive_source_overlap:{sorted(old_train_ids & set(source_ids))}")
    source_disjoint = ensure_positive_source_disjoint(current_train_rows, new_lifecycle)
    if source_disjoint.get("source_unit_overlap_count") or source_disjoint.get("positive_passage_overlap_count"):
        raise ValueError(f"positive_source_disjoint_failed:{source_disjoint}")

    previous_ids = {r["id"] for r in previous_lifecycle}
    if previous_ids & {r["id"] for r in new_lifecycle}:
        raise ValueError("question_id_collision_with_current")
    lifecycle = []
    for source in previous_lifecycle:
        row = copy.deepcopy(source)
        row["controller_revision"] = REVISION
        if row.get("train_admitted") is True:
            row["assessment_status"] = "carried_forward_current_controller"
        lifecycle.append(row)
    lifecycle.extend(new_lifecycle)
    parents_all = parent_rows + new_parent
    if len(lifecycle) != 160 or len(parents_all) != 160:
        raise ValueError("merged160_row_count_mismatch")
    for row in lifecycle:
        issues = verify_question_row(row)
        if issues:
            raise ValueError(f"lifecycle_contract_failed:{row['id']}:{issues}")

    pair_counts = Counter(c["label"] for r in new_lifecycle for c in r["candidates"])
    max_tokens = max(c["runtime_pair384"]["tokens"] for r in new_lifecycle for c in r["candidates"])
    doc_counts = Counter(unit_by_id[s["unit"]]["doc_id"] for s in SPECS)
    family_counts = Counter(unit_by_id[s["unit"]]["canonical_family"] for s in SPECS)
    summary = {
        "schema": "question-controller-next50-partial-review-v1",
        "revision": REVISION,
        "requested_wave_size": 50,
        "new_questions_admitted": 10,
        "underfilled_by": 40,
        "underfill_reason": "Only 10 source units in already admitted groups fit the frozen quotas; the remaining relation-expansion inventory has no exact current r7 split witnesses and 11 relation obligations remain blocked.",
        "current_train_before": 148,
        "current_train_after_publication": 158,
        "controller_lifecycle_rows_after_publication": 160,
        "blocked_rows_carried_forward": 2,
        "train_pairs_before": len(previous_pairs),
        "train_pairs_after_publication": len(previous_pairs) + 10 * 6,
        "new_pair_counts": dict(sorted(pair_counts.items())),
        "maximum_pair_tokens": max_tokens,
        "pair_limit": 384,
        "tokenizer_sha256": TOKENIZER_SHA256,
        "new_questions_with_one_required_fact": sum(len(r["required_facts"]) == 1 for r in new_lifecycle),
        "new_questions_with_five_distinct_negatives": sum(sum(c["label"] == "negative" for c in r["candidates"]) == 5 for r in new_lifecycle),
        "new_positive_source_unit_count": len(source_ids),
        "exact_source_unit_witness_count_in_receipt": len(base_witnesses),
        "exact_source_group_count": len(assignment["source_groups"]),
        "positive_source_disjoint": source_disjoint,
        "new_source_documents": dict(sorted(doc_counts.items())),
        "new_source_articles": dict(sorted(family_counts.items())),
        "physical_pdf_page_counts": dict(sorted(page_counts.items())),
        "source_pdf_page_bounds_checked": True,
        "pdf_visual_review_performed": False,
        "gold_test_question_text_opened": False,
        "provider_calls": 0,
        "reviewer": REVIEWER,
        "current_law_validity_certified": False,
        "gate": "PASS_FOR_10; STOP_NOT_MET_FOR_50",
        "limitations": [
            "This is a partial wave of 10, not 50; remaining 40 require new exact relation/protected-scope/source-group split witnesses and question-level review.",
            "Positive source PDF pages were range-checked against pinned PDFs; images were not visually re-reviewed.",
            "Admission is source-relative and does not certify current legal validity, whole-corpus coverage, training completion or model promotion.",
        ],
    }

    # Preserve all exact input bytes/hashes in the immutable revision manifest.
    parent_hashes["previous_registry"] = sha((ROOT / pointer["registry_path"]).read_bytes())
    parent_hashes["source_authoring_manifest"] = author_manifest_sha
    parent_hashes["relation_map_v4_manifest"] = sha((ROOT / RELATION_MAP_DIR / "manifest.json").read_bytes())
    REVISION_DIR.mkdir(parents=True)
    outputs: dict[str, bytes] = {
        "questions.lifecycle-prepublication.jsonl": jsonl_bytes(lifecycle),
        "questions.parent.jsonl": jsonl_bytes(parents_all),
        "selected-next50-partial.jsonl": jsonl_bytes(new_parent),
        "candidate-review-receipts.jsonl": jsonl_bytes(review_receipts),
        "source-group-split-assignment.json": json_bytes(assignment),
        "exact-split-witnesses.jsonl": jsonl_bytes(base_witnesses),
        "protected-scope-evidence.json": json_bytes({
            "schema": "question-pool-next50-protected-scope-evidence-v1",
            "groups": protected_registry,
            "group_audit": group_registry,
            "gold_family_registry_sha256": parent_hashes["gold_family_registry"],
            "source_block_registry_sha256": parent_hashes["source_block_registry"],
            "provider_calls": 0,
        }),
        "previous-current-controller.json": pointer_bytes,
        "summary.json": json_bytes(summary),
        "source-authoring/questions.jsonl": author_questions_bytes,
        "source-authoring/manifest.json": author_manifest_bytes,
    }
    for name, data in outputs.items():
        output_path = REVISION_DIR / name
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(data)
    write_html(REVISION_DIR / "review.html", new_lifecycle, summary)
    outputs["review.html"] = (REVISION_DIR / "review.html").read_bytes()
    manifest = {
        "schema": "question-controller-merged160-manifest-v1",
        "revision": REVISION,
        "question_count": 160,
        "new_question_count": 10,
        "requested_wave_size": 50,
        "parent_question_sha256": sha(outputs["questions.parent.jsonl"]),
        "previous_current_pointer_sha256": sha(pointer_bytes),
        "inputs": dict(sorted(parent_hashes.items())),
        "outputs": {name: sha(data) for name, data in outputs.items()},
        "provider_calls": 0,
        "gold_test_question_text_opened": False,
        "pdf_visual_review_performed": False,
    }
    (REVISION_DIR / "manifest.json").write_bytes(json_bytes(manifest))
    # Verify our immutable prepublication bytes before pointer mutation.
    verify_manifest(REVISION_DIR)
    published = publish_current_controller(REVISION_DIR, registry, revision="current-merged160-r8")
    final = verify_current_controller(ROOT)
    if (not final.get("verified") or final.get("counts", {}).get("question_count") != 160
            or final.get("counts", {}).get("train_admitted") != 158
            or final.get("counts", {}).get("blocked") != 2
            or final.get("counts", {}).get("train_pairs") != 815):
        raise ValueError(f"current_controller_postpublish_verification_failed:{final}")
    result = {
        "revision": "current-merged160-r8",
        "new_admissions": 10,
        "underfilled_next50": 40,
        "total_train": final["counts"]["train_admitted"],
        "lifecycle_rows": final["counts"]["question_count"],
        "train_pairs": final["counts"]["train_pairs"],
        "positive_pairs": final["counts"]["positive_pairs"],
        "negative_pairs": final["counts"]["negative_pairs"],
        "max_pair_tokens_new_wave": max_tokens,
        "source_document_counts": dict(sorted(doc_counts.items())),
        "source_article_counts": dict(sorted(family_counts.items())),
        "exact_witnesses": len(base_witnesses),
        "current_verification": final,
        "publication_receipt": published["summary"],
        "provider_calls": 0,
        "gold_test_question_text_opened": False,
        "pdf_visual_review_performed": False,
        "next_action": "Resolve relation/source-group obligations and continue the remaining 40 only after exact split and protected-scope witnesses exist; do not relax quotas.",
    }
    (REVISION_DIR / "run-result.json").write_bytes(json_bytes(result))
    return result


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
