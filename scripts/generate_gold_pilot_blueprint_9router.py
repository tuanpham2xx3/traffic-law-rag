"""Generate the 30-case, research-backed Gold pilot through local 9Router."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_gold_v2_9router import active_router_key
from scripts.generate_gold_provisional_9router import call_router, normalize_text


BLUEPRINT = {
    "direct": 8,
    "penalty_vehicle_specific": 7,
    "exhaustive_list": 5,
    "cross_reference": 4,
    "amendment_effective": 3,
    "insufficient_context": 3,
}

RULES = """Ba lỗi pilot cũ PHẢI tránh:
1) Mức phạt phải nêu rõ loại phương tiện/chủ thể; không được lấy một mức chung.
2) Câu hỏi yêu cầu 'các/tất cả nguyên tắc, điều kiện' phải trả lời đủ mọi điểm trong evidence.
3) Phải theo hết dẫn chiếu và ngoại lệ; nếu evidence package chưa chứa nội dung được dẫn chiếu thì bỏ case.
4) Không dùng cách gọi mơ hồ 'Nghị định này', 'Thông tư này', 'Luật này'; phải nêu số hiệu hoặc tên văn bản.
Mỗi fact phải được evidence hỗ trợ trực tiếp. Không dùng trí nhớ hoặc web."""


def eligible(row: dict) -> bool:
    text = str(row.get("text") or "")
    path = row.get("article_path") or {}
    return bool(path.get("article") and row.get("page_start") and 220 <= len(text) <= 2200)


def category_match(category: str, row: dict) -> bool:
    text = str(row.get("text") or "").lower()
    role = str(row.get("doc_role") or "")
    if category == "penalty_vehicle_specific":
        return "phạt tiền" in text and any(x in text for x in ("ô tô", "mô tô", "xe máy", "xe đạp", "máy kéo"))
    if category == "exhaustive_list":
        return any(x in text for x in ("nguyên tắc", "bao gồm", "các trường hợp", "điều kiện")) and text.count(";") >= 2
    if category == "cross_reference":
        return "theo quy định tại" in text or "quy định tại điểm" in text or "quy định tại khoản" in text
    if category == "amendment_effective":
        return role in {"amending_decree", "amending_circular"} and any(x in text for x in ("sửa đổi", "bổ sung", "bãi bỏ", "thay thế"))
    if category == "insufficient_context":
        return "phạt tiền" in text
    return not any(x in text for x in ("phụ lục", "mẫu số"))


def source_group(row: dict) -> str:
    path = row.get("article_path") or {}
    return "|".join((str(row.get("doc_id") or ""), str(path.get("article") or ""), str(path.get("clause") or "")))


def load_exclusions(path: Path | None, primary_ids: list[str], source_groups: list[str]) -> tuple[set[str], set[str]]:
    """Merge bounded file-backed exclusions with legacy repeatable CLI flags."""
    excluded_ids = {str(value) for value in primary_ids}
    excluded_groups = {str(value) for value in source_groups}
    if path is not None:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("exclusions JSON must be an object")
        for key in ("excluded_ids", "excluded_groups", "citation_ids", "profile_targets", "source_groups"):
            if key in payload and not isinstance(payload[key], list):
                raise ValueError(f"exclusions JSON {key} must be a list")
        excluded_ids.update(str(value) for value in payload.get("excluded_ids", []))
        excluded_ids.update(str(value) for value in payload.get("citation_ids", []))
        excluded_ids.update(str(value) for value in payload.get("profile_targets", []))
        excluded_groups.update(str(value) for value in payload.get("excluded_groups", []))
        excluded_groups.update(str(value) for value in payload.get("source_groups", []))
    return excluded_ids, excluded_groups


def build_case_record(*, model_row: dict, category: str, primary: dict, split: str) -> dict:
    citations = list(dict.fromkeys(map(str, model_row["citation_chunk_ids"])))
    pid = str(primary["chunk_id"])
    return {
        "id": "synthetic_" + hashlib.sha256((pid + str(model_row["question"])).encode()).hexdigest()[:12],
        "split": split,
        "status": "provisional_ai_generated" if split == "dev" else "provisional_ai_generated_holdout_candidate",
        "question_type": category,
        "question": str(model_row["question"]).strip(),
        "answerable": bool(model_row.get("answerable")),
        "domain": (primary.get("topics") or ["unknown"])[0],
        "expected_answer": str(model_row["expected_answer"]).strip(),
        "expected_doc_ids": [str(primary["doc_id"])],
        "required_facts": [{"text": str(f).strip(), "supported_by": citations} for f in model_row["required_facts"]],
        "expected_citations": citations,
        "clarification_fields": list(model_row.get("clarification_fields") or []),
        "covered_scenarios": list(model_row.get("covered_scenarios") or []),
        "source_provenance": {"origin": "gemini_9router_blueprint_pilot", "doc_id": primary["doc_id"],
                              "source_page": primary["page_start"], "primary_chunk_id": pid,
                              "source_group": source_group(primary), "risk_note": str(model_row.get("risk_note") or "")},
    }


def select_sources(chunks: list[dict], *, seed: int, quotas: dict[str, int],
                   excluded_ids: set[str], excluded_groups: set[str], excluded_docs: set[str] | None = None) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    selected: dict[str, list[dict]] = {}
    used: set[str] = set(excluded_ids)
    used_groups: set[str] = set(excluded_groups)
    for category, count in quotas.items():
        pool = [r for r in chunks if eligible(r) and category_match(category, r)
                and str(r["chunk_id"]) not in used and source_group(r) not in used_groups
                and str(r.get("doc_id")) not in (excluded_docs or set())]
        rng.shuffle(pool)
        # Spread each category across documents before taking second examples.
        pool.sort(key=lambda r: sum(1 for x in used if x.startswith(str(r.get("doc_id")) + "::")))
        chosen = pool[:count]
        if len(chosen) != count:
            raise ValueError(f"not enough sources for {category}: {len(chosen)}/{count}")
        selected[category] = chosen
        used.update(str(r["chunk_id"]) for r in chosen)
        used_groups.update(source_group(r) for r in chosen)
    return selected


def too_similar(question: str, seen_questions: set[str], threshold: float = 0.82) -> bool:
    normalized = normalize_text(question)
    if normalized in seen_questions:
        return True
    tokens = set(normalized.split())
    if not tokens:
        return True
    for seen in seen_questions:
        other = set(seen.split())
        if other and len(tokens & other) / len(tokens | other) >= threshold:
            return True
    return False


def evidence_package(primary: dict, chunks: list[dict]) -> list[dict]:
    index = next(i for i, row in enumerate(chunks) if row["chunk_id"] == primary["chunk_id"])
    result = [primary]
    primary_path = primary.get("article_path") or {}
    same_clause = [row for row in chunks if row.get("doc_id") == primary.get("doc_id")
                   and (row.get("article_path") or {}).get("article") == primary_path.get("article")
                   and (row.get("article_path") or {}).get("clause") == primary_path.get("clause")
                   and row.get("chunk_id") != primary.get("chunk_id")]
    result.extend(same_clause[:12])
    # Nearby chunks often contain the heading, vehicle scope, list continuation,
    # exception, or referenced clause omitted by a narrow chunk.
    for distance in (1, -1, 2, -2, 3, -3):
        pos = index + distance
        if 0 <= pos < len(chunks) and chunks[pos].get("doc_id") == primary.get("doc_id"):
            result.append(chunks[pos])
    return list({str(row["chunk_id"]): row for row in result}.values())[:16]


def system_prompt(category: str, count: int) -> str:
    special = {
        "direct": "Tạo câu hỏi tra cứu trực tiếp, tự nhiên, chỉ cần một quy tắc rõ ràng.",
        "penalty_vehicle_specific": "Tạo câu hỏi mức phạt. Câu hỏi bắt buộc ghi rõ loại phương tiện/chủ thể từ evidence.",
        "exhaustive_list": "Tạo câu hỏi yêu cầu liệt kê; đáp án và facts phải bao phủ ĐỦ tất cả mục liên quan trong package.",
        "cross_reference": "Chỉ tạo nếu package chứa đủ nội dung dẫn chiếu/ngoại lệ; citations phải gồm mọi chunk cần thiết.",
        "amendment_effective": "Nêu rõ văn bản/nội dung bị sửa, bổ sung, bãi bỏ và hệ quả; không suy đoán hiệu lực thiếu trong nguồn.",
        "insufficient_context": "Tạo câu hỏi cố ý thiếu một biến làm thay đổi kết quả. answerable=false; expected_answer phải trình bày đầy đủ mọi trường hợp được package hỗ trợ và nói rõ biến phân biệt, không tự chọn trường hợp mặc định.",
    }[category]
    return f"""Bạn tạo Gold Question cho RAG pháp luật giao thông Việt Nam.
Loại bắt buộc: {category}. {special}
{RULES}
Mỗi PACKAGE sinh đúng một case, tổng cộng đúng {count}. Chỉ citation các chunk_id trong chính package.
Trả JSON duy nhất: {{"cases":[{{"primary_chunk_id":"...","category":"{category}","question":"...","answerable":true,"expected_answer":"...","required_facts":["..."],"citation_chunk_ids":["..."],"clarification_fields":[],"covered_scenarios":[],"risk_note":"..."}}]}}.
Không tự đánh dấu human-approved."""


def validate_case(row: dict, category: str, allowed_ids: set[str]) -> str | None:
    if row.get("category") != category:
        return "wrong_category"
    question = str(row.get("question") or "").strip()
    answer = str(row.get("expected_answer") or "").strip()
    facts = [str(x).strip() for x in row.get("required_facts") or [] if str(x).strip()]
    citations = [str(x) for x in row.get("citation_chunk_ids") or []]
    if not question or not answer or not facts or not citations or not set(citations) <= allowed_ids:
        return "empty_or_invalid_citation"
    if any(value in question.lower() for value in ("nghị định này", "thông tư này", "luật này")):
        return "ambiguous_document_reference"
    if category == "penalty_vehicle_specific" and not any(x in question.lower() for x in ("ô tô", "xe máy", "mô tô", "xe đạp", "xe thô sơ", "máy kéo")):
        return "penalty_missing_vehicle"
    if category == "exhaustive_list" and len(facts) < 3:
        return "list_not_exhaustive"
    if category == "cross_reference" and len(set(citations)) < 2:
        return "cross_reference_missing_second_source"
    if category == "insufficient_context" and row.get("answerable") is not False:
        return "insufficient_must_be_unanswerable"
    if category == "insufficient_context" and not [x for x in row.get("clarification_fields") or [] if str(x).strip()]:
        return "insufficient_missing_clarification_fields"
    if category == "insufficient_context" and len([x for x in row.get("covered_scenarios") or [] if str(x).strip()]) < 2:
        return "insufficient_missing_supported_scenarios"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--existing-gold", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20260917)
    parser.add_argument("--base-url", default="http://127.0.0.1:20128/v1")
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    parser.add_argument("--timeout", type=int, default=360)
    parser.add_argument("--only-category", choices=sorted(BLUEPRINT))
    parser.add_argument("--append-from", type=Path, help="Keep existing accepted cases and fill missing quota.")
    parser.add_argument("--exclude-audit-decisions", type=Path,
                        help="When appending, remove cases whose audit verdict is not pass.")
    parser.add_argument("--target-multiplier", type=int, default=1)
    parser.add_argument("--per-category-batch", type=int, default=8)
    parser.add_argument("--split", choices=("dev", "holdout_candidate"), default="dev")
    parser.add_argument("--exclude-sources-from", type=Path, action="append", default=[])
    parser.add_argument("--exclude-primary-id", action="append", default=[])
    parser.add_argument("--exclude-source-group", action="append", default=[])
    parser.add_argument("--exclusions-json", type=Path)
    parser.add_argument("--exclude-case-id", action="append", default=[])
    parser.add_argument("--exclude-doc-id", action="append", default=[])
    args = parser.parse_args(argv)
    chunks = [json.loads(x) for x in args.chunks.read_text(encoding="utf-8").splitlines() if x.strip()]
    existing = yaml.safe_load(args.existing_gold.read_text(encoding="utf-8")) or {}
    seen_questions = {normalize_text(str(c.get("question") or "")) for c in existing.get("cases") or []}
    accepted = []
    if args.append_from:
        accepted = list((yaml.safe_load(args.append_from.read_text(encoding="utf-8")) or {}).get("cases") or [])
        accepted = [case for case in accepted if str(case.get("id")) not in set(args.exclude_case_id)]
        if any(str(case.get("split")) != args.split for case in accepted):
            raise ValueError("append-from contains cases from a different split")
        if args.exclude_audit_decisions:
            decisions = [json.loads(line) for line in args.exclude_audit_decisions.read_text(encoding="utf-8").splitlines() if line.strip()]
            rejected_ids = {str(row.get("id")) for row in decisions if row.get("verdict") != "pass"}
            accepted = [case for case in accepted if str(case.get("id")) not in rejected_ids]
        seen_questions.update(normalize_text(str(c.get("question") or "")) for c in accepted)
    target = {category: count * args.target_multiplier for category, count in BLUEPRINT.items()}
    excluded_ids = {
        str(chunk_id)
        for case in accepted
        for chunk_id in case.get("expected_citations") or []
    }
    excluded_ids.update(str((case.get("source_provenance") or {}).get("primary_chunk_id"))
                        for case in accepted if (case.get("source_provenance") or {}).get("primary_chunk_id"))
    file_ids, file_groups = load_exclusions(args.exclusions_json, args.exclude_primary_id, args.exclude_source_group)
    excluded_ids.update(file_ids)
    chunks_by_id = {str(row["chunk_id"]): row for row in chunks}
    excluded_groups = {source_group(chunks_by_id[chunk_id]) for chunk_id in excluded_ids if chunk_id in chunks_by_id}
    excluded_groups.update(file_groups)
    for source_path in args.exclude_sources_from:
        source_cases = (yaml.safe_load(source_path.read_text(encoding="utf-8")) or {}).get("cases") or []
        excluded_ids.update(str(chunk_id) for case in source_cases for chunk_id in case.get("expected_citations") or [])
        excluded_groups.update(
            source_group(chunks_by_id[str(chunk_id)])
            for case in source_cases for chunk_id in case.get("expected_citations") or []
            if str(chunk_id) in chunks_by_id
        )
        seen_questions.update(normalize_text(str(case.get("question") or "")) for case in source_cases)
    quotas = {
        category: min(args.per_category_batch, max(0, target[category] - sum(c.get("question_type") == category for c in accepted)))
        for category in BLUEPRINT
    }
    quotas = {category: count for category, count in quotas.items() if count}
    selections = select_sources(chunks, seed=args.seed, quotas=quotas, excluded_ids=excluded_ids,
                                excluded_groups=excluded_groups, excluded_docs=set(args.exclude_doc_id))
    api_key = active_router_key(args.router_db)
    rejected, usage_total = [], Counter()
    packages_by_primary: dict[str, list[dict]] = {}
    for category, primaries in selections.items():
        if args.only_category and category != args.only_category:
            continue
        missing_quota = target[category] - sum(c.get("question_type") == category for c in accepted)
        if missing_quota <= 0:
            continue
        packages = []
        allowed_by_primary = {}
        for primary in primaries:
            evidence = evidence_package(primary, chunks)
            if args.split == "holdout_candidate":
                evidence = [item for item in evidence if str(item["chunk_id"]) not in excluded_ids
                            and source_group(item) not in excluded_groups]
            pid = str(primary["chunk_id"])
            packages_by_primary[pid] = evidence
            allowed_by_primary[pid] = {str(x["chunk_id"]) for x in evidence}
            packages.append({"primary_chunk_id": pid, "evidence": [{
                "chunk_id": x["chunk_id"], "doc_id": x["doc_id"], "page": x.get("page_start"), "text": x.get("text")
            } for x in evidence]})
        # call_router's evidence wrapper is bypassed by using one synthetic source carrying packages.
        raw, usage = call_router(url=args.base_url, key=api_key, model=args.model,
                                 sources=[{"chunk_id": category, "doc_id": category, "text": json.dumps({"packages": packages}, ensure_ascii=False)}],
                                 timeout=args.timeout, system=system_prompt(category, len(primaries)))
        usage_total.update({key: value for key, value in usage.items() if isinstance(value, (int, float))})
        for row in raw.get("cases") or []:
            pid = str(row.get("primary_chunk_id") or "")
            reason = validate_case(row, category, allowed_by_primary.get(pid, set()))
            normalized = normalize_text(str(row.get("question") or ""))
            if pid not in allowed_by_primary or too_similar(str(row.get("question") or ""), seen_questions):
                reason = reason or "unknown_primary_or_duplicate"
            if reason:
                rejected.append({"category": category, "primary_chunk_id": pid, "reason": reason})
                continue
            if sum(c.get("question_type") == category for c in accepted) >= target[category]:
                continue
            seen_questions.add(normalized)
            primary = next(x for x in primaries if str(x["chunk_id"]) == pid)
            citations = list(dict.fromkeys(str(x) for x in row["citation_chunk_ids"]))
            if args.split == "holdout_candidate" and any(
                source_group(chunks_by_id[cid]) in excluded_groups for cid in citations if cid in chunks_by_id
            ):
                rejected.append({"category": category, "primary_chunk_id": pid, "reason": "holdout_citation_group_leakage"})
                continue
            accepted.append(build_case_record(model_row=row, category=category, primary=primary, split=args.split))
    counts = Counter(c["question_type"] for c in accepted)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(yaml.safe_dump({"schema_version": "provisional-synthetic-gold-v2", "blueprint": target, "cases": accepted}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    args.out.with_suffix(".run.json").write_text(json.dumps({"model": args.model, "seed": args.seed, "target": target,
        "accepted_by_type": counts, "accepted": len(accepted), "rejected": rejected, "usage": usage_total}, ensure_ascii=False, indent=2, default=dict) + "\n", encoding="utf-8")
    print(json.dumps({"accepted": len(accepted), "by_type": counts, "rejected": rejected, "usage": usage_total}, ensure_ascii=False, default=dict))
    complete = all(counts.get(category, 0) == wanted for category, wanted in target.items())
    return 0 if complete else 2


if __name__ == "__main__":
    raise SystemExit(main())
