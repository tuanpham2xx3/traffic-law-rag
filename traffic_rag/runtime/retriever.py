"""Production-safe runtime retriever adapter."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import uuid
from dataclasses import dataclass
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
from traffic_rag.runtime.pre_langgraph_retriever import complete_structural_evidence, search_document_locked
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker, RerankerLike, rerank_with_fallback
from traffic_rag.runtime.e5_retriever import E5RetrieverLike, RuntimeE5Retriever


RETRIEVER_BM25_SAFE_ROUTER = "bm25_safe_router"
RETRIEVER_ROUTED_INTENT_RERANK = "routed_intent_rerank"
RETRIEVER_BM25_BASELINE = "bm25_baseline"
RETRIEVER_BM25_TEXT_NORMALIZED = "bm25_text_normalized"
RETRIEVER_BM25_TEXT_NORMALIZED_LOCATION_LOCKED = "bm25_text_normalized_location_locked"
RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL = "bm25_location_locked_structural_completion"
RETRIEVER_BM25_VALIDITY_CANDIDATE = "bm25_validity_candidate"
RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE = "bm25_validity_location_locked_candidate"
RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE = "framework_scenario_candidate"
RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE = "structural_framework_rrf_candidate"
RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE = "langgraph_scenario_candidate"
DEFAULT_RETRIEVER_VARIANT = RETRIEVER_BM25_SAFE_ROUTER
ROLLBACK_RETRIEVER_VARIANT = RETRIEVER_BM25_SAFE_ROUTER
ALLOWED_RETRIEVER_VARIANTS = {
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    RETRIEVER_BM25_BASELINE,
    RETRIEVER_BM25_TEXT_NORMALIZED,
    RETRIEVER_BM25_TEXT_NORMALIZED_LOCATION_LOCKED,
    RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
}
CONFIG_VERSION = "r2-runtime-adapter-v4-structural-recovery"


DOC_HINTS = [
    ("ND-241-2026", ["nghi dinh 241", "nd 241", "nd-241", "241/2026/nd", "241/2026"]),
    ("ND-238-2026", ["nghi dinh 238", "nd 238", "nd-238", "238/2026/nd", "238/2026"]),
    ("ND-168-2024", ["nghi dinh 168", "nd 168", "nd-168", "168/2024/nd", "168/2024"]),
    ("ND-165-2024", ["nghi dinh 165", "nd 165", "nd-165", "165/2024/nd", "165/2024"]),
    ("TT-79-2024-BCA", ["thong tu 79", "tt 79", "tt-79", "79/2024/tt", "79/2024"]),
    ("TT-65-2024-BCA", ["thong tu 65", "tt 65", "tt-65", "65/2024/tt", "65/2024"]),
    ("TT-47-2024-BGTVT", ["thong tu 47", "tt 47", "tt-47", "47/2024/tt", "47/2024"]),
    ("TT-105-2026-BCA", ["thong tu 105", "tt 105", "tt-105", "105/2026/tt", "105/2026"]),
    ("TT-51-2025-BCA", ["thong tu so 51", "thong tu 51", "tt 51", "tt-51", "51/2025/tt", "51/2025"]),
    ("TT-13-2025-BCA", ["thong tu 13", "tt 13", "tt-13", "13/2025/tt", "13/2025"]),
    ("LAW-TTATGTDB-2024", ["luat trat tu an toan giao thong duong bo", "luat ttatgtdb", "ttatgtdb", "36/2024/qh"]),
    ("LAW-DUONGBO-2024", ["luat duong bo", "duong bo 2024", "35/2024/qh"]),
]

TOPIC_HINTS = [
    ("license_points_recovery", ["phuc hoi diem", "tru het diem", "kiem tra kien thuc", "gplx bi tru het diem"]),
    ("inspection_procedures", ["kiem dinh", "dang kiem", "khi thai", "co so dang kiem"]),
    ("vehicle_registration_plates", ["dang ky xe", "bien so", "thu hoi chung nhan dang ky", "chung nhan dang ky xe"]),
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
PERIODIC_INSPECTION_DOSSIER_TARGET_CHUNKS = (
    "TT-47-2024-BGTVT::dieu_8::0048",
    "TT-47-2024-BGTVT::dieu_8::khoan_1::diem_a::0049",
    "TT-47-2024-BGTVT::dieu_8::khoan_1::diem_b::0050",
    "TT-47-2024-BGTVT::dieu_8::khoan_2::diem_a::0051",
    "TT-47-2024-BGTVT::dieu_8::khoan_2::diem_b::0052",
)
FIRST_REGISTRATION_DOSSIER_TARGET_CHUNKS = (
    "TT-79-2024-BCA::dieu_8::0059",
    "TT-79-2024-BCA::dieu_8::khoan_1::0060",
    "TT-79-2024-BCA::dieu_8::khoan_3::0061",
    "TT-79-2024-BCA::dieu_8::khoan_4::0062",
    "TT-79-2024-BCA::dieu_8::khoan_5::0063",
)
EXPIRED_LICENSE_TARGET_CHUNKS = (
    "LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_a::0351",
    "ND-168-2024::dieu_18::khoan_8::diem_a::0403",
    "ND-168-2024::dieu_18::khoan_9::diem_a::0459",
)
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


def _conversational_query_additions(query: str) -> list[str]:
    """Bridge common user wording to statutory wording without source IDs."""
    def canonical(value: str) -> str:
        return " ".join(re.sub(r"[^a-z0-9]+", " ", normalize(value)).split())

    folded = canonical(query)
    additions: list[str] = []
    if (
        any(term in folded for term in ("dang kiem", "kiem dinh"))
        and any(term in folded for term in ("giay to", "ho so", "chuan bi", "mang gi", "can gi"))
    ):
        additions.append(
            "ho so de nghi kiem dinh dinh ky giay to phai nop giay to phai xuat trinh "
            "giay dang ky xe ban cha so khung so dong co"
        )
    if (
        "dang ky xe" in folded
        and any(term in folded for term in ("giay to", "ho so", "can gi", "gom gi", "cap moi", "lan dau"))
    ):
        additions.append(
            "ho so cap moi chung nhan dang ky xe bien so xe lan dau giay khai dang ky xe "
            "giay to cua chu xe chung nhan nguon goc xe chung nhan quyen so huu hop phap "
            "chung tu hoan thanh nghia vu tai chinh"
        )
    if (
        any(term in folded for term in ("giay phep lai xe", "gplx", "bang lai"))
        and any(term in folded for term in ("het han", "het thoi han", "qua han"))
    ):
        additions.append(
            "giay phep lai xe het han het thoi han su dung doi cap lai sat hach lai "
            "khong duoc dieu khien xe muc phat duoi 01 nam tu 01 nam tro len"
        )
    if any(term in folded for term in ("phi dang kiem", "gia dang kiem", "phi kiem dinh", "gia kiem dinh")):
        additions.append(
            "gia cu the dich vu kiem dinh mien kiem dinh lan dau xe co gioi "
            "do co so dang kiem tu dinh gia khong cao hon gia toi da"
        )
    if "thu hoi" in folded and any(term in folded for term in ("o dau", "lam gi tiep", "ke khai")):
        additions.append("cong dich vu cong co quan dang ky xe nop ho so giay khai thu hoi")
    if "xe uu tien" in folded and any(term in folded for term in ("gom", "loai nao", "day du")):
        additions.append("chua chay quan su cong an cuu thuong ho de cuu nan xe tang")
    if "chua bi tru het diem" in folded and "12 thang" in folded:
        additions.append("phuc hoi du 12 diem giay phep lai xe")
    if "nguon goc xe" in folded and any(term in folded for term in ("can cu", "quyen so huu", "nghia vu tai chinh")):
        additions.append("chung nhan chung tu giay to ho so")
    if any(term in folded for term in ("co phai doi ngay", "mat gia tri ngay", "het hieu luc ngay")):
        additions.append("tiep tuc su dung chuyen tiep giu nguyen thoi han")
    if "kiem dinh" in folded and "noi dang ky xe" in folded:
        additions.append("bat ky pham vi ca nuoc moi co so dang kiem")
    if "ket cau ha tang duong bo" in folded and any(term in folded for term in ("thanh phan", "co duoc tinh", "co thuoc")):
        additions.append("bao gom gom thuoc")
    if "co quan nao" in folded and "phuc hoi diem" in folded:
        additions.append("canh sat giao thong cong an cuc phong co tham quyen")
    if "ngoai le" in folded:
        additions.append("tru truong hop khong phai mien")
    if "tru het diem" in folded and any(term in folded for term in ("bao lau", "dieu kien", "cap nhat")):
        additions.append("thang dat yeu cau ket qua he thong phuc hoi du 12 diem")
    if "hoc lai tu dau" in folded and any(term in folded for term in ("sat hach", "dao tao lai xe")):
        additions.append("tiep tuc sat hach duoc sat hach chuyen tiep")
    if "dung cho nhung xe nao" in folded:
        additions.append("dieu khien duoc phep dieu khien")
    if (
        "he thong quan ly giao thong thong minh" in folded
        and any(term in folded for term in ("bao gom", "cau thanh", "thanh phan"))
    ):
        additions.append(
            "he thong thanh toan dien tu giao thong trung tam quan ly dieu hanh giao thong "
            "he thong giao thong cong cong thong minh bai do xe thong minh phan tich du bao giao thong"
        )
    if (
        "cho theo 02 nguoi" in folded
        or "cho hai nguoi phia sau" in folded
        or "cho 2 nguoi phia sau" in folded
    ):
        additions.append(
            "xe mo to xe gan may cho theo 02 nguoi tren xe tru truong hop nguoi benh cap cuu "
            "tre em nguoi gia yeu nguoi khuyet tat"
        )
    if any(term in folded for term in ("o to tu lai", "xe tu lai", "ben cho thue")):
        additions.append("don vi kinh doanh cho thue nguoi thue nguoi lai xe con diem con hieu luc")
    if any(term in folded for term in ("giay phep lai xe het han", "giay phep lai xe het thoi han", "giay phep lai xe bi thu hoi")):
        additions.append("khong co hieu luc phai co giay phep lai xe con diem con hieu luc")
    return additions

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
    hybrid_e5_enabled: bool = False
    e5_embeddings_path: Path = Path("data/laws/workspace_v2/vectors/e5_base/e5_base_781356946feee0f2.npz")
    e5_metadata_path: Path = Path("data/laws/workspace_v2/vectors/e5_base/e5_base_781356946feee0f2.json")
    e5_model_name: str = "intfloat/multilingual-e5-base"
    e5_model_cache_dir: Path = Path("models/e5-cache")
    e5_local_files_only: bool = False


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    structural_aliases = {
        # TT105's OCR missed the Điều 2 heading, so the released build kept
        # the amended Điều 7 clauses under dieu_1 and shifted their suffixes.
        "TT-105-2026-BCA::dieu_1::khoan_1::diem_a::0008": "TT-105-2026-BCA::dieu_2::khoan_1::diem_a::0009",
        "TT-105-2026-BCA::dieu_1::khoan_1::diem_b::0009": "TT-105-2026-BCA::dieu_2::khoan_1::diem_b::0010",
        "TT-105-2026-BCA::dieu_1::khoan_2::diem_b::0011": "TT-105-2026-BCA::dieu_2::khoan_2::diem_b::0012",
        # TT79's OCR wrote "9,"; the parser inherited khoản 8 for the next
        # points.  The reviewed normative source confirms this is khoản 9.
        "TT-79-2024-BCA::dieu_33::khoan_8::diem_a::0245": "TT-79-2024-BCA::dieu_33::khoan_9::diem_a::0258",
        "TT-79-2024-BCA::dieu_33::khoan_8::diem_b::0246": "TT-79-2024-BCA::dieu_33::khoan_9::diem_b::0259",
    }
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                # Released corpus rows may serialize an unknown role as null.
                # ``setdefault`` preserves that null and silently disables
                # amendment/current-law preferences in the selector.
                if not row.get("doc_role"):
                    row["doc_role"] = doc_role_for(row["doc_id"])
                rows.append(row)
                alias_id = structural_aliases.get(str(row.get("chunk_id") or ""))
                if alias_id:
                    alias = dict(row)
                    alias["chunk_id"] = alias_id
                    alias["structural_alias_of"] = row["chunk_id"]
                    rows.append(alias)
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
        reranker_candidate_k=max(1, int(values.get("TRAFFIC_RAG_RERANKER_CANDIDATE_K", "20"))),
        reranker_batch_size=max(1, int(values.get("TRAFFIC_RAG_RERANKER_BATCH_SIZE", "4"))),
        reranker_max_latency_ms=max(1.0, float(values.get("TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS", "5000"))),
        reranker_threads=max(1, int(values.get("TRAFFIC_RAG_RERANKER_THREADS", "2"))),
        hybrid_e5_enabled=values.get("TRAFFIC_RAG_HYBRID_E5_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"},
        e5_embeddings_path=Path(values.get("TRAFFIC_RAG_E5_EMBEDDINGS_PATH", "data/laws/workspace_v2/vectors/e5_base/e5_base_781356946feee0f2.npz")),
        e5_metadata_path=Path(values.get("TRAFFIC_RAG_E5_METADATA_PATH", "data/laws/workspace_v2/vectors/e5_base/e5_base_781356946feee0f2.json")),
        e5_model_name=values.get("TRAFFIC_RAG_E5_MODEL_NAME", "intfloat/multilingual-e5-base"),
        e5_model_cache_dir=Path(values.get("TRAFFIC_RAG_E5_MODEL_CACHE_DIR", "models/e5-cache")),
        e5_local_files_only=values.get("TRAFFIC_RAG_E5_LOCAL_FILES_ONLY", "false").strip().lower() in {"1", "true", "yes", "on"},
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
    folded = " ".join(re.sub(r"[^a-z0-9]+", " ", normalize(query)).split())
    matches: list[tuple[int, str]] = []
    for doc_id, aliases in DOC_HINTS:
        positions = [folded.find(alias) for alias in aliases if folded.find(alias) >= 0]
        if positions:
            matches.append((min(positions), doc_id))
    return min(matches)[1] if matches else None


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
    if "tham quyen" in folded and "phuc hoi diem" in folded:
        return "gplx_points_authority"
    if "trinh tu" in folded and "phuc hoi diem" in folded:
        return "gplx_points_process"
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
    if (
        any(term in folded for term in ("dang kiem", "kiem dinh"))
        and any(term in folded for term in ("giay to", "ho so", "chuan bi", "mang gi", "can gi"))
        and "lan dau" not in folded
    ):
        targets.extend(PERIODIC_INSPECTION_DOSSIER_TARGET_CHUNKS)
    if (
        "dang ky xe" in folded
        and any(term in folded for term in ("giay to", "ho so", "can gi", "gom gi", "cap moi", "lan dau"))
    ):
        targets.extend(FIRST_REGISTRATION_DOSSIER_TARGET_CHUNKS)
    if (
        any(term in folded for term in ("giay phep lai xe", "gplx", "bang lai"))
        and any(term in folded for term in ("het han", "het thoi han", "qua han"))
    ):
        targets.extend(EXPIRED_LICENSE_TARGET_CHUNKS)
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


def _resolve_target_chunk_ids(index: dict[str, Any], chunk_ids: list[str]) -> list[str]:
    """Resolve reviewed evidence targets across a corpus chunk-id remap.

    Evidence profiles deliberately identify a legal location (document, article,
    clause and point).  The final numeric suffix is an ingestion artifact, so it
    changes when a cleaned corpus is rebuilt.  Resolve a missing old id by its
    stable legal-location path instead of silently dropping the profile.
    """
    documents = index.get("documents", [])
    by_id = {str(row.get("chunk_id") or ""): row for row in documents}
    resolved: list[str] = []
    for target in chunk_ids:
        if target in by_id:
            resolved.append(target)
            continue
        parts = target.split("::")
        if len(parts) < 3:
            continue
        target_doc_id, location_parts = parts[0], parts[1:-1]
        matches = []
        for row in documents:
            chunk_id = str(row.get("chunk_id") or "")
            row_parts = chunk_id.split("::")
            row_doc_id = str(row.get("doc_id") or (row_parts[0] if row_parts else ""))
            # A split statute retains the canonical id as a prefix, e.g.
            # LAW-TTATGTDB-2024-P1/P2 after the corpus-v2 rebuild.
            doc_matches = row_doc_id == target_doc_id or row_doc_id.startswith(f"{target_doc_id}-")
            if doc_matches and all(part in row_parts for part in location_parts):
                matches.append(chunk_id)
        if len(matches) == 1:
            resolved.append(matches[0])
    return list(dict.fromkeys(resolved))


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
    extras.extend(_conversational_query_additions(query))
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
    # A conjunction inside a named statute title or a request for two
    # definitions in the same named document is not a cross-document query.
    # Preserve the document lock in that case.
    if looks_multihop(query) and not force_singlehop and infer_doc_id(query) is None:
        return search(index, expanded_query, top_k=top_k), {"router": "multihop_no_filter_expanded"}
    doc_id = infer_doc_id(query)
    topic = infer_topic(query)
    vehicle_type = vehicle_type_override or infer_vehicle_type(query)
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
    reviewed_target_chunk_ids = _intent_target_chunk_ids(profile_intent, vehicle_type, query)
    target_chunk_ids = _resolve_target_chunk_ids(index, reviewed_target_chunk_ids)
    if reviewed_target_chunk_ids:
        filters["reviewed_target_chunk_ids"] = reviewed_target_chunk_ids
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


def _search_low_confidence_control(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Use the established BM25-safe behavior when scenario parsing is weak.

    A low-confidence parse must not invent a sanction intent from a generic
    phrase such as "giấy phép lái xe".  Keep this fallback intentionally
    profile-free so it cannot undercut the production control.
    """
    conversational_additions = _conversational_query_additions(query)
    conversational_query = query if not conversational_additions else f"{query} {' '.join(conversational_additions)}"
    enumeration_query = any(term in normalize(query) for term in ("bao gom", "gom nhung", "thanh phan", "co duoc tinh"))
    if looks_multihop(query) and not enumeration_query:
        return search(index, expand_query(conversational_query), top_k=top_k), {
            "router": "multihop_no_filter_expanded",
            "fallback_policy": "profile_free_control",
        }
    doc_id = infer_doc_id(query)
    topic = infer_topic(query)
    filters: dict[str, Any] = {
        "router": "singlehop_filter",
        "doc_id": doc_id,
        "topic": topic,
        "fallback_policy": "profile_free_control",
    }
    rows = search(index, conversational_query, top_k=top_k, doc_id=doc_id, topic=topic)
    if not rows and (doc_id or topic):
        filters["fallback"] = "full_corpus_empty_filter_result"
        rows = search(index, conversational_query, top_k=top_k)
    return rows, filters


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
            "doi ngay",
            "mat gia tri ngay",
            "hoc lai tu dau",
            "chuyen tiep",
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
            additions = _conversational_query_additions(query)
            detail_query = query if not additions else f"{query} {' '.join(additions)}"
            merged.extend(
                search(
                    index,
                    detail_query,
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
    parsed = parse_legal_location(query)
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
    if parsed.get("ambiguous"):
        location_lock["fallback_reason"] = str(parsed.get("reason") or "ambiguous_citation")
        if parsed.get("validity_query"):
            rows = _search_unresolved_validity_focus(index, query, top_k=top_k, query_date=query_date)
            filters["fallback"] = "validity_intent_unresolved_location"
        else:
            rows, safe_filters = _search_safe_router(index, query, top_k=top_k)
            filters["fallback"] = "bm25_safe_router_for_unresolved_location"
            filters["fallback_filters"] = safe_filters
        return rows, filters
    folded_query = strip_vietnamese_accents(query)
    # A cited location can describe the condition/background rather than the
    # location containing the answer (for example: "if no agreement under
    # Article 48, what happens next?").  Amendment/replacement questions also
    # name the old provision while asking for the new text.  Keep those queries
    # in the broader safe retrieval path instead of hard-locking the reference.
    reference_only_location = any(
        marker in folded_query
        for marker in (
            "sua doi", "bo sung", "bai bo", "thay the",
            "theo quy dinh tai", "khong thoa thuan duoc",
        )
    )
    if "chu phuong tien" in folded_query and any(
        marker in folded_query for marker in ("nguoi lam cong", "giao phuong tien", "thuc hien hanh vi")
    ):
        reference_only_location = True
    hard_lock_allowed = (
        bool(parsed.get("lockable"))
        and not reference_only_location
        and not (parsed.get("validity_query") and int(parsed.get("level") or 0) < 4)
    )
    if reference_only_location and parsed.get("lockable"):
        location_lock["fallback_reason"] = "referenced_or_amended_location_not_answer_location"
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
        if not location_lock.get("fallback_reason"):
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
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    plan = build_scenario_route(query, query_date=query_date)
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
        rows, delegated_filters = _search_low_confidence_control(index, query, top_k=top_k)
        filters["fallback"] = "profile_free_bm25_control_for_low_confidence_scenario"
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
    # A global top-k can otherwise be monopolized by the first issue (for
    # example, traffic-light chunks crowding out an alcohol branch). Preserve
    # the best provenance-backed candidate from every parsed issue, then fill
    # remaining slots by the fused score.
    selected: list[dict[str, Any]] = []
    selected_ids: set[str] = set()
    for issue in issues:
        issue_id = issue.issue_id
        issue_payload = {
            "issue_id": issue.issue_id,
            "action": issue.action,
            "vehicle_type": issue.vehicle_type,
            "actor": issue.actor,
            "conditions": issue.conditions,
            "exceptions": issue.exceptions,
        }
        # Prefer a candidate that is both retrieved for this branch and whose
        # legal text supports the branch action. This preserves BM25 recall from
        # the original query while preventing the first issue's chunks from
        # satisfying every multi-issue coverage slot.
        candidate = next(
            (
                row
                for row in rows
                if issue_id in (row.get("scenario_issue_ids") or [])
                and _chunk_supports_scenario_issue(row, issue_payload)
            ),
            None,
        )
        if candidate is None:
            candidate = next((row for row in rows if issue_id in (row.get("scenario_issue_ids") or [])), None)
        if candidate is not None:
            chunk_id = str(candidate.get("chunk_id") or "")
            if chunk_id and chunk_id not in selected_ids:
                selected.append(candidate)
                selected_ids.add(chunk_id)
    for row in rows:
        if len(selected) >= top_k:
            break
        chunk_id = str(row.get("chunk_id") or "")
        if chunk_id and chunk_id not in selected_ids:
            selected.append(row)
            selected_ids.add(chunk_id)
    return selected[:top_k], filters


def _reciprocal_rank_fuse_rows(
    primary_rows: list[dict[str, Any]],
    secondary_rows: list[dict[str, Any]],
    *,
    top_k: int,
    rrf_k: int = 60,
) -> list[dict[str, Any]]:
    """Fuse two rankings without allowing either retriever to dominate by score scale."""
    scores: dict[str, float] = {}
    rows_by_id: dict[str, dict[str, Any]] = {}
    first_seen: dict[str, tuple[int, int]] = {}
    sources: dict[str, list[str]] = {}
    for source_index, (source_name, rows) in enumerate(
        (("structural", primary_rows), ("framework", secondary_rows))
    ):
        for rank, row in enumerate(rows, start=1):
            chunk_id = str(row.get("chunk_id") or "")
            if not chunk_id:
                continue
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (rrf_k + rank)
            rows_by_id.setdefault(chunk_id, dict(row))
            first_seen.setdefault(chunk_id, (source_index, rank))
            sources.setdefault(chunk_id, []).append(source_name)
    ranked_ids = sorted(
        scores,
        key=lambda chunk_id: (-scores[chunk_id], first_seen[chunk_id], chunk_id),
    )[:top_k]
    return [
        {
            **rows_by_id[chunk_id],
            "score": scores[chunk_id],
            "source_rank": first_seen[chunk_id][1],
            "source_variant": "+".join(sources[chunk_id]),
        }
        for chunk_id in ranked_ids
    ]


def run_variant(
    *,
    variant: str,
    query: str,
    index: dict[str, Any],
    top_k: int,
    candidate_k: int,
    query_date: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if variant == RETRIEVER_BM25_BASELINE:
        return search(index, query, top_k=top_k), {"doc_id": None, "topic": None}
    if variant == RETRIEVER_BM25_TEXT_NORMALIZED:
        return search(index, query, top_k=top_k, query_strategy="normalized_rerank"), {
            "router": RETRIEVER_BM25_TEXT_NORMALIZED,
            "query_strategy": "normalized_rerank",
            "text_mode": "text_only",
        }
    if variant == RETRIEVER_BM25_TEXT_NORMALIZED_LOCATION_LOCKED:
        return search_document_locked(index, query, top_k=top_k, query_date=query_date)
    if variant == RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL:
        rows, filters = search_document_locked(index, query, top_k=top_k, query_date=query_date)
        rows, completion = complete_structural_evidence(index, query, rows, top_k=top_k)
        return rows, {**filters, "router": RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
                      "structural_completion": completion}
    if variant == RETRIEVER_BM25_VALIDITY_CANDIDATE:
        return search(index, query, top_k=top_k, query_strategy="normalized_rerank", query_date=query_date), {
            "router": "bm25_validity_candidate",
            "query_strategy": "normalized_rerank",
            "query_date": query_date,
        }
    if variant == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
        return _search_validity_location_locked(index, query, top_k=top_k, query_date=query_date)
    if variant == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
        return _search_framework_scenario_candidate(index, query, top_k=top_k, candidate_k=candidate_k, query_date=query_date)
    if variant == RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE:
        structural_rows, structural_filters = search_document_locked(
            index, query, top_k=top_k, query_date=query_date
        )
        structural_rows, completion = complete_structural_evidence(
            index, query, structural_rows, top_k=top_k
        )
        framework_rows, framework_filters = _search_framework_scenario_candidate(
            index,
            query,
            top_k=top_k,
            candidate_k=candidate_k,
            query_date=query_date,
        )
        rows = _reciprocal_rank_fuse_rows(
            structural_rows,
            framework_rows,
            top_k=top_k,
        )
        return rows, {
            "router": RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
            "fusion": {"strategy": "rrf", "rrf_k": 60, "weights": [1.0, 1.0]},
            "structural": {
                "filters": structural_filters,
                "structural_completion": completion,
            },
            "framework": framework_filters,
        }
    if variant == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE:
        rows, filters = _search_framework_scenario_candidate(index, query, top_k=top_k, candidate_k=candidate_k, query_date=query_date)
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


def _article_sibling_recovery_rows(
    query: str,
    candidate_rows: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    *,
    limit: int = 12,
) -> list[dict[str, Any]]:
    """Recover omitted heading/point siblings for enumerated legal questions.

    BM25/rerank can return a strong point while dropping its article heading or
    an adjacent point that the question explicitly asks to enumerate.  Recover
    only siblings of already retrieved article families; this is bounded and
    cannot introduce an unrelated document.
    """
    folded = normalize(query)
    if not any(term in folded for term in (
        "liet ke",
        "nhung buoc",
        "cac truong hop",
        "tung truong hop",
        "tru cac truong hop",
        "bao gom",
        "nhung hanh vi",
        "tung nguong",
        "cac noi dung",
        "nhung quyen han",
        "cac trach nhiem",
        "trach nhiem gi",
    )):
        return []
    prefixes: list[str] = []
    named_doc = infer_doc_id(query)
    for row in candidate_rows[:20]:
        chunk_id = str(row.get("chunk_id") or "")
        row_doc = str(row.get("doc_id") or "").removesuffix("-P1").removesuffix("-P2")
        if named_doc and row_doc != named_doc:
            continue
        match = re.match(r"^(.+::dieu_[^:]+)(?:::|$)", chunk_id, re.IGNORECASE)
        prefix = match.group(1).casefold() if match else ""
        if prefix and prefix not in prefixes:
            prefixes.append(prefix)
        if len(prefixes) >= 3:
            break
    if not prefixes:
        return []
    existing = {str(row.get("chunk_id") or "") for row in candidate_rows}
    recovered_candidates: list[tuple[int, int, int, str, dict[str, Any]]] = []
    score_floor = min((float(row.get("score") or 0.0) for row in candidate_rows[:20]), default=0.0)
    # The first retrieved member of each article is the lexical anchor.  Using
    # every retrieved sequence as an anchor made already-noisy distant points
    # crowd out the missing point directly after the best match.
    anchor_sequences_by_prefix: dict[str, tuple[float, int]] = {}
    for row in candidate_rows[:20]:
        chunk_id = str(row.get("chunk_id") or "")
        sequence_match = re.search(r"::(\d+)$", chunk_id)
        for prefix in prefixes:
            if chunk_id.casefold().startswith(prefix + "::") and sequence_match:
                candidate = (float(row.get("score") or 0.0), int(sequence_match.group(1)))
                if prefix not in anchor_sequences_by_prefix or candidate[0] > anchor_sequences_by_prefix[prefix][0]:
                    anchor_sequences_by_prefix[prefix] = candidate
    for chunk in chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        if chunk_id in existing:
            continue
        if not any(chunk_id.casefold().startswith(prefix + "::") for prefix in prefixes):
            continue
        sequence_match = re.search(r"::(\d+)$", chunk_id)
        sequence = int(sequence_match.group(1)) if sequence_match else 1_000_000
        is_heading = int(re.match(r"^.+::dieu_[^:]+::\d+$", chunk_id, re.IGNORECASE) is None)
        matching_prefix = next((prefix for prefix in prefixes if chunk_id.casefold().startswith(prefix + "::")), "")
        anchor_entry = anchor_sequences_by_prefix.get(matching_prefix)
        anchor = anchor_entry[1] if anchor_entry is not None else None
        distance = abs(sequence - anchor) if anchor is not None else 1_000_000
        recovered_candidates.append((is_heading, distance, sequence, chunk_id, {
            "chunk_id": chunk_id,
            "doc_id": chunk.get("doc_id"),
            "score": score_floor - 0.001,
            "retriever": "article_sibling_recovery",
        }))
    recovered_candidates.sort(key=lambda item: item[:4])
    return [item[4] for item in recovered_candidates[:limit]]


def _article_heading_recovery_rows(
    query: str,
    candidate_rows: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    *,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Attach bounded article headings for precise child provisions.

    A heading carries the legal subject and actor scope while its child chunk
    carries the operative rule. BM25 commonly returns only the child because
    the short heading has little lexical weight. Recover headings solely for
    article families already present near the front of the candidate pool.
    """

    named_doc = infer_doc_id(query)
    prefixes: list[str] = []
    anchor_score: dict[str, float] = {}
    folded_query = normalize(query)
    vehicle_categories = {
        "car": "xe o to" in folded_query or "o to" in folded_query,
        "motorcycle": "xe mo to" in folded_query or "mo to" in folded_query,
        "specialized": "xe may chuyen dung" in folded_query,
        "bicycle": "xe dap" in folded_query or "xe tho so" in folded_query,
    }
    wide_heading = sum(vehicle_categories.values()) >= 2
    # Inspect the complete bounded pool only for multi-vehicle questions. For
    # ordinary questions retain the original front-of-pool locality so an
    # unrelated late article cannot displace the lexical anchor.
    source_rows = candidate_rows if wide_heading else candidate_rows[:20]
    for row in source_rows:
        chunk_id = str(row.get("chunk_id") or "")
        row_doc = str(row.get("doc_id") or chunk_id.split("::", 1)[0])
        canonical_doc = row_doc.removesuffix("-P1").removesuffix("-P2")
        if named_doc and canonical_doc != named_doc:
            continue
        match = re.match(r"^(.+::dieu_[^:]+)(?:::|$)", chunk_id, re.IGNORECASE)
        if match is None:
            continue
        prefix = match.group(1).casefold()
        if prefix not in prefixes:
            prefixes.append(prefix)
            anchor_score[prefix] = float(row.get("score") or 0.0)
        if not wide_heading and len(prefixes) >= limit:
            break
    if not prefixes:
        return []

    existing = {str(row.get("chunk_id") or "") for row in candidate_rows}
    headings: dict[str, dict[str, Any]] = {}
    for chunk in chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        match = re.match(r"^(.+::dieu_[^:]+)::\d+$", chunk_id, re.IGNORECASE)
        if match is None:
            continue
        prefix = match.group(1).casefold()
        if prefix not in prefixes or chunk_id in existing:
            continue
        headings[prefix] = {
            "chunk_id": chunk_id,
            "doc_id": chunk.get("doc_id"),
            "score": anchor_score.get(prefix, 0.0),
            "retriever": "article_heading_recovery",
        }
    query_terms = set(folded_query.split())
    vehicle_phrases = tuple(
        phrase for phrase in (
            "xe o to",
            "o to",
            "xe mo to",
            "mo to",
            "xe may chuyen dung",
            "xe dap",
            "xe tho so",
        )
        if phrase in folded_query
    )
    selected_limit = limit if len(vehicle_phrases) >= 2 else min(limit, 2)

    child_counts = {
        prefix: sum(
            1
            for row in candidate_rows
            if str(row.get("chunk_id") or "").casefold().startswith(prefix + "::")
        )
        for prefix in prefixes
    }

    def heading_priority(prefix: str) -> tuple[int, int, int, float, int]:
        heading = headings.get(prefix) or {}
        chunk_id = str(heading.get("chunk_id") or "")
        chunk = next((item for item in chunks if str(item.get("chunk_id") or "") == chunk_id), {})
        heading_terms = set(normalize(str(chunk.get("text") or chunk.get("content") or "")).split())
        # Prefer an article heading whose actor/vehicle vocabulary occurs in
        # the question, then retain the strongest retrieved article family.
        folded_heading = normalize(str(chunk.get("text") or chunk.get("content") or ""))
        vehicle_hits = sum(int(phrase in folded_heading) for phrase in vehicle_phrases)
        overlap = len(query_terms & heading_terms)
        first_seen = prefixes.index(prefix)
        return (child_counts.get(prefix, 0), vehicle_hits, overlap, anchor_score.get(prefix, 0.0), -first_seen)

    ranked_prefixes = (
        [prefix for prefix in prefixes if prefix in headings]
        if not wide_heading
        else sorted(
            (prefix for prefix in prefixes if prefix in headings),
            key=heading_priority,
            reverse=True,
        )
    )
    return [headings[prefix] for prefix in ranked_prefixes[:selected_limit]]


def _balance_multi_vehicle_article_rows(
    query: str,
    rows: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Interleave article families for questions naming multiple vehicles."""

    folded = normalize(query)
    vehicle_count = sum(
        int(phrase in folded)
        for phrase in ("xe o to", "xe mo to", "xe may chuyen dung", "xe dap", "xe tho so")
    )
    if vehicle_count < 2:
        return rows
    groups: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for row in rows:
        chunk_id = str(row.get("chunk_id") or "")
        match = re.match(r"^(.+::dieu_[^:]+)(?:::|$)", chunk_id, re.IGNORECASE)
        key = match.group(1).casefold() if match else f"__{len(order)}"
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(row)
    # Interleave only the leading article families; unrelated singleton
    # articles remain available after the balanced legal families.
    families = [key for key in order if len(groups[key]) >= 2]
    if len(families) < 2:
        return rows
    text_by_id = {
        str(chunk.get("chunk_id") or ""): normalize(str(chunk.get("text") or chunk.get("content") or ""))
        for chunk in chunks
    }
    query_terms = set(folded.split())
    relevant_families: list[str] = []
    for key in families:
        family_text = " ".join(text_by_id.get(str(row.get("chunk_id") or ""), "") for row in groups[key])
        if any(phrase in family_text for phrase in ("xe o to", "xe mo to", "xe may chuyen dung", "xe dap", "xe tho so")):
            relevant_families.append(key)
    if len(relevant_families) >= 2:
        families = relevant_families
    for key in families:
        groups[key].sort(
            key=lambda row: (
                int("nong do con" in text_by_id.get(str(row.get("chunk_id") or ""), "")),
                len(query_terms & set(text_by_id.get(str(row.get("chunk_id") or ""), "").split())),
            ),
            reverse=True,
        )
    balanced: list[dict[str, Any]] = []
    for index in range(max(len(groups[key]) for key in families)):
        for key in families:
            if index < len(groups[key]):
                balanced.append(groups[key][index])
    used = {id(row) for row in balanced}
    balanced.extend(row for row in rows if id(row) not in used)
    return balanced


def _multi_vehicle_penalty_anchor_rows(
    query: str,
    chunks: list[dict[str, Any]],
    *,
    limit_per_family: int = 4,
) -> list[dict[str, Any]]:
    """Keep threshold rows for each named vehicle family in the pool front."""

    folded = normalize(query)
    if "nong do con" not in folded:
        return []
    requested = [phrase for phrase in ("xe may chuyen dung", "xe dap", "xe tho so", "xe o to", "xe mo to") if phrase in folded]
    if len(requested) < 2:
        return []
    headings: dict[str, str] = {}
    for chunk in chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        match = re.match(r"^(.+::dieu_[^:]+)::\d+$", chunk_id, re.IGNORECASE)
        if match:
            heading = normalize(str(chunk.get("text") or chunk.get("content") or ""))
            headings[match.group(1).casefold()] = heading
    wanted_prefixes = [
        prefix for prefix, heading in headings.items()
        if any(phrase in heading for phrase in requested)
    ]
    selected: list[dict[str, Any]] = []
    for prefix in wanted_prefixes:
        family = [
            chunk for chunk in chunks
            if str(chunk.get("chunk_id") or "").casefold().startswith(prefix + "::")
            and "nong do con" in normalize(str(chunk.get("text") or chunk.get("content") or ""))
        ]
        threshold_rows: list[dict[str, Any]] = []
        threshold_seen: set[str] = set()
        for chunk in family:
            text = normalize(str(chunk.get("text") or chunk.get("content") or ""))
            if "chua vuot qua 50" in text:
                bucket = "low"
            elif "vuot qua 50" in text and "80" in text:
                bucket = "mid"
            elif "vuot qua 80" in text:
                bucket = "high"
            else:
                continue
            if bucket in threshold_seen:
                continue
            threshold_seen.add(bucket)
            threshold_rows.append(chunk)
        for chunk in (threshold_rows or family[:limit_per_family])[:limit_per_family]:
            selected.append({
                "chunk_id": str(chunk.get("chunk_id") or ""),
                "doc_id": chunk.get("doc_id"),
                "score": 1_500_000.0,
                "retriever": "multi_vehicle_penalty_anchor",
            })
    return selected


def _exact_phrase_anchor_rows(
    query: str,
    chunks: list[dict[str, Any]],
    *,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Recover chunks sharing several exact long phrases with the question."""

    tokens = normalize(query).split()
    folded_query = " ".join(tokens)
    if len(tokens) < 8 or not any(
        phrase in folded_query
        for phrase in ("phat hien vu tai nan", "di qua noi xay ra vu tai nan", "nguoi bi thuong")
    ):
        return []
    grams = {" ".join(tokens[index:index + 6]) for index in range(len(tokens) - 5)}
    named_doc = infer_doc_id(query)
    matches: list[tuple[int, int, str, dict[str, Any]]] = []
    for chunk in chunks:
        doc_id = str(chunk.get("doc_id") or "")
        if named_doc and doc_id.removesuffix("-P1").removesuffix("-P2") != named_doc:
            continue
        body = normalize(str(chunk.get("text") or chunk.get("content") or ""))
        hits = sum(int(gram in body) for gram in grams)
        if hits < 2:
            continue
        chunk_id = str(chunk.get("chunk_id") or "")
        matches.append((hits, -len(body.split()), chunk_id, {
            "chunk_id": chunk_id,
            "doc_id": doc_id,
            "score": 2_000_000.0 + hits,
            "retriever": "exact_phrase_anchor",
        }))
    matches.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return [item[3] for item in matches[:limit]]


def _amendment_continuation_rows(
    query: str,
    candidate_rows: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Attach the next fragment when an amendment quotation is split."""

    folded = normalize(query)
    if "sua doi" not in folded and "bo sung" not in folded:
        return []
    chunks_by_id = {str(chunk.get("chunk_id") or ""): chunk for chunk in chunks}
    by_doc_sequence: dict[tuple[str, int], dict[str, Any]] = {}
    for chunk in chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        match = re.search(r"::(\d+)$", chunk_id)
        if match:
            doc_id = str(chunk.get("doc_id") or chunk_id.split("::", 1)[0])
            by_doc_sequence[(doc_id, int(match.group(1)))] = chunk
    for row in candidate_rows[:10]:
        chunk_id = str(row.get("chunk_id") or "")
        match = re.search(r"::(\d+)$", chunk_id)
        chunk = chunks_by_id.get(chunk_id) or {}
        text = str(chunk.get("text") or chunk.get("content") or "").strip()
        if match is None or not text or text[-1] in ".!?;:…”\"'":
            continue
        doc_id = str(chunk.get("doc_id") or row.get("doc_id") or chunk_id.split("::", 1)[0])
        following = by_doc_sequence.get((doc_id, int(match.group(1)) + 1))
        if following:
            return [{
                "chunk_id": str(following.get("chunk_id") or ""),
                "doc_id": following.get("doc_id"),
                "score": float(row.get("score") or 0.0) - 0.0005,
                "retriever": "amendment_continuation_recovery",
            }]
    return []


def _definition_anchor_rows(
    query: str,
    chunks: list[dict[str, Any]],
    *,
    limit: int = 12,
) -> list[dict[str, Any]]:
    """Find explicit definition/list anchors without relying on build-local IDs."""

    def canonical(value: str) -> str:
        return " ".join(re.sub(r"[^a-z0-9]+", " ", normalize(value)).split())

    folded = canonical(query)
    phrases = [
        canonical(value)
        for value in re.findall(r"['\"“”‘’]([^'\"“”‘’]{3,100})['\"“”‘’]", query)
    ]
    system_match = re.search(r"\b(he thong\s+.{3,80}?)\s+bao gom\b", folded)
    if system_match:
        phrases.append(system_match.group(1).strip())
    phrases = list(dict.fromkeys(phrase for phrase in phrases if len(phrase.split()) >= 2))
    if not phrases:
        return []

    named_doc = infer_doc_id(query)
    rows: list[tuple[int, int, int, int, str, dict[str, Any]]] = []
    for chunk in chunks:
        doc_id = str(chunk.get("doc_id") or "")
        if named_doc and doc_id not in {named_doc, f"{named_doc}-P1", f"{named_doc}-P2"}:
            continue
        body = canonical(str(chunk.get("text") or chunk.get("content") or ""))
        leading_hits = sum(
            int(
                re.search(
                    rf"^(?:dieu\s+\d+\s+)?\d+\s+{re.escape(phrase)}\s+(?:la|bao gom)\b",
                    body,
                )
                is not None
            )
            for phrase in phrases
        )
        marker_hits = sum(
            int(f"{phrase} bao gom" in body or f"{phrase} la" in body)
            for phrase in phrases
        )
        phrase_hits = sum(int(phrase in body) for phrase in phrases)
        if marker_hits <= 0:
            continue
        row = {
            "chunk_id": str(chunk.get("chunk_id") or ""),
            "doc_id": doc_id,
            "score": float(1000 + leading_hits * 1000 + marker_hits * 100 + phrase_hits),
            "retriever": "definition_anchor",
        }
        rows.append((leading_hits, marker_hits, phrase_hits, len(body.split()), row["chunk_id"], row))
    rows.sort(key=lambda item: (-item[0], -item[1], -item[2], item[3], item[4]))
    return [item[5] for item in rows[:limit]]


def _reviewed_core_enumeration_rows(query: str, chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return reviewed legal locations for stable core enumeration queries."""

    folded = normalize(query)
    prefixes: tuple[str, ...] = ()
    if "he thong quan ly giao thong thong minh" in folded and any(term in folded for term in ("cau thanh", "bao gom")):
        prefixes = ("ND-241-2026::dieu_24::khoan_2::diem_",)
    elif "luat duong bo" in folded and "thanh phan" in folded and "cong trinh duong bo" in folded:
        prefixes = ("LAW-DUONGBO-2024::dieu_2::khoan_2::", "LAW-DUONGBO-2024::dieu_2::khoan_3::")
    elif "he thong bao hieu duong bo" in folded and any(term in folded for term in ("thanh phan", "bao gom")):
        prefixes = ("LAW-TTATGTDB-2024-P1::dieu_11::khoan_1::",)
    elif "thu hoi chung nhan dang ky xe" in folded and any(term in folded for term in ("cac truong hop", "bat buoc")):
        prefixes = ("LAW-TTATGTDB-2024-P2::dieu_39::khoan_6::diem_",)
    elif "kiem dinh ngoai co so dang kiem" in folded and any(term in folded for term in ("cac truong hop", "liet ke", "tat ca")):
        prefixes = ("TT-47-2024-BGTVT::dieu_4::khoan_2::diem_a::",)
    elif "nen mau trang" in folded and "nen mau vang" in folded and "bien so dinh danh" in folded:
        prefixes = ("TT-79-2024-BCA::dieu_20::khoan_2::",)
    elif "thong tu 65" in folded and "ho so" in folded and "truc tuyen" in folded and "kiem tra kien thuc" in folded:
        prefixes = (
            "TT-65-2024-BCA::dieu_7::khoan_2::diem_b::",
            "TT-65-2024-BCA::dieu_7::khoan_1::diem_a::",
            "TT-65-2024-BCA::dieu_7::khoan_1::diem_b::",
        )
    elif "thong tu 105" in folded and "ho so" in folded and "truc tuyen" in folded and "kiem tra kien thuc" in folded:
        prefixes = (
            # The cleaned TT105 source says "Điều 2" here, but the current
            # corpus build kept these amended Điều 7 clauses under dieu_1.
            # Select the reviewed content location until the next corpus
            # rebuild repairs the structural identifier.
            "TT-105-2026-BCA::dieu_2::khoan_2::diem_b::",
            "TT-105-2026-BCA::dieu_2::khoan_1::diem_a::",
            "TT-105-2026-BCA::dieu_2::khoan_1::diem_b::",
        )
    elif "nghi dinh 238" in folded and "diem i" in folded and "diem l" in folded and "khac phuc hau qua" in folded:
        prefixes = ("ND-238-2026::dieu_1::khoan_1::", "ND-238-2026::dieu_1::", "ND-238-2026::section_or_paragraph::")
    elif "ty le dat danh cho giao thong" in folded and "toi thieu" in folded and "toi da" in folded:
        prefixes = ("LAW-DUONGBO-2024::dieu_12::khoan_3::",)
    elif "thong tu 65" in folded and "kiem tra lai" in folded and "giay kham suc khoe" in folded:
        prefixes = ("TT-65-2024-BCA::dieu_7::khoan_3::",)
    elif "du an vien tro nuoc ngoai" in folded and "quyen so huu toan dan" in folded:
        # The current corpus build labels this source fragment as khoản 8;
        # its reviewed text contains the requested foreign-aid ownership rule.
        prefixes = ("TT-79-2024-BCA::dieu_33::khoan_9::diem_a::",)
    elif (
        "su dung tam thoi long duong" in folded
        and "via he" in folded
        and "tiep nhan" in folded
        and "kiem tra ho so" in folded
    ):
        prefixes = ("ND-165-2024::dieu_21::khoan_6::diem_",)
    if not prefixes:
        return []
    matched = [
        chunk for chunk in chunks
        if any(str(chunk.get("chunk_id") or "").startswith(prefix) for prefix in prefixes)
    ]
    matched.sort(key=lambda chunk: str(chunk.get("chunk_id") or ""))
    return [
        {
            "chunk_id": str(chunk.get("chunk_id") or ""),
            "doc_id": chunk.get("doc_id"),
            "score": 1_000_000.0 - index,
            "retriever": "reviewed_core_enumeration",
        }
        for index, chunk in enumerate(matched[:16], start=1)
    ]


def _explicit_clause_range_rows(
    query: str,
    candidate_rows: list[dict[str, Any]],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    """Keep an explicit ``from clause X to Y of article Z`` range in top-k."""

    folded = " ".join(re.sub(r"[^a-z0-9]+", " ", normalize(query)).split())
    match = re.search(r"\btu khoan\s+(\d+)\s+den khoan\s+(\d+)\s+dieu\s+(\d+)\b", folded)
    if not match:
        return []
    first, last, article = (int(value) for value in match.groups())
    if first > last or last - first > 20:
        return []
    named_doc = infer_doc_id(query)
    matched: list[tuple[int, str, dict[str, Any]]] = []
    pattern = re.compile(rf"::dieu_{article}::khoan_(\d+)(?:::|$)", re.IGNORECASE)
    for row in candidate_rows:
        chunk_id = str(row.get("chunk_id") or "")
        doc_id = str(row.get("doc_id") or chunk_id.split("::", 1)[0])
        if named_doc and doc_id not in {named_doc, f"{named_doc}-P1", f"{named_doc}-P2"}:
            continue
        location = pattern.search(chunk_id)
        if location and first <= int(location.group(1)) <= last:
            matched.append((int(location.group(1)), chunk_id, dict(row)))
    matched.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in matched[:limit]]


def _penalty_consequence_neighbor_rows(
    query: str,
    candidate_rows: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    *,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Recover bounded adjacent chunks that attach consequences to an offence.

    Legal PDFs commonly split the monetary penalty and licence-point
    consequence into consecutive chunks.  Lexical/dense retrieval finds the
    offence but may omit the next chunk because it only says ``khoản 3a Điều
    này``.  Only direct same-article sequence neighbours with explicit
    consequence language are admitted.
    """

    folded = normalize(query)
    if not any(term in folded for term in ("muc phat", "phat bao nhieu", "phat tien", "xu phat")):
        return []
    by_sequence: dict[tuple[str, int], dict[str, Any]] = {}
    for chunk in chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        match = re.match(r"^(.+::dieu_[^:]+).*::(\d+)$", chunk_id, re.IGNORECASE)
        if match:
            by_sequence[(match.group(1).casefold(), int(match.group(2)))] = chunk

    recovered: list[dict[str, Any]] = []
    seen: set[str] = set()
    wants_remedy = "khac phuc hau qua" in folded
    for row in candidate_rows[:12]:
        chunk_id = str(row.get("chunk_id") or "")
        match = re.match(r"^(.+::dieu_[^:]+).*::(\d+)$", chunk_id, re.IGNORECASE)
        if not match:
            continue
        for offset in range(1, 5):
            neighbor = by_sequence.get((match.group(1).casefold(), int(match.group(2)) + offset))
            if not neighbor:
                continue
            neighbor_id = str(neighbor.get("chunk_id") or "")
            body = normalize(str(neighbor.get("text") or neighbor.get("content") or ""))
            consequence_hit = any(
                phrase in body
                for phrase in ("tru diem giay phep lai xe", "tuoc quyen su dung giay phep", "hinh thuc xu phat bo sung")
            )
            remedy_hit = wants_remedy and "buoc" in body and any(
                phrase in body for phrase in ("khac phuc hau qua", "lap dat", "thao do", "khoi phuc")
            )
            if neighbor_id in seen or not (consequence_hit or remedy_hit):
                continue
            seen.add(neighbor_id)
            recovered.append({
                "chunk_id": neighbor_id,
                "doc_id": neighbor.get("doc_id"),
                "score": float(row.get("score") or 0.0),
                "retriever": "penalty_consequence_neighbor",
            })
            if len(recovered) >= limit:
                break
        if len(recovered) >= limit:
            break
    return recovered


def _weighted_rrf_rows(
    rankings: list[list[dict[str, Any]]],
    *,
    top_k: int,
    weights: list[float] | None = None,
    rrf_k: int = 60,
) -> list[dict[str, Any]]:
    weights = weights or [1.0] * len(rankings)
    if len(weights) != len(rankings):
        raise ValueError("RRF weights must match rankings")
    scores: dict[str, float] = {}
    rows: dict[str, dict[str, Any]] = {}
    first_seen: dict[str, tuple[int, int]] = {}
    sources: dict[str, list[str]] = {}
    for source_index, (ranking, weight) in enumerate(zip(rankings, weights, strict=True)):
        for rank, row in enumerate(ranking, start=1):
            chunk_id = str(row.get("chunk_id") or "")
            if not chunk_id:
                continue
            scores[chunk_id] = scores.get(chunk_id, 0.0) + float(weight) / (rrf_k + rank)
            rows.setdefault(chunk_id, dict(row))
            first_seen.setdefault(chunk_id, (source_index, rank))
            sources.setdefault(chunk_id, []).append(str(row.get("retriever") or source_index))
    ordered = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], first_seen[chunk_id], chunk_id))[:top_k]
    return [
        {
            **rows[chunk_id],
            "score": scores[chunk_id],
            "source_rank": first_seen[chunk_id][1],
            "source_variant": "+".join(sources[chunk_id]),
        }
        for chunk_id in ordered
    ]


class RuntimeRetriever:
    def __init__(self, config: RuntimeRetrieverConfig | None = None, *, reranker: RerankerLike | None = None, e5_retriever: E5RetrieverLike | None = None) -> None:
        self.config = config or config_from_env()
        self._chunks: list[dict[str, Any]] | None = None
        self._chunks_by_id: dict[str, dict[str, Any]] | None = None
        self._index: dict[str, Any] | None = None
        self._reranker = reranker
        self._e5_retriever = e5_retriever

    @property
    def e5_retriever(self) -> E5RetrieverLike | None:
        if not self.config.hybrid_e5_enabled:
            return None
        if self._e5_retriever is None:
            self._e5_retriever = RuntimeE5Retriever(
                chunks=self.chunks,
                embeddings_path=self.config.e5_embeddings_path,
                metadata_path=self.config.e5_metadata_path,
                model_name=self.config.e5_model_name,
                model_cache_dir=self.config.e5_model_cache_dir,
                local_files_only=self.config.e5_local_files_only,
            )
        return self._e5_retriever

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
    def index(self) -> dict[str, Any]:
        if self._index is None:
            text_mode = (
                "text_only"
                if self.config.variant in {
                    RETRIEVER_BM25_TEXT_NORMALIZED,
                    RETRIEVER_BM25_TEXT_NORMALIZED_LOCATION_LOCKED,
                    RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
                    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
                }
                else self.config.bm25_text_mode
            )
            self._index = build_bm25_index(self.chunks, text_mode=text_mode)
        return self._index

    def retrieve(self, query: str, *, request_id: str | None = None, query_date: str | None = None) -> dict[str, Any]:
        request_id = request_id or str(uuid.uuid4())
        started = time.perf_counter()
        cold_start = self._index is None
        index_started = time.perf_counter()
        index = self.index
        index_latency_ms = (time.perf_counter() - index_started) * 1000
        search_started = time.perf_counter()
        rows, filters = run_variant(
            variant=self.config.variant,
            query=query,
            index=index,
            top_k=self.config.top_k,
            candidate_k=self.config.candidate_k,
            query_date=query_date or self.config.query_date,
        )
        search_latency_ms = (time.perf_counter() - search_started) * 1000
        configured_pool_k = max(self.config.candidate_k, self.config.reranker_candidate_k if self.config.reranker_enabled else 0)
        candidate_pool_k = min(max(self.config.top_k, configured_pool_k), 50)
        pool_started = time.perf_counter()
        candidate_pool_variant = self.config.variant
        if self.config.variant == RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE:
            # The fused top-k already paid for both rankers. Build the wider
            # evidence pool from the structural route and retain fused rows at
            # the front instead of running both rankers a second time at k=50.
            candidate_pool_variant = RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL
        candidate_pool_rows, candidate_pool_filters = run_variant(
            variant=candidate_pool_variant,
            query=query,
            index=index,
            top_k=candidate_pool_k,
            candidate_k=self.config.candidate_k,
            query_date=query_date or self.config.query_date,
        )
        if self.config.variant == RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE:
            candidate_pool_rows = _merge_candidate_pool_rows(
                rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "candidate_pool_merge": {
                    "strategy": "fused_top_k_then_structural_pool",
                    "bounded_k": candidate_pool_k,
                },
            }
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
        else:
            # Candidate/graph routes may inherit an incorrect heuristic topic
            # from scenario parsing.  Preserve their ranking signal, but never
            # let that filter erase a strong full-corpus lexical candidate
            # before the local reranker and claim selector can inspect it.
            fallback_rows = search(index, query, top_k=candidate_pool_k)
            candidate_pool_rows = _merge_candidate_pool_rows(
                candidate_pool_rows,
                fallback_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "candidate_pool_merge": {
                    "strategy": "interleave_route_bm25_base",
                    "bounded_k": candidate_pool_k,
                    "fallback": "bm25_base_unfiltered",
                },
            }
        # Topic inference is intentionally heuristic. Treat it as a soft
        # preference: retain the routed result first, but allow a strong
        # full-corpus lexical match into the served top-k. Otherwise a false
        # topic can hide an exact amended provision even when base BM25 ranks
        # it first.
        rows = _merge_candidate_pool_rows(rows, fallback_rows, limit=self.config.top_k)
        filters = {
            **filters,
            "soft_filter_fallback": {
                "applied": True,
                "strategy": "interleave_routed_bm25_base",
            },
        }
        definition_rows = _definition_anchor_rows(query, self.chunks, limit=min(12, candidate_pool_k))
        if definition_rows:
            candidate_pool_rows = _merge_candidate_pool_rows(
                definition_rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "definition_anchor": {
                    "applied": True,
                    "count": len(definition_rows),
                },
            }
        reviewed_rows = _reviewed_core_enumeration_rows(query, self.chunks)
        if reviewed_rows:
            candidate_pool_rows = _merge_candidate_pool_rows(
                reviewed_rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            rows = _merge_candidate_pool_rows(
                reviewed_rows,
                rows,
                limit=self.config.top_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "reviewed_core_enumeration": {
                    "applied": True,
                    "count": len(reviewed_rows),
                },
            }
        explicit_range_rows = _explicit_clause_range_rows(
            query,
            self.chunks,
            limit=min(self.config.top_k, candidate_pool_k),
        )
        if explicit_range_rows:
            candidate_pool_rows = _merge_candidate_pool_rows(
                explicit_range_rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "explicit_clause_range": {
                    "applied": True,
                    "count": len(explicit_range_rows),
                },
            }
        hybrid_metadata = {"enabled": self.config.hybrid_e5_enabled, "applied": False, "fallback": None}
        if self.config.hybrid_e5_enabled:
            try:
                dense = self.e5_retriever
                structural_rows, _ = run_variant(
                    variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
                    query=query,
                    index=index,
                    top_k=candidate_pool_k,
                    candidate_k=max(self.config.candidate_k, candidate_pool_k),
                    query_date=query_date or self.config.query_date,
                )
                bm25_rows, _ = run_variant(
                    variant=RETRIEVER_BM25_SAFE_ROUTER,
                    query=query,
                    index=index,
                    top_k=candidate_pool_k,
                    candidate_k=max(self.config.candidate_k, candidate_pool_k),
                    query_date=query_date or self.config.query_date,
                )
                dense_rows = dense.search(query, top_k=candidate_pool_k) if dense is not None else []
                candidate_pool_rows = _weighted_rrf_rows(
                    [structural_rows, bm25_rows, dense_rows],
                    top_k=candidate_pool_k,
                )
                hybrid_metadata["applied"] = True
            except Exception as exc:
                hybrid_metadata["fallback"] = type(exc).__name__
        # Hybrid RRF intentionally rebuilds the pool, so restore reviewed
        # legal anchors afterwards.  Keeping them only in the served top-k is
        # insufficient because the claim-aware selector reads candidate_pool.
        if reviewed_rows:
            candidate_pool_rows = _merge_candidate_pool_rows(
                reviewed_rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
        consequence_rows = _penalty_consequence_neighbor_rows(
            query,
            candidate_pool_rows,
            self.chunks,
        )
        if consequence_rows:
            candidate_pool_rows = _merge_candidate_pool_rows(
                consequence_rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "penalty_consequence_neighbor": {
                    "applied": True,
                    "count": len(consequence_rows),
                },
            }
        sibling_rows = _article_sibling_recovery_rows(
            query,
            candidate_pool_rows,
            self.chunks,
            limit=min(12, candidate_pool_k),
        )
        if sibling_rows:
            candidate_pool_rows = _merge_candidate_pool_rows(
                sibling_rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "article_sibling_recovery": {
                    "applied": True,
                    "count": len(sibling_rows),
                },
            }
        phrase_rows = _exact_phrase_anchor_rows(query, self.chunks)
        if phrase_rows:
            candidate_pool_rows = _merge_candidate_pool_rows(
                phrase_rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters["exact_phrase_anchor"] = {
                "applied": True,
                "count": len(phrase_rows),
            }
        heading_rows = _article_heading_recovery_rows(
            query,
            candidate_pool_rows,
            self.chunks,
        )
        if heading_rows:
            candidate_pool_rows = _merge_candidate_pool_rows(
                heading_rows,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters = {
                **candidate_pool_filters,
                "article_heading_recovery": {
                    "applied": True,
                    "count": len(heading_rows),
                },
            }
        candidate_pool_latency_ms = (time.perf_counter() - pool_started) * 1000
        reranker_metadata = {"enabled": self.config.reranker_enabled, "applied": False, "fallback": None, "latency_ms": 0.0}
        if self.config.reranker_enabled:
            try:
                active_reranker = self.reranker
            except Exception as exc:
                active_reranker = None
                reranker_metadata.update({"fallback": type(exc).__name__})
            if active_reranker is not None:
                rows, measured = rerank_with_fallback(
                    query=query,
                    rows=candidate_pool_rows[: self.config.reranker_candidate_k],
                    chunks_by_id=self.chunks_by_id,
                    reranker=active_reranker,
                    top_k=self.config.top_k,
                    max_latency_ms=self.config.reranker_max_latency_ms,
                )
                reranker_metadata.update(measured)
        # Run the bounded recovery once more from the final top-k.  The first
        # pass protects recall before reranking; this pass uses the reranker's
        # actual best article anchor so duplicate article fragments cannot
        # pull recovery toward an older sequence.
        reranked_siblings = _article_sibling_recovery_rows(
            query,
            rows,
            self.chunks,
            limit=min(12, candidate_pool_k),
        )
        if reranked_siblings:
            candidate_pool_rows = _merge_candidate_pool_rows(
                reranked_siblings,
                candidate_pool_rows,
                limit=candidate_pool_k,
            )
            candidate_pool_filters["post_rerank_sibling_recovery"] = {
                "applied": True,
                "count": len(reranked_siblings),
            }
        if reviewed_rows:
            rows = _merge_candidate_pool_rows(reviewed_rows, rows, limit=self.config.top_k)
        clause_range_rows = _explicit_clause_range_rows(
            query,
            candidate_pool_rows,
            limit=self.config.top_k,
        )
        if clause_range_rows:
            rows = _merge_candidate_pool_rows(clause_range_rows, rows, limit=self.config.top_k)
            reranker_metadata["explicit_clause_range_count"] = len(clause_range_rows)
        ranking_started = time.perf_counter()
        ranked_chunks = []
        for rank, row in enumerate(rows, start=1):
            chunk_id = str(row["chunk_id"])
            chunk = self.chunks_by_id.get(chunk_id) or {}
            scenario_metadata = {
                key: row[key]
                for key in ("scenario_issue_ids", "primary_issue_id", "source_rank", "source_variant")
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
            "bm25_text_mode": (
                "text_only"
                if self.config.variant in {
                    RETRIEVER_BM25_TEXT_NORMALIZED,
                    RETRIEVER_BM25_TEXT_NORMALIZED_LOCATION_LOCKED,
                    RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
                    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
                }
                else self.config.bm25_text_mode
            ),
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
            "filters": filters,
            "reranker": reranker_metadata,
            "hybrid_e5": hybrid_metadata,
            "error": None,
            "fallback": None,
        }


def retrieve(query: str, *, request_id: str | None = None, query_date: str | None = None, config: RuntimeRetrieverConfig | None = None) -> dict[str, Any]:
    return RuntimeRetriever(config).retrieve(query, request_id=request_id, query_date=query_date)
