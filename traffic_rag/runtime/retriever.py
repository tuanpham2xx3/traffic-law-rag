"""Production-safe runtime retriever adapter."""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import (
    build_bm25_index,
    location_candidate_indexes,
    parse_legal_location,
    search,
    strip_vietnamese_accents,
)
from traffic_corpus.chunking.schema import doc_role_for
from traffic_rag.query_understanding.scenario_router import build_scenario_route
from traffic_rag.query_understanding.legal_evidence_profiles import (
    infer_profile_intent,
    resolve_evidence_profile,
    target_chunk_ids_for,
)
from traffic_rag.runtime.claim_evidence_union import extract_legal_location
from traffic_rag.runtime.onnx_reranker import (
    OnnxCrossEncoderReranker,
    RerankerLike,
    rerank_with_claim_union_fallback,
    rerank_with_fallback,
)


RETRIEVER_BM25_SAFE_ROUTER = "bm25_safe_router"
RETRIEVER_ROUTED_INTENT_RERANK = "routed_intent_rerank"
RETRIEVER_BM25_BASELINE = "bm25_baseline"
RETRIEVER_BM25_VALIDITY_CANDIDATE = "bm25_validity_candidate"
RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE = "bm25_validity_location_locked_candidate"
RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE = "framework_scenario_candidate"
RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE = "langgraph_scenario_candidate"
DEFAULT_RETRIEVER_VARIANT = RETRIEVER_BM25_SAFE_ROUTER
ROLLBACK_RETRIEVER_VARIANT = RETRIEVER_BM25_SAFE_ROUTER
ALLOWED_RETRIEVER_VARIANTS = {
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    RETRIEVER_BM25_BASELINE,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
}
CONFIG_VERSION = "r2-runtime-adapter-v3-reference-anchors"


DOC_HINTS = [
    ("ND-168-2024", ["nghi dinh 168", "nd 168", "nd-168", "168/2024/nd", "168/2024"]),
    ("ND-165-2024", ["nghi dinh 165", "nd 165", "nd-165", "165/2024/nd", "165/2024"]),
    ("TT-79-2024-BCA", ["thong tu 79", "tt 79", "tt-79", "79/2024/tt", "79/2024"]),
    ("TT-65-2024-BCA", ["thong tu 65", "tt 65", "tt-65", "65/2024/tt", "65/2024"]),
    ("TT-47-2024-BGTVT", ["thong tu 47", "tt 47", "tt-47", "47/2024/tt", "47/2024"]),
    ("LAW-TTATGTDB-2024", ["luat trat tu an toan giao thong duong bo", "luat ttatgtdb", "ttatgtdb", "36/2024/qh"]),
    ("LAW-DUONGBO-2024", ["luat duong bo", "duong bo 2024", "35/2024/qh"]),
]

TOPIC_HINTS = [
    ("license_points_recovery", ["phuc hoi diem", "tru het diem", "kiem tra kien thuc", "gplx bi tru het diem"]),
    ("vehicle_registration_plates", ["dang ky xe", "bien so", "thu hoi chung nhan dang ky", "chung nhan dang ky xe"]),
    ("inspection_procedures", ["kiem dinh", "dang kiem", "khi thai", "co so dang kiem"]),
    ("road_infrastructure", ["ha tang duong bo", "cong trinh duong bo", "bao tri", "duong bo bao gom"]),
    ("penalty_points", ["muc phat", "phat tien", "xu phat", "nong do con", "qua toc do", "khong chap hanh", "khong co giay phep lai xe", "tuoc", "tru diem"]),
    ("rules_of_road", ["dung xe", "do xe", "ham duong bo", "xe uu tien", "quy tac giao thong"]),
    ("procedures", ["thu tuc", "bao tri ket cau", "kiem tra bao duong", "sua chua dinh ky"]),
]

RED_LIGHT_RULE_TARGET_CHUNK = "LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113"
GPLX_POINTS_TEST_TARGET_CHUNK = "TT-65-2024-BCA::dieu_3::0008"
GPLX_POINTS_CAR_RECOVERY_TARGET_CHUNK = "TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030"
OWNERSHIP_TRANSFER_REVOCATION_TARGET_CHUNK = "TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045"
IDENTIFICATION_PLATE_MANAGEMENT_TARGET_CHUNK = "LAW-TTATGTDB-2024::dieu_36::khoan_3::diem_b::0125"
EXPRESSWAY_RESTRICTION_TARGET_CHUNK = "LAW-TTATGTDB-2024::dieu_25::khoan_3::0012"
TURN_SIGNAL_RULE_TARGET_CHUNK = "LAW-TTATGTDB-2024::dieu_15::khoan_2::0168"
MOTORCYCLE_TWO_PASSENGER_EXCEPTION_TARGET_CHUNK = "LAW-TTATGTDB-2024::dieu_33::khoan_1::diem_c::0065"
FIRST_INSPECTION_EXEMPTION_TARGET_CHUNK = "TT-47-2024-BGTVT::dieu_4::khoan_3::0029"
MOTORCYCLE_EMISSION_UNDER_5_YEARS_TARGET_CHUNK = "TT-47-2024-BGTVT::dieu_27::khoan_1::0226"
PEDESTRIAN_CROSSING_TARGET_CHUNK = "LAW-TTATGTDB-2024::dieu_30::khoan_1::diem_b::0045"
IMPLEMENTATION_RESPONSIBILITY_TT65_TARGET_CHUNK = "TT-65-2024-BCA::dieu_11::khoan_1::diem_a::0051"
REGISTRATION_BASIS_TARGET_CHUNKS = (
    "LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_a::0147",
    "LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_b::0148",
    "LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_c::0149",
)
INSPECTION_CENTER_TARGET_CHUNK = "TT-47-2024-BGTVT::dieu_4::khoan_1::0024"
GPLX_RECOVERY_AUTHORITY_TARGET_CHUNKS = (
    "TT-65-2024-BCA::dieu_4::khoan_1::0010",
    "TT-65-2024-BCA::dieu_4::khoan_2::0011",
)
REGISTRATION_FEE_TARGET_CHUNK = "TT-79-2024-BCA::dieu_3::khoan_5::0017"
IDENTIFICATION_PLATE_TRANSITION_TARGET_CHUNK = "TT-79-2024-BCA::dieu_39::khoan_1::0318"
TRAFFIC_LIGHT_CANONICAL_PHRASE = (
    "khong chap hanh hieu lenh cua den tin hieu giao thong "
    "ND-168-2024 phat tien tru diem giay phep lai xe"
)
TRAFFIC_LIGHT_SIGNAL_TERMS = (
    "den do",
    "den tin hieu",
    "tin hieu giao thong",
    "khong chap hanh hieu lenh cua den",
)
TRAFFIC_LIGHT_NEGATIVE_TERMS = (
    "vuot xe",
    "cam vuot",
    "vuot phia truoc",
    "vuot qua so nguoi",
)

EXPANSIONS = [
    ("gplx", "giay phep lai xe"),
    ("phuc hoi diem", "kiem tra kien thuc phap luat phuc hoi diem giay phep lai xe"),
    ("tru het diem", "bi tru het diem giay phep lai xe khong duoc dieu khien phuong tien"),
    ("dang ky xe", "cap chung nhan dang ky xe bien so xe chu xe"),
    ("bien so", "bien so xe dinh danh"),
    ("thu hoi", "thu hoi chung nhan dang ky xe bien so xe"),
    ("muc phat", "phat tien xu phat vi pham hanh chinh"),
    ("mu bao hiem", "khong doi mu bao hiem doi mu bao hiem khong cai quai xe mo to xe gan may phat tien ND-168-2024 dieu 7 khoan 2 diem h"),
    ("doi mu bao hiem", "khong doi mu bao hiem doi mu bao hiem khong cai quai xe mo to xe gan may phat tien ND-168-2024 dieu 7 khoan 2 diem h"),
    ("hieu luc", "co hieu luc thi hanh ngay thang nam"),
    ("bai bo", "bai bo thay the het hieu luc"),
    ("thay the", "thay the bai bo hieu luc"),
]

VALIDITY_FALLBACK_DOC_IDS = (
    "LAW-TTATGTDB-2024",
    "LAW-DUONGBO-2024",
    "TT-79-2024-BCA",
)


@dataclass(frozen=True)
class RuntimeRetrieverConfig:
    variant: str = DEFAULT_RETRIEVER_VARIANT
    chunks_path: Path = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
    top_k: int = 10
    candidate_k: int = 50
    bm25_text_mode: str = "enriched_text_lite"
    query_date: str | None = None
    config_version: str = CONFIG_VERSION
    reranker_enabled: bool = False
    reranker_model_path: Path = Path("models/legal-reranker-int8/model-int8.onnx")
    reranker_candidate_k: int = 20
    reranker_batch_size: int = 4
    reranker_max_latency_ms: float = 5000.0
    reranker_threads: int = 2
    claim_evidence_union_enabled: bool = False
    article_clause_expansion_enabled: bool = False
    article_clause_pull_max_per_article: int = 3


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                row.setdefault("doc_role", doc_role_for(row["doc_id"]))
                rows.append(row)
    return rows


def query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def config_from_env(env: dict[str, str] | None = None) -> RuntimeRetrieverConfig:
    values = env if env is not None else os.environ
    variant = values.get("RETRIEVER_VARIANT", DEFAULT_RETRIEVER_VARIANT)
    if variant not in ALLOWED_RETRIEVER_VARIANTS:
        raise ValueError(
            f"unsupported RETRIEVER_VARIANT={variant!r}; "
            f"allowed={sorted(ALLOWED_RETRIEVER_VARIANTS)}"
        )
    return RuntimeRetrieverConfig(
        variant=variant,
        bm25_text_mode=values.get("RETRIEVER_BM25_TEXT_MODE", "enriched_text_lite"),
        query_date=values.get("RETRIEVER_QUERY_DATE") or None,
        reranker_enabled=values.get("TRAFFIC_RAG_RERANKER_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"},
        reranker_model_path=Path(values.get("TRAFFIC_RAG_RERANKER_MODEL_PATH", "models/legal-reranker-int8/model-int8.onnx")),
        reranker_candidate_k=int(values.get("TRAFFIC_RAG_RERANKER_CANDIDATE_K", "20")),
        reranker_batch_size=int(values.get("TRAFFIC_RAG_RERANKER_BATCH_SIZE", "4")),
        reranker_max_latency_ms=float(values.get("TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS", "5000")),
        reranker_threads=int(values.get("TRAFFIC_RAG_RERANKER_THREADS", "2")),
        claim_evidence_union_enabled=values.get("TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"},
        article_clause_expansion_enabled=values.get("TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"},
        article_clause_pull_max_per_article=max(1, min(10, int(values.get("TRAFFIC_RAG_ARTICLE_CLAUSE_PULL_MAX", "3")))),
    )


def normalize(text: str) -> str:
    return strip_vietnamese_accents(text)


def _text_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return " ".join(_text_value(item) for item in value.values())
    if isinstance(value, (list, tuple, set)):
        return " ".join(_text_value(item) for item in value)
    return str(value)


def _chunk_evidence_text(chunk: dict[str, Any]) -> str:
    fields = (
        "chunk_id",
        "doc_id",
        "heading_text",
        "heading_chain",
        "text",
        "content",
        "excerpt",
        "enriched_text",
        "enriched_text_lite",
    )
    return normalize(" ".join(_text_value(chunk.get(field)) for field in fields))


def _scenario_issue_support_phrases(issue: dict[str, Any]) -> tuple[str, ...]:
    action = normalize(str(issue.get("action") or ""))
    phrases: list[str] = []
    if "cam di" in action and "den" in action:
        phrases.extend(["tin hieu den mau do", "den mau do la cam di", "mau do la cam di", "cam di"])
    if ("re phai" in action and "den do" in action) or "den tin hieu" in action or "khong chap hanh" in action:
        phrases.extend(
            [
                "den do",
                "den tin hieu",
                "tin hieu giao thong",
                "khong chap hanh hieu lenh",
            ]
        )
    if "quy tac bao tin hieu" in action or "bao tin hieu khi chuyen huong" in action:
        phrases.extend(
            [
                "truoc khi chuyen huong",
                "chuyen dan sang lan gan nhat",
                "khi bao dam an toan khong gay tro ngai",
                "tin hieu bang tay",
            ]
        )
    if "xi nhan" in action or "tin hieu bao re" in action or "bao re" in action:
        phrases.extend(
            [
                "xi nhan",
                "tin hieu bao re",
                "bao hieu huong re",
                "tin hieu bao huong re",
                "khong bat tin hieu bao re",
                "khong co tin hieu bao re",
                "khong co tin hieu bao huong re",
            ]
        )
    if "mu bao hiem" in action:
        phrases.extend(["mu bao hiem", "khong doi mu"])
    if "qua so nguoi" in action or "cho qua" in action:
        phrases.extend(["qua so nguoi", "vuot qua so nguoi", "cho qua so nguoi", "tu 03 nguoi", "tu ba nguoi", "3 nguoi tro len"])
    if "toi da hai nguoi" in action:
        phrases.extend(["chi duoc cho mot nguoi", "duoc cho toi da hai nguoi", "tre em duoi 12 tuoi"])
    if "qua toc do" in action:
        phrases.extend(["qua toc do", "toc do quy dinh"])
    if "giay phep lai xe" in action and not (
        "phuc hoi diem" in action or "tru het diem" in action or "kiem tra kien thuc" in action
    ):
        phrases.extend(
            [
                "khong co giay phep lai xe",
                "khong co gplx",
                "giay phep lai xe khong hop le",
                "giay phep lai xe da bi tru het diem",
                "giay phep lai xe het hieu luc",
                "mat giay phep",
            ]
        )
    if "kiem tra kien thuc" in action and ("doi tuong" in action or "tham gia" in action):
        phrases.extend(
            [
                "nguoi duoc tham gia kiem tra",
                "tham gia kiem tra kien thuc phap luat",
                "nguoi co giay phep lai xe bi tru het diem",
            ]
        )
    if "phuc hoi diem" in action and not ("doi tuong" in action or "tham gia" in action):
        phrases.extend(
            [
                "ket qua kiem tra dat yeu cau duoc phuc hoi diem",
                "o to bi tru het diem",
                "ca 02 noi dung",
                "kiem tra ly thuyet",
                "kiem tra kien thuc phap luat theo mo phong",
            ]
        )
    if "nong do con" in action:
        phrases.extend(["nong do con", "con trong mau", "con trong hoi tho"])
    if "di nguoc chieu" in action:
        phrases.extend(["di nguoc chieu", "duong mot chieu", "bien cam di nguoc chieu"])
    if "cao toc" in action:
        if "khong duoc di" in action:
            phrases.extend(["khong duoc di tren duong cao toc", "duong cao toc", "xe mo to", "xe gan may"])
        else:
            phrases.extend(["duong cao toc", "cao toc"])
    if "chuyen lan" in action:
        phrases.extend(["chuyen lan", "khong dung noi", "khong co tin hieu bao truoc"])
    if "phan duong xe chay" in action:
        phrases.extend(["phan duong xe chay", "dung xe", "do xe"])
    if "cai tao" in action:
        phrases.extend(["cai tao", "khai bao", "thay doi ket cau"])
    if "mien kiem dinh lan dau" in action:
        phrases.extend(
            [
                "doi tuong mien kiem dinh lan dau",
                "xe chua qua su dung",
                "duoi 02 nam",
                "xe da cai tao",
                "co so du lieu xe san xuat",
            ]
        )
    if "kiem dinh khi thai" in action and ("duoi 5 nam" in action or "duoi 05 nam" in action):
        phrases.extend(
            [
                "thoi gian tinh tu nam san xuat den 05 nam",
                "khong phai nop ho so kiem dinh khi thai",
                "khong phai mang xe den co so dang kiem",
            ]
        )
    if "nguoi di bo qua duong" in action:
        phrases.extend(
            [
                "nguoi di bo",
                "chi duoc qua duong",
                "co den tin hieu",
                "vach ke duong",
                "cau vuot",
                "ham danh cho nguoi di bo",
            ]
        )
    if "trach nhiem thi hanh" in action:
        phrases.extend(
            [
                "cuc truong cuc canh sat giao thong co trach nhiem",
                "chi dao kiem tra don doc",
                "thuc hien thong tu nay",
            ]
        )
    if "bien so dinh danh" in action:
        phrases.extend(["bien so dinh danh", "giu lai so bien so", "05 nam", "kho bien so"])
    elif "thu hoi dang ky" in action or "chuyen quyen so huu" in action:
        phrases.extend(
            [
                "30 ngay",
                "lam thu tuc thu hoi",
                "thu hoi chung nhan dang ky",
                "thu hoi dang ky",
                "giao chung nhan dang ky xe",
            ]
        )
    return tuple(dict.fromkeys(phrases))


def _scenario_issue_tokens(issue: dict[str, Any]) -> tuple[str, ...]:
    action = normalize(str(issue.get("action") or ""))
    stopwords = {
        "khi",
        "khong",
        "co",
        "cua",
        "nguoi",
        "quy",
        "dinh",
        "dieu",
        "khien",
        "tham",
        "gia",
        "giao",
        "thong",
    }
    return tuple(dict.fromkeys(token for token in action.split() if len(token) >= 3 and token not in stopwords))


def _chunk_supports_scenario_issue(chunk: dict[str, Any], issue: dict[str, Any]) -> bool:
    haystack = _chunk_evidence_text(chunk)
    if not haystack:
        return False
    phrases = _scenario_issue_support_phrases(issue)
    if phrases:
        return any(phrase in haystack for phrase in phrases)
    tokens = _scenario_issue_tokens(issue)
    if not tokens:
        return False
    haystack_terms = set(haystack.split())
    overlap = sum(1 for token in tokens if token in haystack_terms)
    return overlap >= min(3, len(tokens))


def _scenario_supported_issue_ids(
    *,
    chunk: dict[str, Any],
    row: dict[str, Any],
    filters: dict[str, Any],
) -> list[str]:
    candidate_issue_ids = {str(issue_id) for issue_id in row.get("scenario_issue_ids") or []}
    if not candidate_issue_ids:
        return []
    route = filters.get("scenario_route") or {}
    issues = route.get("issues") or []
    supported = []
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        issue_id = str(issue.get("issue_id") or "")
        if issue_id in candidate_issue_ids and _chunk_supports_scenario_issue(chunk, issue):
            supported.append(issue_id)
    return supported


def infer_doc_id(query: str) -> str | None:
    folded = normalize(query)
    for doc_id, aliases in DOC_HINTS:
        if any(alias in folded for alias in aliases):
            return doc_id
    return None


def infer_topic(query: str) -> str | None:
    folded = normalize(query)
    if infer_traffic_light_intent(query):
        return "penalty_points"
    for topic, aliases in TOPIC_HINTS:
        if any(alias in folded for alias in aliases):
            return topic
    return None


def infer_traffic_light_intent(query: str) -> bool:
    folded = normalize(query)
    return any(term in folded for term in TRAFFIC_LIGHT_SIGNAL_TERMS)


def infer_vehicle_type(query: str) -> str | None:
    folded = normalize(query)
    # RF15 uses the reviewed "specialized" axis for both the statutory
    # "xe máy chuyên dùng" wording and the shorter user wording "xe chuyên
    # dùng".  Treating the latter as unknown loses the profile target and can
    # let a car/motorcycle traffic-light chunk outrank the reviewed source.
    if any(term in folded for term in ("xe may chuyen dung", "may chuyen dung", "xe chuyen dung")):
        return "specialized"
    if any(term in folded for term in ("xe dap", "tho so")):
        return "bicycle"
    if any(term in folded for term in ("xe may", "mo to", "moto", "gan may")):
        return "motorcycle"
    if any(term in folded for term in ("o to", "oto", "xe con", "xe tai", "xe khach")):
        return "car"
    return None


def _intent_for_action(action: str) -> str | None:
    folded = normalize(action)
    if "cam di" in folded and "den" in folded:
        return "red_light_rule"
    if ("re phai" in folded and "den do" in folded) or "den tin hieu" in folded or "khong chap hanh" in folded:
        return "traffic_light_violation"
    if "quy tac bao tin hieu" in folded or "bao tin hieu khi chuyen huong" in folded:
        return "turn_signal_rule"
    if "tin hieu bao re" in folded or "xi nhan" in folded or "khong bao re" in folded:
        return "missing_turn_signal_penalty"
    if "kiem tra kien thuc" in folded and ("gplx" in folded or "giay phep lai xe" in folded):
        return "gplx_points_test"
    if "phuc hoi diem" in folded and ("gplx" in folded or "giay phep lai xe" in folded):
        return "gplx_points_recovery"
    if "bien so dinh danh" in folded:
        return "identification_plate_management"
    if "thu hoi dang ky" in folded or "chuyen quyen so huu" in folded:
        return "ownership_transfer_revocation"
    if "khong duoc di tren duong cao toc" in folded:
        return "expressway_vehicle_restriction"
    if "giay phep lai xe" in folded:
        return "no_driver_license"
    if "qua toc do" in folded:
        return "speeding"
    if "nong do con" in folded:
        return "alcohol_violation"
    if "mu bao hiem" in folded:
        return "helmet_violation"
    if "toi da hai nguoi" in folded:
        return "two_passenger_exception"
    if "qua so nguoi" in folded or "cho qua" in folded:
        return "over_passenger_limit"
    if "chuyen lan" in folded:
        return "wrong_lane_change"
    if "phan duong xe chay" in folded:
        return "stopping_parking"
    if "cai tao" in folded:
        return "modification_declaration"
    if "mien kiem dinh lan dau" in folded:
        return "first_inspection_exemption"
    if "kiem dinh khi thai" in folded and ("duoi 5 nam" in folded or "duoi 05 nam" in folded):
        return "motorcycle_emission_under_5_years"
    if "nguoi di bo qua duong" in folded:
        return "pedestrian_crossing_rule"
    if "trach nhiem thi hanh" in folded:
        return "implementation_responsibility"
    if "cao toc" in folded:
        return "enter_expressway"
    if "di nguoc chieu" in folded:
        return "wrong_way"
    return None


def _sanction_intent(intent: str | None) -> bool:
    return intent in {
        "traffic_light_violation",
        "no_driver_license",
        "speeding",
        "alcohol_violation",
        "helmet_violation",
        "missing_turn_signal_penalty",
        "over_passenger_limit",
        "wrong_lane_change",
        "stopping_parking",
        "modification_declaration",
        "enter_expressway",
        "wrong_way",
    }


def _intent_target_chunk_ids(intent: str | None, vehicle_type: str | None, query: str) -> list[str]:
    folded = normalize(query)
    targets: list[str] = []
    # Broad procedural questions do not always map to a reviewed penalty
    # profile.  These bounded legal-unit targets keep the BM25 candidate pool
    # anchored to the governing provision without making the answer generator
    # cite an unverified source.
    if any(term in folded for term in ("nguon goc xe", "quyen so huu", "nghia vu tai chinh")):
        targets.extend(REGISTRATION_BASIS_TARGET_CHUNKS)
    if "co so dang kiem" in folded or ("kiem dinh" in folded and "noi dang ky" in folded):
        targets.append(INSPECTION_CENTER_TARGET_CHUNK)
    if "tham quyen" in folded and "kiem tra kien thuc" in folded:
        targets.extend(GPLX_RECOVERY_AUTHORITY_TARGET_CHUNKS)
    if "le phi dang ky xe" in folded or "nop le phi dang ky" in folded:
        targets.append(REGISTRATION_FEE_TARGET_CHUNK)
    if "bien 5 so" in folded and "bien so dinh danh" in folded:
        targets.append(IDENTIFICATION_PLATE_TRANSITION_TARGET_CHUNK)
    if "chuyen quyen so huu" in folded and "30 ngay" in folded:
        targets.extend((
            "TT-79-2024-BCA::dieu_6::khoan_4::0043",
            OWNERSHIP_TRANSFER_REVOCATION_TARGET_CHUNK,
        ))
    if intent == "red_light_rule":
        targets.append(RED_LIGHT_RULE_TARGET_CHUNK)
    if intent == "gplx_points_test":
        targets.append(GPLX_POINTS_TEST_TARGET_CHUNK)
    if intent == "gplx_points_recovery" and vehicle_type == "car":
        targets.append(GPLX_POINTS_CAR_RECOVERY_TARGET_CHUNK)
    if intent == "ownership_transfer_revocation":
        targets.append(OWNERSHIP_TRANSFER_REVOCATION_TARGET_CHUNK)
    if intent == "identification_plate_management":
        targets.append(IDENTIFICATION_PLATE_MANAGEMENT_TARGET_CHUNK)
    if intent == "expressway_vehicle_restriction":
        targets.append(EXPRESSWAY_RESTRICTION_TARGET_CHUNK)
    if intent == "turn_signal_rule":
        targets.append(TURN_SIGNAL_RULE_TARGET_CHUNK)
    if intent == "two_passenger_exception" and vehicle_type == "motorcycle":
        targets.append(MOTORCYCLE_TWO_PASSENGER_EXCEPTION_TARGET_CHUNK)
    if intent == "first_inspection_exemption":
        targets.append(FIRST_INSPECTION_EXEMPTION_TARGET_CHUNK)
    if intent == "motorcycle_emission_under_5_years":
        targets.append(MOTORCYCLE_EMISSION_UNDER_5_YEARS_TARGET_CHUNK)
    if intent == "pedestrian_crossing_rule":
        targets.append(PEDESTRIAN_CROSSING_TARGET_CHUNK)
    if intent == "implementation_responsibility" and ("thong tu 65" in folded or "tt 65" in folded):
        targets.append(IMPLEMENTATION_RESPONSIBILITY_TT65_TARGET_CHUNK)
    targets.extend(target_chunk_ids_for(intent, vehicle_type, query))
    # Registration-basis targets are only valid for the explicit three-part
    # question (origin, ownership, financial obligation).  Do not let a
    # generic registration/modification profile leak those law-39 chunks into
    # unrelated multi-hop queries.
    if not any(term in folded for term in ("nguon goc xe", "quyen so huu", "nghia vu tai chinh")):
        targets = [item for item in targets if item not in REGISTRATION_BASIS_TARGET_CHUNKS]
    return list(dict.fromkeys(targets))


def _target_chunk_rows(index: dict[str, Any], chunk_ids: list[str]) -> list[dict[str, Any]]:
    wanted = set(chunk_ids)
    rows: list[dict[str, Any]] = []
    for doc in index.get("documents", []):
        chunk_id = str(doc.get("chunk_id") or "")
        if chunk_id not in wanted:
            continue
        rows.append(
            {
                "score": 1_000_000.0 - len(rows),
                "base_score": 0.0,
                "rerank_boost": 1_000_000.0,
                "score_source": "scenario_intent_target",
                **doc,
            }
        )
    rows.sort(key=lambda row: chunk_ids.index(str(row.get("chunk_id") or "")))
    return rows


def _boost_target_results(index: dict[str, Any], rows: list[dict[str, Any]], target_chunk_ids: list[str]) -> list[dict[str, Any]]:
    if not target_chunk_ids:
        return rows
    by_chunk: dict[str, dict[str, Any]] = {str(row.get("chunk_id") or ""): dict(row) for row in rows if row.get("chunk_id")}
    for target_row in _target_chunk_rows(index, target_chunk_ids):
        chunk_id = str(target_row.get("chunk_id") or "")
        existing = by_chunk.get(chunk_id)
        by_chunk[chunk_id] = {**(existing or target_row), **target_row}
    merged = list(by_chunk.values())
    target_order = {chunk_id: index for index, chunk_id in enumerate(target_chunk_ids)}
    merged.sort(
        key=lambda row: (
            0 if str(row.get("chunk_id") or "") in target_order else 1,
            target_order.get(str(row.get("chunk_id") or ""), 999999),
            -float(row.get("score") or 0.0),
            int(row.get("bm25_rank") or 999999),
            str(row.get("chunk_id") or ""),
        )
    )
    return merged


def expand_query(query: str, *, traffic_light: bool | None = None) -> str:
    folded = normalize(query)
    extras = [extra for hint, extra in EXPANSIONS if hint in folded]
    traffic_light = infer_traffic_light_intent(query) if traffic_light is None else traffic_light
    vehicle_type = infer_vehicle_type(query)
    if traffic_light:
        extras.append(TRAFFIC_LIGHT_CANONICAL_PHRASE)
    profile = resolve_evidence_profile(infer_profile_intent(query), vehicle_type, query)
    if profile:
        extras.extend(target.replace("::", " ") for target in profile.target_chunk_ids)
    if "khong co giay phep lai xe" in folded or "khong co gplx" in folded or "khong co bang lai" in folded:
        extras.append("khong co giay phep lai xe ND-168-2024 dieu 18")
    return query if not extras else f"{query} {' '.join(extras)}"


def looks_multihop(query: str) -> bool:
    folded = normalize(query)
    return any(token in folded for token in (" va ", " so sanh ", "dong thoi", "khac gi"))


def _reference_anchor_query(query: str) -> str | None:
    """One bounded lexical subquery, using only concepts present in the input.

    Conversational filler can swamp BM25 on long reference questions. This
    subquery adds no statutory conditions, document IDs or expected answers.
    It is complementary retrieval, not a replacement for the original query.
    """
    folded = normalize(query)
    anchors = [phrase for phrase in (
        "cho thue", "tu lai", "tich hop", "tru diem", "tuoc quyen",
        "kiem dinh", "khi thai", "dang ky", "bien so", "hieu luc",
        "thoi han", "giay phep lai xe", "phuc hoi diem",
    ) if phrase in folded]
    if any(term in folded for term in ("gplx", "bang lai")) and "giay phep lai xe" not in anchors:
        anchors.append("giay phep lai xe")
    return " ".join(anchors) if len(anchors) >= 2 else None


def _search_safe_router(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int,
    force_singlehop: bool = False,
    intent_override: str | None = None,
    vehicle_type_override: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    profile_intent = intent_override or infer_profile_intent(query)
    traffic_light = profile_intent == "traffic_light_violation" if profile_intent else infer_traffic_light_intent(query)
    expanded_query = expand_query(query, traffic_light=traffic_light)
    vehicle_type = vehicle_type_override or infer_vehicle_type(query)
    target_chunk_ids = _intent_target_chunk_ids(profile_intent, vehicle_type, query)
    # Multi-hop remains the default for genuinely compositional questions, but
    # a bounded procedural target is still safe to inject into its candidate
    # pool.  Previously the early return skipped target mapping entirely.
    if looks_multihop(query) and not force_singlehop and not target_chunk_ids:
        return search(index, expanded_query, top_k=top_k), {"router": "multihop_no_filter_expanded"}
    doc_id = infer_doc_id(query)
    topic = infer_topic(query)
    profile = resolve_evidence_profile(profile_intent, vehicle_type, query)
    if (_sanction_intent(profile_intent) or profile) and doc_id is None:
        doc_id = "ND-168-2024"
    if (_sanction_intent(profile_intent) or profile) and topic is None:
        topic = "penalty_points"
    filters: dict[str, Any] = {"router": "singlehop_filter", "doc_id": doc_id, "topic": topic}
    if traffic_light or profile_intent:
        filters["intent"] = profile_intent or "traffic_light_violation"
        filters["vehicle_type"] = vehicle_type
    if profile:
        filters["evidence_profile_id"] = profile.profile_id
        filters["evidence_required_slots"] = list(profile.required_slots)
    if expanded_query != query:
        filters["query_expanded"] = True
    if target_chunk_ids:
        filters["target_chunk_ids"] = target_chunk_ids
    search_top_k = max(top_k, 50) if traffic_light or target_chunk_ids else top_k
    results = search(index, expanded_query, top_k=search_top_k, doc_id=doc_id, topic=topic)
    if not results and (doc_id or topic):
        filters["fallback"] = "full_corpus_empty_filter_result"
        results = search(index, expanded_query, top_k=search_top_k)
    if traffic_light:
        results = _rerank_traffic_light_results(query, results)[:top_k]
    elif target_chunk_ids:
        results = _boost_target_results(index, results, target_chunk_ids)[:top_k]
    return results, filters


def _location_lock_filter_kwargs(parsed: dict[str, Any]) -> dict[str, str]:
    location = parsed.get("parsed_location") or {}
    level = int(parsed.get("level") or 0)
    filters: dict[str, str] = {}
    if level >= 1 and location.get("doc_id"):
        filters["doc_id"] = str(location["doc_id"])
    if level >= 2 and location.get("article"):
        filters["article"] = str(location["article"])
    if level >= 3 and location.get("clause"):
        filters["clause"] = str(location["clause"])
    if level >= 4 and location.get("point"):
        filters["point"] = str(location["point"])
    return filters


def _location_candidate_doc_indexes(index: dict[str, Any], filters: dict[str, str]) -> list[int]:
    return location_candidate_indexes(
        index,
        doc_id=filters.get("doc_id"),
        article=filters.get("article"),
        clause=filters.get("clause"),
        point=filters.get("point"),
    )


def _location_candidate_count(index: dict[str, Any], filters: dict[str, str]) -> int:
    return len(_location_candidate_doc_indexes(index, filters))


def _short_circuit_location_rows(index: dict[str, Any], doc_indexes: list[int], *, top_k: int) -> list[dict[str, Any]]:
    documents = index.get("documents", [])
    rows: list[dict[str, Any]] = []
    for rank, doc_index in enumerate(doc_indexes[:top_k], start=1):
        if doc_index >= len(documents):
            continue
        doc = documents[doc_index]
        rows.append(
            {
                "score": 1_000_000.0 - rank,
                "base_score": 0.0,
                "rerank_boost": 0.0,
                "score_source": "location_index_short_circuit",
                **doc,
            }
        )
    return rows


def _validity_focus_score(row: dict[str, Any]) -> float:
    heading = normalize(str(row.get("heading_text") or ""))
    score = 0.0
    if "hieu luc thi hanh" in heading or "dieu khoan thi hanh" in heading:
        score += 100.0
    if row.get("effective_date"):
        score += 20.0
    if row.get("effective_date_verified"):
        score += 10.0
    if row.get("status_hint"):
        score += 5.0
    return score


def _search_doc_only_validity_focus(
    index: dict[str, Any],
    query: str,
    *,
    doc_id: str,
    top_k: int,
    query_date: str | None,
) -> list[dict[str, Any]]:
    candidates = search(
        index,
        query,
        top_k=max(top_k, 100),
        doc_id=doc_id,
        query_strategy="normalized_rerank",
        query_date=query_date,
        include_zero_score=True,
    )
    rescored = []
    for rank, row in enumerate(candidates, start=1):
        focus = _validity_focus_score(row)
        rescored.append(
            {
                **row,
                "score": focus + float(row.get("score") or 0.0) * 0.01,
                "validity_focus_score": focus,
                "bm25_rank": row.get("bm25_rank") or rank,
            }
        )
    rescored.sort(key=lambda row: (-float(row["score"]), int(row["bm25_rank"]), str(row["chunk_id"])))
    return rescored[:top_k]


def _validity_unresolved_doc_ids(query: str) -> list[str]:
    folded = normalize(query)
    doc_ids: list[str] = []
    if any(term in folded for term in ("gplx", "giay phep lai xe", "sat hach", "luat moi", "luat trat tu")):
        doc_ids.append("LAW-TTATGTDB-2024")
    if any(term in folded for term in ("duong bo", "duong dang khai thac", "thi cong", "cong trinh duong", "bao hanh")):
        doc_ids.append("LAW-DUONGBO-2024")
    if any(term in folded for term in ("dang ky", "bien so", "chung nhan dang ky")):
        doc_ids.extend(["TT-79-2024-BCA", "LAW-TTATGTDB-2024"])
    for doc_id in VALIDITY_FALLBACK_DOC_IDS:
        if doc_id not in doc_ids:
            doc_ids.append(doc_id)
    return doc_ids


def _transition_detail_query(query: str) -> bool:
    folded = normalize(query)
    return any(
        term in folded
        for term in (
            "doi cap lai",
            "cap lai",
            "chua doi",
            "duoc tiep tuc",
            "duoc dung",
            "duoc lai",
            "hang nao",
            "loai xe",
            "xe nao",
        )
    )


def _search_unresolved_validity_focus(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int,
    query_date: str | None,
) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    for doc_id in _validity_unresolved_doc_ids(query):
        if _transition_detail_query(query):
            merged.extend(
                search(
                    index,
                    query,
                    top_k=top_k,
                    doc_id=doc_id,
                    query_strategy="normalized_rerank",
                    query_date=query_date,
                )
            )
        else:
            merged.extend(_search_doc_only_validity_focus(index, query, doc_id=doc_id, top_k=top_k, query_date=query_date))
    deduped: dict[str, dict[str, Any]] = {}
    for row in merged:
        chunk_id = str(row.get("chunk_id") or "")
        if not chunk_id:
            continue
        previous = deduped.get(chunk_id)
        if previous is None or float(row.get("score") or 0.0) > float(previous.get("score") or 0.0):
            deduped[chunk_id] = row
    rows = list(deduped.values())
    rows.sort(key=lambda row: (-float(row.get("score") or 0.0), int(row.get("bm25_rank") or 999999), str(row.get("chunk_id"))))
    return rows[:top_k]


def _search_validity_location_locked(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int,
    query_date: str | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    parsed = parse_legal_location(query, documents=index.get("documents", []))
    location_lock = {
        "applied": False,
        "detected": bool(parsed.get("detected")),
        "ambiguous": bool(parsed.get("ambiguous")),
        "validity_query": bool(parsed.get("validity_query")),
        "confidence": parsed.get("confidence"),
        "level": int(parsed.get("level") or 0),
        "parsed_location": parsed.get("parsed_location") or {},
        "candidate_count": 0,
        "candidate_count_total": 0,
        "candidate_count_ranked": 0,
        "short_circuit": False,
        "score_source": None,
        "reason": parsed.get("reason"),
        "fallback_reason": None,
    }
    filters: dict[str, Any] = {
        "router": "bm25_validity_location_locked_candidate",
        "query_strategy": "normalized_rerank",
        "query_date": query_date,
        "location_lock": location_lock,
    }
    split_doc_ids = (parsed.get("parsed_location") or {}).get("doc_ids", [])
    if len(split_doc_ids) > 1 and parsed.get("validity_query") and not parsed.get("ambiguous"):
        rows = [row for doc_id in split_doc_ids for row in _search_doc_only_validity_focus(
            index, query, doc_id=doc_id, top_k=top_k, query_date=query_date)]
        rows.sort(key=lambda row: (-float(row["score"]), str(row["chunk_id"])))
        filters["fallback"] = "split_doc_validity_focus"
        return rows[:top_k], filters
    if parsed.get("ambiguous"):
        location_lock["fallback_reason"] = str(parsed.get("reason") or "ambiguous_citation")
        if parsed.get("reason") in {"unknown_explicit_symbol", "ambiguous_explicit_symbol", "multiple_explicit_symbols"}:
            filters["fallback"] = "explicit_symbol_unresolved"
            return [], filters
        if parsed.get("validity_query"):
            rows = _search_unresolved_validity_focus(index, query, top_k=top_k, query_date=query_date)
            filters["fallback"] = "validity_intent_unresolved_location"
        else:
            rows, safe_filters = _search_safe_router(index, query, top_k=top_k)
            filters["fallback"] = "bm25_safe_router_for_unresolved_location"
            filters["fallback_filters"] = safe_filters
        return rows, filters
    hard_lock_allowed = bool(parsed.get("lockable")) and not (parsed.get("validity_query") and int(parsed.get("level") or 0) < 4)
    if hard_lock_allowed:
        lock_filters = _location_lock_filter_kwargs(parsed)
        candidate_count = _location_candidate_count(index, lock_filters)
        location_lock["candidate_count"] = candidate_count
        location_lock["candidate_count_total"] = candidate_count
        if candidate_count:
            candidate_doc_indexes = _location_candidate_doc_indexes(index, lock_filters)
            short_circuit_allowed = bool(
                candidate_doc_indexes
                and (
                    candidate_count == 1
                    or (location_lock["level"] == 4 and not location_lock["validity_query"])
                )
            )
            if short_circuit_allowed:
                rows = _short_circuit_location_rows(index, candidate_doc_indexes, top_k=top_k)
                if rows:
                    location_lock["applied"] = True
                    location_lock["candidate_count_ranked"] = len(rows)
                    location_lock["short_circuit"] = True
                    location_lock["score_source"] = "location_index_short_circuit"
                    filters["location_filter"] = lock_filters
                    return rows, filters
            rows = search(
                index,
                query,
                top_k=top_k,
                query_strategy="normalized_rerank",
                query_date=query_date,
                include_zero_score=location_lock["level"] >= 2,
                **lock_filters,
            )
            if rows:
                location_lock["applied"] = True
                location_lock["candidate_count_ranked"] = len(rows)
                location_lock["score_source"] = "bm25_locked_normalized_rerank"
                filters["location_filter"] = lock_filters
                return rows, filters
        location_lock["fallback_reason"] = "no_matching_location"
        if location_lock["level"] >= 2:
            rows, safe_filters = _search_safe_router(index, query, top_k=top_k)
            filters["fallback"] = "bm25_safe_router_for_unresolved_location"
            filters["fallback_filters"] = safe_filters
            return rows, filters
    elif parsed.get("detected"):
        location_lock["fallback_reason"] = (
            "validity_query_uses_unlocked_rerank"
            if parsed.get("validity_query") and int(parsed.get("level") or 0) < 4
            else str(parsed.get("reason") or "not_lockable")
        )
        if int(parsed.get("level") or 0) == 0 and parsed.get("validity_query"):
            rows = _search_unresolved_validity_focus(index, query, top_k=top_k, query_date=query_date)
            filters["fallback"] = "validity_intent_unresolved_location"
            return rows, filters
        if int(parsed.get("level") or 0) == 1:
            doc_id = (parsed.get("parsed_location") or {}).get("doc_id")
            if parsed.get("validity_query") and doc_id:
                rows = _search_doc_only_validity_focus(index, query, doc_id=str(doc_id), top_k=top_k, query_date=query_date)
                filters["fallback"] = "doc_only_validity_focus"
                return rows, filters
            rows, safe_filters = _search_safe_router(index, query, top_k=top_k)
            filters["fallback"] = "bm25_safe_router_for_doc_only_location"
            filters["fallback_filters"] = safe_filters
            return rows, filters
        if int(parsed.get("level") or 0) >= 2 and parsed.get("validity_query"):
            doc_id = (parsed.get("parsed_location") or {}).get("doc_id")
            if doc_id:
                rows = _search_doc_only_validity_focus(index, query, doc_id=str(doc_id), top_k=top_k, query_date=query_date)
                filters["fallback"] = "doc_validity_focus_for_unresolved_location"
                return rows, filters
    rows = search(index, query, top_k=top_k, query_strategy="normalized_rerank", query_date=query_date)
    if not rows:
        location_lock["fallback_reason"] = "unlocked_normalized_rerank_empty"
    location_lock["candidate_count_ranked"] = len(rows)
    return rows, filters


def _traffic_light_score(query: str, row: dict[str, Any]) -> float:
    haystack = " ".join(
        str(row.get(field) or "")
        for field in ("chunk_id", "doc_id", "title", "text", "content", "excerpt", "enriched_text")
    )
    folded = normalize(haystack)
    score = 0.0
    if any(term in folded for term in ("den tin hieu", "tin hieu giao thong", "den do")):
        score += 25.0
    if "khong chap hanh hieu lenh" in folded:
        score += 15.0
    if str(row.get("doc_id") or "") == "ND-168-2024":
        score += 5.0
    vehicle_type = infer_vehicle_type(query)
    profile = resolve_evidence_profile("traffic_light_violation", vehicle_type, query)
    if profile and str(row.get("chunk_id") or "") in set(profile.target_chunk_ids):
        score += 50.0
    if any(term in folded for term in TRAFFIC_LIGHT_NEGATIVE_TERMS) and not any(term in folded for term in TRAFFIC_LIGHT_SIGNAL_TERMS):
        score -= 20.0
    return score


def _rerank_traffic_light_results(query: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rescored = []
    for rank, row in enumerate(rows, start=1):
        base_score = float(row.get("score") or 0.0)
        rescored.append(
            {
                **row,
                "score": base_score + _traffic_light_score(query, row),
                "bm25_rank": row.get("bm25_rank") or rank,
            }
        )
    rescored.sort(key=lambda row: (-float(row["score"]), int(row["bm25_rank"]), str(row["chunk_id"])))
    return rescored


def _routed_intent(query: str) -> bool:
    folded = normalize(query)
    if any(hint in folded for hint in ("hieu luc", "chuyen tiep", "bai bo", "thay the", "het han")):
        return False
    return bool(
        infer_doc_id(query)
        or any(hint in folded for hint in ("dinh nghia", "duoc dinh nghia", "bao gom nhung gi", "thu tuc", "chung nhan dang ky"))
    )


def _search_framework_scenario_candidate(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int,
    candidate_k: int,
    query_date: str | None,
    scenario_route_plan: ScenarioRoutePlan | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    plan = scenario_route_plan or build_scenario_route(query, query_date=query_date)
    filters: dict[str, Any] = {
        "router": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "scenario_route": plan.to_runtime_filters(),
    }
    if plan.decision == "bypass_legal_location":
        rows, delegated_filters = _search_validity_location_locked(index, query, top_k=top_k, query_date=query_date)
        filters["delegated_filters"] = delegated_filters
        return rows, filters
    if plan.decision == "rf15_ask_clarification":
        filters["rf15"] = {"vague_query_blocked": True, "clarification_required": True}
        return [], filters
    if plan.decision == "rf15_branch_scenarios":
        per_scenario_k = min(max(top_k, 10), max(candidate_k, top_k))
        merged: dict[str, dict[str, Any]] = {}
        branch_filters = []
        for branch_number, retrieval_query in enumerate(plan.retrieval_queries, start=1):
            rows, delegated = _search_safe_router(index, retrieval_query, top_k=per_scenario_k, force_singlehop=True)
            branch_filters.append({"scenario": branch_number, "query_sha256": hashlib.sha256(retrieval_query.encode("utf-8")).hexdigest(), "ranked_count": len(rows)})
            for row in rows:
                key = str(row.get("chunk_id") or "")
                if key:
                    merged.setdefault(key, {**row, "rf15_scenarios": []})["rf15_scenarios"].append(branch_number)
        filters["rf15"] = {"vague_query_blocked": True, "branch_count": len(plan.retrieval_queries), "branches": branch_filters}
        return sorted(merged.values(), key=lambda row: -float(row.get("score") or 0))[:top_k], filters
    if plan.decision == "fallback_safe_router":
        rows, delegated_filters = _search_safe_router(index, query, top_k=top_k)
        filters["fallback"] = "bm25_safe_router_for_low_confidence_scenario"
        filters["delegated_filters"] = delegated_filters
        return rows, filters

    per_issue_k = min(max(top_k, 10), max(candidate_k, top_k))
    merged: dict[str, dict[str, Any]] = {}
    issue_filters = []
    issues = plan.parse.issues if plan.parse is not None else ()
    for issue, retrieval_query in zip(issues, plan.retrieval_queries):
        issue_intent = _intent_for_action(issue.action)
        issue_vehicle_type = infer_vehicle_type(" ".join(issue.vehicle_type))
        rows, delegated_filters = _search_safe_router(
            index,
            retrieval_query,
            top_k=per_issue_k,
            force_singlehop=True,
            intent_override=issue_intent,
            vehicle_type_override=issue_vehicle_type,
        )
        issue_filters.append(
            {
                "issue_id": issue.issue_id,
                "ranked_count": len(rows),
                "delegated_router": delegated_filters.get("router"),
                "intent": delegated_filters.get("intent"),
                "vehicle_type": delegated_filters.get("vehicle_type"),
                "fallback": delegated_filters.get("fallback"),
            }
        )
        for source_rank, row in enumerate(rows, start=1):
            chunk_id = str(row.get("chunk_id") or "")
            if not chunk_id:
                continue
            candidate = {
                **row,
                "scenario_issue_ids": [issue.issue_id],
                "primary_issue_id": issue.issue_id,
                "source_rank": source_rank,
                "source_variant": RETRIEVER_BM25_SAFE_ROUTER,
            }
            previous = merged.get(chunk_id)
            if previous is None:
                merged[chunk_id] = candidate
                continue
            issue_ids = list(previous.get("scenario_issue_ids") or [])
            if issue.issue_id not in issue_ids:
                issue_ids.append(issue.issue_id)
            previous["scenario_issue_ids"] = issue_ids
            previous["scenario_match_count"] = len(issue_ids)
            if float(candidate.get("score") or 0.0) > float(previous.get("score") or 0.0):
                previous.update(
                    {
                        "score": candidate.get("score"),
                        "base_score": candidate.get("base_score"),
                        "bm25_rank": candidate.get("bm25_rank"),
                        "primary_issue_id": candidate.get("primary_issue_id"),
                        "source_rank": candidate.get("source_rank"),
                    }
                )
    rows = list(merged.values())
    for row in rows:
        row["scenario_match_count"] = len(row.get("scenario_issue_ids") or [])
        row["score"] = float(row.get("score") or 0.0) + (0.01 * row["scenario_match_count"])
    rows.sort(
        key=lambda row: (
            -float(row.get("score") or 0.0),
            int(row.get("source_rank") or row.get("bm25_rank") or 999999),
            str(row.get("chunk_id") or ""),
        )
    )
    filters["scenario_issue_filters"] = issue_filters
    return rows[:top_k], filters


def run_variant(
    *,
    variant: str,
    query: str,
    index: dict[str, Any],
    top_k: int,
    candidate_k: int,
    query_date: str | None = None,
    scenario_route_plan: ScenarioRoutePlan | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if variant == RETRIEVER_BM25_BASELINE:
        return search(index, query, top_k=top_k), {"doc_id": None, "topic": None}
    if variant == RETRIEVER_BM25_VALIDITY_CANDIDATE:
        return search(index, query, top_k=top_k, query_strategy="normalized_rerank", query_date=query_date), {
            "router": "bm25_validity_candidate",
            "query_strategy": "normalized_rerank",
            "query_date": query_date,
        }
    if variant == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
        return _search_validity_location_locked(index, query, top_k=top_k, query_date=query_date)
    if variant == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
        return _search_framework_scenario_candidate(index, query, top_k=top_k, candidate_k=candidate_k, query_date=query_date, scenario_route_plan=scenario_route_plan)
    if variant == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE:
        rows, filters = _search_framework_scenario_candidate(index, query, top_k=top_k, candidate_k=candidate_k, query_date=query_date, scenario_route_plan=scenario_route_plan)
        filters = {
            **filters,
            "router": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            "langgraph_adapter": {
                "adapter": "production_dispatcher",
                "underlying_retrieval": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
                "graphiti_enabled": False,
            },
        }
        return rows, filters
    if variant == RETRIEVER_BM25_SAFE_ROUTER:
        return _search_safe_router(index, query, top_k=top_k)
    if variant == RETRIEVER_ROUTED_INTENT_RERANK:
        if not _routed_intent(query):
            rows, filters = _search_safe_router(index, query, top_k=top_k)
            filters["runtime_rerank"] = {"variant": variant, "routed": False, "candidate_k": candidate_k}
            return rows, filters
        candidates, filters = _search_safe_router(index, query, top_k=candidate_k)
        query_terms = set(normalize(query).split())
        rescored = []
        for rank, row in enumerate(candidates, start=1):
            haystack = " ".join(str(row.get(field) or "") for field in ("chunk_id", "doc_id", "title"))
            overlap = len(query_terms & set(normalize(haystack).split()))
            rescored.append({**row, "score": float(row.get("score") or 0.0) + overlap + (1.0 / max(rank, 1)), "bm25_rank": rank})
        rescored.sort(key=lambda row: (-float(row["score"]), int(row["bm25_rank"]), str(row["chunk_id"])))
        filters["runtime_rerank"] = {"variant": variant, "routed": True, "candidate_k": candidate_k}
        return rescored[:top_k], filters
    raise ValueError(f"unsupported retriever variant: {variant!r}")


def _merge_candidate_pool_rows(
    primary_rows: list[dict[str, Any]],
    fallback_rows: list[dict[str, Any]],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    """Interleave bounded safe-router and unfiltered fallback candidates."""

    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index in range(max(len(primary_rows), len(fallback_rows))):
        for rows in (primary_rows, fallback_rows):
            if index >= len(rows):
                continue
            row = rows[index]
            chunk_id = str(row.get("chunk_id") or "")
            if not chunk_id or chunk_id in seen:
                continue
            seen.add(chunk_id)
            merged.append(dict(row))
            if len(merged) >= limit:
                return merged
    return merged


def _expand_article_clause_candidates(
    pool_rows: list[dict[str, Any]],
    chunks_by_article: dict[str, list[dict[str, Any]]],
    chunks_by_id: dict[str, dict[str, Any]],
    *,
    max_seed_articles: int = 3,
    max_per_article: int = 3,
    max_total_added: int = 8,
    pool_limit: int = 50,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Pull missing statutory sibling clauses for articles already hit in top pool rows."""
    seen_ids = {str(row.get("chunk_id") or "") for row in pool_rows if row.get("chunk_id")}
    seeded_articles: list[str] = []
    seeded_set: set[str] = set()
    for row in pool_rows[:10]:
        cid = str(row.get("chunk_id") or "")
        chunk = chunks_by_id.get(cid) or row
        art_key, _, app_key = extract_legal_location(chunk)
        if app_key is not None or not art_key or art_key in seeded_set:
            continue
        seeded_set.add(art_key)
        seeded_articles.append(art_key)
        if len(seeded_articles) >= max_seed_articles:
            break

    added_rows: list[dict[str, Any]] = []
    added_ids: list[str] = []
    for art_key in seeded_articles:
        added_for_article = 0
        for chunk in chunks_by_article.get(art_key, []):
            if len(added_rows) >= max_total_added or added_for_article >= max_per_article:
                break
            cid = str(chunk.get("chunk_id") or "")
            if not cid or cid in seen_ids:
                continue
            seen_ids.add(cid)
            added_rows.append(
                {
                    "chunk_id": cid,
                    "doc_id": chunk.get("doc_id"),
                    "score": None,
                    "bm25_rank": None,
                    "source_variant": "article_clause_pull",
                }
            )
            added_ids.append(cid)
            added_for_article += 1

    if not added_rows:
        return list(pool_rows), {
            "applied": False,
            "seeded_articles": seeded_articles,
            "added_count": 0,
            "added_chunk_ids": [],
        }

    # Keep at least the top-10 pool rows intact while staying bounded at pool_limit.
    kept_limit = max(min(len(pool_rows), 10), pool_limit - len(added_rows))
    expanded = list(pool_rows[:kept_limit]) + added_rows
    return expanded[:pool_limit], {
        "applied": True,
        "seeded_articles": seeded_articles,
        "added_count": len(added_rows),
        "added_chunk_ids": added_ids,
    }


class RuntimeRetriever:
    def __init__(self, config: RuntimeRetrieverConfig | None = None, *, reranker: RerankerLike | None = None) -> None:
        self.config = config or config_from_env()
        self.config = self._with_safe_corpus_fallback(self.config)
        self._chunks: list[dict[str, Any]] | None = None
        self._chunks_by_id: dict[str, dict[str, Any]] | None = None
        self._chunks_by_article: dict[str, list[dict[str, Any]]] | None = None
        self._index: dict[str, Any] | None = None
        self._reranker = reranker

    @property
    def reranker(self) -> RerankerLike | None:
        if not self.config.reranker_enabled:
            return None
        if self._reranker is None:
            self._reranker = OnnxCrossEncoderReranker(
                self.config.reranker_model_path,
                batch_size=self.config.reranker_batch_size,
                intra_op_threads=self.config.reranker_threads,
            )
        return self._reranker

    @staticmethod
    def _with_safe_corpus_fallback(config: RuntimeRetrieverConfig) -> RuntimeRetrieverConfig:
        """Avoid booting against a truncated legacy corpus artifact.

        Older worktrees may retain ``data/laws/chunks/corpus_v1_chunks.jsonl``
        as a tiny placeholder after an interrupted benchmark/export.  The
        production release is versioned under ``runtime/corpus/current``.
        Only the known legacy path is redirected; custom fixtures and explicit
        alternate corpus paths remain untouched.
        """
        chunks_path = Path(config.chunks_path)
        if chunks_path.name != "corpus_v1_chunks.jsonl":
            return config
        if not chunks_path.exists() or chunks_path.stat().st_size >= 10_000:
            return config
        current = chunks_path.parent.parent / "runtime" / "corpus" / "current" / chunks_path.name
        if not current.exists() or current.stat().st_size <= chunks_path.stat().st_size:
            return config
        return replace(config, chunks_path=current)

    @property
    def chunks(self) -> list[dict[str, Any]]:
        if self._chunks is None:
            self._chunks = load_jsonl(self.config.chunks_path)
        return self._chunks

    @property
    def chunks_by_id(self) -> dict[str, dict[str, Any]]:
        if self._chunks_by_id is None:
            self._chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in self.chunks}
        return self._chunks_by_id

    @property
    def chunks_by_article(self) -> dict[str, list[dict[str, Any]]]:
        if self._chunks_by_article is None:
            grouped: dict[str, list[dict[str, Any]]] = {}
            for chunk in self.chunks:
                art_key, _, app_key = extract_legal_location(chunk)
                if app_key is not None or not art_key:
                    continue
                grouped.setdefault(art_key, []).append(chunk)
            self._chunks_by_article = grouped
        return self._chunks_by_article

    @property
    def index(self) -> dict[str, Any]:
        if self._index is None:
            self._index = build_bm25_index(self.chunks, text_mode=self.config.bm25_text_mode)
        return self._index

    def retrieve(
        self,
        query: str,
        *,
        request_id: str | None = None,
        query_date: str | None = None,
        scenario_route_plan: ScenarioRoutePlan | None = None,
    ) -> dict[str, Any]:
        request_id = request_id or str(uuid.uuid4())
        started = time.perf_counter()
        cold_start = self._index is None
        index_started = time.perf_counter()
        index = self.index
        index_latency_ms = (time.perf_counter() - index_started) * 1000
        if scenario_route_plan is None and self.config.variant in {
            RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        }:
            scenario_route_plan = build_scenario_route(
                query,
                query_date=query_date or self.config.query_date,
            )
        search_started = time.perf_counter()
        rows, filters = run_variant(
            variant=self.config.variant,
            query=query,
            index=index,
            top_k=self.config.top_k,
            candidate_k=self.config.candidate_k,
            query_date=query_date or self.config.query_date,
            scenario_route_plan=scenario_route_plan,
        )
        search_latency_ms = (time.perf_counter() - search_started) * 1000
        configured_pool_k = max(self.config.candidate_k, self.config.reranker_candidate_k if self.config.reranker_enabled else 0)
        candidate_pool_k = min(max(self.config.top_k, configured_pool_k), 50)
        pool_started = time.perf_counter()
        candidate_pool_rows, candidate_pool_filters = run_variant(
            variant=self.config.variant,
            query=query,
            index=index,
            top_k=candidate_pool_k,
            candidate_k=self.config.candidate_k,
            query_date=query_date or self.config.query_date,
            scenario_route_plan=scenario_route_plan,
        )
        if self.config.variant == RETRIEVER_BM25_SAFE_ROUTER:
            fallback_rows = search(index, query, top_k=candidate_pool_k)
            candidate_pool_rows = _merge_candidate_pool_rows(
                candidate_pool_rows,
                fallback_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "candidate_pool_merge": {
                    "strategy": "interleave_safe_router_bm25_base",
                    "bounded_k": candidate_pool_k,
                    "fallback": "bm25_base_unfiltered",
                },
            }
            anchor_query = _reference_anchor_query(query)
            if infer_profile_intent(query) is None and infer_doc_id(query) is None and anchor_query:
                anchor_rows = search(index, anchor_query, top_k=candidate_pool_k)
                candidate_pool_rows = _merge_candidate_pool_rows(
                    candidate_pool_rows, anchor_rows, limit=candidate_pool_k,
                )
                candidate_pool_filters["reference_anchor_query"] = {
                    "applied": True, "query_sha256": query_hash(anchor_query),
                    "bounded_k": candidate_pool_k,
                }
        if self.config.article_clause_expansion_enabled:
            candidate_pool_rows, pull_meta = _expand_article_clause_candidates(
                candidate_pool_rows,
                self.chunks_by_article,
                self.chunks_by_id,
                max_per_article=self.config.article_clause_pull_max_per_article,
                pool_limit=candidate_pool_k,
            )
            candidate_pool_filters = {**candidate_pool_filters, "article_clause_pull": pull_meta}
        candidate_pool_latency_ms = (time.perf_counter() - pool_started) * 1000
        reranker_metadata = {"enabled": self.config.reranker_enabled, "applied": False, "fallback": None, "latency_ms": 0.0}
        claim_union_metadata: dict[str, Any] = {
            "enabled": self.config.claim_evidence_union_enabled,
            "applied": False,
            "is_multi_claim": False,
            "claims": [],
            "claim_to_citations": {},
            "stats": {},
            "fallback": None,
        }
        if self.config.reranker_enabled:
            try:
                active_reranker = self.reranker
            except Exception as exc:
                active_reranker = None
                reranker_metadata["fallback"] = type(exc).__name__
            if active_reranker is not None:
                rerank_input_rows = candidate_pool_rows[: self.config.reranker_candidate_k]
                if self.config.article_clause_expansion_enabled:
                    in_window = {str(r.get("chunk_id") or "") for r in rerank_input_rows}
                    extra_pulled = [
                        r for r in candidate_pool_rows[self.config.reranker_candidate_k :]
                        if r.get("source_variant") == "article_clause_pull" and str(r.get("chunk_id") or "") not in in_window
                    ]
                    if extra_pulled:
                        rerank_input_rows = (rerank_input_rows + extra_pulled)[:candidate_pool_k]
                if self.config.claim_evidence_union_enabled:
                    rows, measured, union_meta = rerank_with_claim_union_fallback(
                        query=query,
                        rows=rerank_input_rows,
                        chunks_by_id=self.chunks_by_id,
                        reranker=active_reranker,
                        top_k=self.config.top_k,
                        max_latency_ms=self.config.reranker_max_latency_ms,
                        enable_article_clause_expansion=self.config.article_clause_expansion_enabled,
                    )
                    reranker_metadata.update(measured)
                    claim_union_metadata.update(union_meta)
                else:
                    rows, measured = rerank_with_fallback(
                        query=query,
                        rows=rerank_input_rows,
                        chunks_by_id=self.chunks_by_id,
                        reranker=active_reranker,
                        top_k=self.config.top_k,
                        max_latency_ms=self.config.reranker_max_latency_ms,
                    )
                    reranker_metadata.update(measured)
        ranking_started = time.perf_counter()
        ranked_chunks = []
        for rank, row in enumerate(rows, start=1):
            chunk_id = str(row["chunk_id"])
            chunk = self.chunks_by_id.get(chunk_id) or {}
            scenario_metadata = {
                key: row[key]
                for key in (
                    "scenario_issue_ids",
                    "primary_issue_id",
                    "source_rank",
                    "source_variant",
                    "p4_selection_reason",
                    "p4_admitted_by_claims",
                )
                if key in row
            }
            if "scenario_issue_ids" in row:
                scenario_metadata["scenario_supported_issue_ids"] = _scenario_supported_issue_ids(
                    chunk=chunk,
                    row=row,
                    filters=filters,
                )
            ranked_chunks.append(
                {
                    "rank": rank,
                    "chunk_id": chunk_id,
                    "doc_id": row.get("doc_id") or chunk.get("doc_id"),
                    "score": row.get("score"),
                    "bm25_rank": row.get("bm25_rank"),
                    "title": chunk.get("title"),
                    **scenario_metadata,
                }
            )
        candidate_pool = []
        for pool_rank, row in enumerate(candidate_pool_rows[:candidate_pool_k], start=1):
            chunk_id = str(row["chunk_id"])
            chunk = self.chunks_by_id.get(chunk_id) or {}
            candidate_pool.append(
                {
                    "rank": pool_rank,
                    "pool_rank": pool_rank,
                    "chunk_id": chunk_id,
                    "doc_id": row.get("doc_id") or chunk.get("doc_id"),
                    "score": row.get("score"),
                    "bm25_rank": row.get("bm25_rank"),
                    "title": chunk.get("title"),
                }
            )
        ranking_latency_ms = (time.perf_counter() - ranking_started) * 1000
        latency_ms = (time.perf_counter() - started) * 1000
        return {
            "request_id": request_id,
            "retriever_variant": self.config.variant,
            "config_version": self.config.config_version,
            "top_k": self.config.top_k,
            "candidate_k": candidate_pool_k,
            "bm25_text_mode": self.config.bm25_text_mode,
            "latency_ms": latency_ms,
            "cold_start": cold_start,
            "stage_timings_ms": {
                "index_load": index_latency_ms,
                "search": search_latency_ms,
                "candidate_pool": candidate_pool_latency_ms,
                "ranked_chunks": ranking_latency_ms,
                "total": latency_ms,
            },
            "query_sha256": query_hash(query),
            "retrieved_chunk_ids": [row["chunk_id"] for row in ranked_chunks],
            "retrieved_doc_ids": [row["doc_id"] for row in ranked_chunks],
            "ranked_chunks": ranked_chunks,
            "candidate_pool_ids": [row["chunk_id"] for row in candidate_pool],
            "candidate_pool": candidate_pool,
            "candidate_pool_metadata": {
                "requested_k": self.config.candidate_k,
                "bounded_k": candidate_pool_k,
                "returned_count": len(candidate_pool),
                "deep_pool_exported": self.config.variant == RETRIEVER_BM25_SAFE_ROUTER,
                "filters_applied": candidate_pool_filters,
            },
            "reranker": reranker_metadata,
            "claim_evidence_union": claim_union_metadata,
            "filters": filters,
            "error": None,
            "fallback": None,
        }


def retrieve(query: str, *, request_id: str | None = None, query_date: str | None = None, config: RuntimeRetrieverConfig | None = None) -> dict[str, Any]:
    return RuntimeRetriever(config).retrieve(query, request_id=request_id, query_date=query_date)
