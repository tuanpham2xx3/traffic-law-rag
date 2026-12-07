"""Build a 920-query strictly leak-free Runtime-Corpus Replay dataset across all 12 runtime doc_ids for Iter 3."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import re
from typing import Any

from tokenizers import Tokenizer

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.eval.run_phase4_final_benchmark import (
    EXPANDED90_CASES_JSON,
    EXPANDED90_YAML_SOURCES,
    RUNTIME_CORPUS_PATH,
    UNSEEN_SLANG_SUITE_SPEC,
    VALIDATION70_PATH,
    load_expanded90_cases,
)
from traffic_rag.runtime.source_verification import normalize_text


BUNDLE = REPO_ROOT / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"

DOC_LABELS = {
    "LAW-DUONGBO-2024": "Luật Đường bộ 2024",
    "LAW-TTATGTDB-2024": "Luật Trật tự, an toàn giao thông đường bộ 2024",
    "ND-165-2024": "Nghị định 165/2024/NĐ-CP",
    "ND-168-2024": "Nghị định 168/2024/NĐ-CP",
    "ND-238-2026": "Nghị định 238/2026/NĐ-CP",
    "ND-241-2026": "Nghị định 241/2026/NĐ-CP",
    "TT-105-2026-BCA": "Thông tư 105/2026/TT-BCA",
    "TT-13-2025-BCA": "Thông tư 13/2025/TT-BCA",
    "TT-47-2024-BGTVT": "Thông tư 47/2024/TT-BGTVT",
    "TT-51-2025-BCA": "Thông tư 51/2025/TT-BCA",
    "TT-65-2024-BCA": "Thông tư 65/2024/TT-BCA",
    "TT-79-2024-BCA": "Thông tư 79/2024/TT-BCA",
}

DOC_SHORT_ALIASES = {
    "LAW-DUONGBO-2024": "Luật số 35/2024/QH15",
    "LAW-TTATGTDB-2024": "Luật số 36/2024/QH15",
    "ND-165-2024": "NĐ 165/2024",
    "ND-168-2024": "NĐ 168/2024",
    "ND-238-2026": "NĐ 238/2026",
    "ND-241-2026": "NĐ 241/2026",
    "TT-105-2026-BCA": "TT 105/2026",
    "TT-13-2025-BCA": "TT 13/2025",
    "TT-47-2024-BGTVT": "TT 47/2024",
    "TT-51-2025-BCA": "TT 51/2025",
    "TT-65-2024-BCA": "TT 65/2024",
    "TT-79-2024-BCA": "TT 79/2024",
}

TARGET_COUNTS = {
    "ND-168-2024": 170,
    "LAW-TTATGTDB-2024": 130,
    "LAW-DUONGBO-2024": 110,
    "TT-79-2024-BCA": 120,
    "TT-47-2024-BGTVT": 95,
    "TT-65-2024-BCA": 65,
    "TT-13-2025-BCA": 65,
    "ND-165-2024": 60,
    "ND-241-2026": 45,
    "ND-238-2026": 30,
    "TT-105-2026-BCA": 20,
    "TT-51-2025-BCA": 10,
}

PRIORITY_KEYWORDS = (
    "hiệu lực",
    "bãi bỏ",
    "hết hiệu lực",
    "chuyển tiếp",
    "thay thế",
    "sửa đổi",
    "trừ điểm",
    "phục hồi điểm",
    "giấy phép lái xe",
    "phạt tiền",
    "tước quyền",
    "biển số định danh",
    "thu hồi",
    "đăng ký xe",
    "kiểm định",
    "miễn kiểm định",
    "35/202",
    "35/201",
    "24/2023",
)


def tokenize_vi(text: str) -> list[str]:
    return re.findall(r"[0-9a-zA-ZÀ-ỹ]+", text.lower())


def char_ngrams(text: str, n: int = 5) -> set[str]:
    s = re.sub(r"\s+", " ", text.strip())
    if len(s) < n:
        return {s} if s else set()
    return {s[i : i + n] for i in range(len(s) - n + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


def load_forbidden_queries() -> list[dict[str, Any]]:
    forbidden: list[dict[str, Any]] = []
    for row in map(json.loads, VALIDATION70_PATH.read_text(encoding="utf-8").splitlines()):
        q = str(row.get("query") or "").strip()
        if q:
            forbidden.append({"source": "validation70", "id": row.get("query_id"), "text": q})
    for case in load_expanded90_cases(EXPANDED90_CASES_JSON, EXPANDED90_YAML_SOURCES):
        q = str(case.get("question") or "").strip()
        if q:
            forbidden.append({"source": "expanded90", "id": case.get("id"), "text": q})
    for item in UNSEEN_SLANG_SUITE_SPEC:
        q = str(item.get("query") or "").strip()
        if q:
            forbidden.append({"source": "unseen_slang", "id": item.get("id"), "text": q})
    seen_s431: set[str] = set()
    for line in (BUNDLE / "S431" / "train-pairs.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        qid = str(row.get("query_id"))
        if qid not in seen_s431:
            seen_s431.add(qid)
            q = str(row.get("query") or "").strip()
            if q:
                forbidden.append({"source": "s431", "id": qid, "text": q})

    for item in forbidden:
        norm = normalize_text(item["text"])
        item["norm"] = norm
        item["tokens"] = set(norm.split())
        item["ngrams"] = char_ngrams(norm, 5)
    return forbidden


def is_clean_passage(text: str) -> bool:
    t = text.strip()
    if len(t) < 60:
        return False
    lower = t.lower()
    if any(bad in lower for bad in ("công báo/số", "người ký:", "chinhphu.vn", "độc lập - tự do - hạnh phúc")):
        return False
    words = t.split()
    if len(words) < 10:
        return False
    return True


def priority_score(chunk: dict[str, Any]) -> int:
    t = str(chunk.get("text") or "").lower()
    h = " ".join(chunk.get("heading_chain") or []).lower()
    combined = f"{h} {t}"
    score = 0
    for kw in PRIORITY_KEYWORDS:
        if kw in combined:
            score += 2
    if (chunk.get("article_path") or {}).get("clause"):
        score += 1
    return score


def make_synthetic_query(chunk: dict[str, Any], variant_idx: int) -> str | None:
    doc_id = str(chunk["doc_id"])
    doc_label = DOC_LABELS.get(doc_id, doc_id)
    doc_short = DOC_SHORT_ALIASES.get(doc_id, doc_label)
    ap = chunk.get("article_path") or {}
    article = str(ap.get("article") or "").strip()
    clause = str(ap.get("clause") or "").strip()
    point = str(ap.get("point") or "").strip()
    heading_chain = chunk.get("heading_chain") or []
    heading = str(heading_chain[-1] if heading_chain else "").strip()
    heading = re.sub(r"^#+\s*", "", heading).strip()
    heading_topic = re.sub(r"^Điều\s+\d+[a-zA-Z]?\.\s*", "", heading).strip()

    raw_text = str(chunk.get("text") or "").strip()
    lines = [re.sub(r"^#+\s*", "", ln).strip() for ln in raw_text.splitlines() if ln.strip()]
    body = " ".join(ln for ln in lines if not ln.startswith("Điều "))
    body = re.sub(r"^(?:Khoản\s+)?\d+[a-zA-Z]?[.)]\s*", "", body).strip()
    body = re.sub(r"^[a-zđ][.)]\s*", "", body).strip()
    body = re.sub(r"\s+", " ", body)
    words = body.split()
    if len(words) < 7:
        return None
    snippet_long = " ".join(words[:18]).rstrip(".,;:")
    snippet_short = " ".join(words[:11]).rstrip(".,;:")
    snippet_tail = " ".join(words[max(0, len(words) // 2 - 4) : max(0, len(words) // 2 + 8)]).rstrip(".,;:")
    lower_body = body.lower()

    loc = ""
    if point and clause and article:
        loc = f"điểm {point} khoản {clause} {article}"
    elif clause and article:
        loc = f"khoản {clause} {article}"
    elif article:
        loc = article

    # Domain-targeted legal templates + diverse phrasing
    mode = variant_idx % 8
    if mode == 0 and any(k in lower_body for k in ("hiệu lực", "bãi bỏ", "thay thế", "chuyển tiếp")):
        if loc:
            return f"Theo {doc_short} ({loc}), quy định về hiệu lực, bãi bỏ hoặc chuyển tiếp nêu gì đối với {snippet_short.lower()}?"
        return f"Hiệu lực thi hành và điều khoản chuyển tiếp của {doc_label} quy định thế nào về {snippet_short.lower()}?"
    if mode == 1 and any(k in lower_body for k in ("trừ điểm", "phục hồi điểm", "hết điểm", "kiểm tra kiến thức")):
        return f"Quy định trừ điểm và phục hồi điểm GPLX đối với trường hợp {snippet_short.lower()} là gì?"
    if mode == 2 and any(k in lower_body for k in ("phạt tiền", "tước quyền", "tịch thu", "đình chỉ")):
        return f"Mức phạt tiền và hình thức xử phạt bổ sung khi {snippet_short.lower()} theo {doc_short}?"
    if mode == 3 and heading_topic and len(heading_topic) >= 8:
        return f"Quy định về {heading_topic.lower()}: {snippet_long}?"
    if mode == 4:
        return f"Trường hợp {snippet_long[0].lower() + snippet_long[1:] if len(snippet_long) > 1 else snippet_long} được xử lý hoặc áp dụng như thế nào?"
    if mode == 5 and heading_topic:
        return f"{heading_topic} ({doc_short}): {snippet_tail or snippet_short}?"
    if mode == 6 and loc:
        return f"Theo {doc_label} tại {loc}, nội dung {snippet_short[0].lower() + snippet_short[1:] if len(snippet_short) > 1 else snippet_short} được quy định ra sao?"
    if mode == 7:
        return f"Chi tiết quy định của {doc_short} về việc {snippet_short[0].lower() + snippet_short[1:] if len(snippet_short) > 1 else snippet_short}"
    return f"Quy định tại {doc_label}: {snippet_long}?"


def build_replay(output_path: Path, seed: int = 202612073) -> dict[str, Any]:
    chunks = [json.loads(line) for line in RUNTIME_CORPUS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(chunks) == 4825

    forbidden = load_forbidden_queries()

    # Build BM25 index over all 4,825 runtime chunks
    doc_tokens = [tokenize_vi(str(c.get("text") or "")) for c in chunks]
    doc_tf = [Counter(toks) for toks in doc_tokens]
    doc_len = [len(toks) for toks in doc_tokens]
    avgdl = sum(doc_len) / len(doc_len)
    df: Counter[str] = Counter()
    for tf in doc_tf:
        for term in tf:
            df[term] += 1
    n_docs = len(chunks)
    k1, b = 1.5, 0.75

    def bm25_top15(query_text: str, anchor_idx: int) -> list[int]:
        q_toks = tokenize_vi(query_text)
        scored: list[tuple[float, int]] = []
        for idx, tf in enumerate(doc_tf):
            score = 0.0
            dl = doc_len[idx]
            if dl == 0:
                continue
            for term in q_toks:
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
                denom = freq + k1 * (1.0 - b + b * dl / avgdl)
                score += idf * (freq * (k1 + 1.0)) / denom
            if score > 0.0:
                scored.append((score, idx))
        scored.sort(key=lambda x: -x[0])
        top = [idx for _, idx in scored[:15]]
        if anchor_idx not in top:
            if len(top) >= 15:
                top[-1] = anchor_idx
            else:
                top.append(anchor_idx)
        return top

    tok = Tokenizer.from_file(str(BUNDLE / "tokenizer" / "tokenizer.json"))
    tok.no_truncation()

    rng = random.Random(seed)
    by_doc: dict[str, list[int]] = defaultdict(list)
    for idx, c in enumerate(chunks):
        ap = c.get("article_path") or {}
        if (ap.get("article") or ap.get("clause")) and is_clean_passage(str(c.get("text") or "")):
            by_doc[str(c["doc_id"])].append(idx)

    replay_groups: list[dict[str, Any]] = []
    seen_query_norms: set[str] = set()
    max_forb_tok_jacc = 0.0
    max_forb_char_jacc = 0.0
    rejected_overlap = 0
    max_pair_tokens = 0
    over_384 = 0

    for doc_id, target_n in TARGET_COUNTS.items():
        pool = list(by_doc.get(doc_id, []))
        rng.shuffle(pool)
        # Prioritize validity/repeal/transition/points/fine chunks first while keeping randomness
        pool.sort(key=lambda i: -priority_score(chunks[i]))

        # Allow multiple distinct query variants for small high-value docs (TT-65, TT-105, TT-51)
        picked = 0
        pass_num = 0
        while picked < target_n and pass_num < 4:
            for offset, chunk_idx in enumerate(pool):
                if picked >= target_n:
                    break
                chunk = chunks[chunk_idx]
                v_idx = pass_num * 3 + offset
                query = make_synthetic_query(chunk, v_idx)
                if not query:
                    continue
                norm = normalize_text(query)
                if not norm or norm in seen_query_norms:
                    continue
                q_tokens = set(norm.split())
                q_ngrams = char_ngrams(norm, 5)

                overlap = False
                local_max_tj = 0.0
                local_max_cj = 0.0
                for f in forbidden:
                    if norm == f["norm"]:
                        overlap = True
                        break
                    if len(norm) >= 20 and len(f["norm"]) >= 20 and (norm in f["norm"] or f["norm"] in norm):
                        overlap = True
                        break
                    tj = jaccard(q_tokens, f["tokens"])
                    cj = jaccard(q_ngrams, f["ngrams"])
                    local_max_tj = max(local_max_tj, tj)
                    local_max_cj = max(local_max_cj, cj)
                    if tj >= 0.45 or cj >= 0.45:
                        overlap = True
                        break
                if overlap:
                    rejected_overlap += 1
                    continue
                max_forb_tok_jacc = max(max_forb_tok_jacc, local_max_tj)
                max_forb_char_jacc = max(max_forb_char_jacc, local_max_cj)

                seen_query_norms.add(norm)
                cand_indices = bm25_top15(query, chunk_idx)
                candidates = []
                for ci in cand_indices:
                    cc = chunks[ci]
                    passage = str(cc.get("text") or "").strip()
                    n_tok = len(tok.encode(query, passage).ids)
                    max_pair_tokens = max(max_pair_tokens, n_tok)
                    if n_tok > 384:
                        over_384 += 1
                    candidates.append(
                        {
                            "pair_id": "replay3::" + hashlib.sha256(f"{doc_id}:{chunk['chunk_id']}:{cc['chunk_id']}:{pass_num}".encode("utf-8")).hexdigest()[:20],
                            "chunk_id": str(cc["chunk_id"]),
                            "passage": passage,
                            "passage_sha256": hashlib.sha256(passage.encode("utf-8")).hexdigest(),
                            "label": None,
                            "kind": "runtime_replay_bm25",
                            "doc_id": str(cc["doc_id"]),
                            "is_anchor": ci == chunk_idx,
                        }
                    )
                replay_groups.append(
                    {
                        "query_id": f"replay3-{doc_id}-{picked+1:03d}",
                        "query": query,
                        "doc_id": doc_id,
                        "anchor_chunk_id": str(chunk["chunk_id"]),
                        "candidates": candidates,
                    }
                )
                picked += 1
            pass_num += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in replay_groups),
        encoding="utf-8",
    )
    meta = {
        "schema": "runtime-corpus-replay-v2",
        "query_count": len(replay_groups),
        "total_candidates": sum(len(r["candidates"]) for r in replay_groups),
        "doc_id_counts": dict(Counter(r["doc_id"] for r in replay_groups)),
        "rejected_near_overlap": rejected_overlap,
        "max_forbidden_token_jaccard": round(max_forb_tok_jacc, 4),
        "max_forbidden_char5_jaccard": round(max_forb_char_jacc, 4),
        "max_pair_tokens": max_pair_tokens,
        "pairs_over_384_tokens": over_384,
        "locked_test_read": False,
        "sha256": hashlib.sha256(output_path.read_bytes()).hexdigest(),
    }
    output_path.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter3-colab" / "runtime_replay_920.jsonl",
    )
    args = parser.parse_args()
    meta = build_replay(args.output)
    print(json.dumps(meta, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
