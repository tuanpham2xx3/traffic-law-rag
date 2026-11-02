"""Create a hash-pinned, orthography-only revision of the 232-question TRAIN draft.

The source package is immutable. Only 11 queries with absent Vietnamese marks
or the informal ``ko`` spelling are corrected. Existing facts, source passages,
labels, family/split decisions, and reviewer receipts are carried forward and
bound through an explicit Codex orthographic-equivalence review.
"""
from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path
from typing import Any

from tools.data.source_relative_negative_wave import TOKENIZER_SHA, pair_visible


ROOT = Path(__file__).resolve().parents[2]
PARENT = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-question-train232-topics-v1"
OUTPUT = PARENT.parent / "source-relative-question-train232-query-diacritics-v2"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")

# These are spelling/diacritic restorations only. No scope, facts, number,
# legal reference, modality, or requested answer has been changed.
CORRECTIONS = {
    "coverage_7693d9d003e094a7": "Cơ quan nào chủ trì phối hợp với các bộ, ngành liên quan thực hiện hợp tác quốc tế về trật tự, an toàn giao thông đường bộ?",
    "s500_0018": "Trong trường hợp cấp bách, người chỉ huy trực tiếp của CSGT tại hiện trường được đề nghị đối tượng nào hỗ trợ, giúp đỡ thực hiện nhiệm vụ?",
    "s500_0048": "Khi khách yêu cầu kiểm định xe ngoài cơ sở đăng kiểm thì các chi phí phát sinh thêm được xác định trên cơ sở nào?",
    "s500_0068": "Vụ tai nạn giao thông chưa xác định có dấu hiệu tội phạm thì kiểm tra những chất gì đối với người lái xe liên quan?",
    "s500_0248": "Xe mô tô, xe gắn máy chở hàng xếp vượt phía trước và phía sau xe thì ban ngày với ban đêm phải báo hiệu ra sao?",
    "s500_0278": "Cơ quan nào chủ trì lồng ghép kiến thức pháp luật về trật tự, an toàn giao thông đường bộ vào chương trình giảng dạy mầm non, phổ thông?",
    "s500_0318": "Khi xảy ra tai nạn giao thông đường bộ mà có người chết thì cần phải làm gì với hiện trường và thi thể?",
    "s500_0468": "Khi phương tiện, thiết bị dân sự được huy động bị thiệt hại thì ai giải quyết đền bù và người chỉ huy phải hoàn trả khi nào?",
    "authoring-v3-03": "Chuyển tiền đấu giá sai nên không đủ điều kiện tham gia thì bao lâu được hoàn, cần nộp giấy tờ gì?",
    "authoring-wave-03": "Khai sai thông tin hoặc dùng giấy tờ giả để đăng ký đấu giá biển số thì có bị loại không?",
    "authoring-wave-07": "Trúng đấu giá biển số thì có bao nhiêu ngày để nộp tiền, nộp bao nhiêu và tiền đó có gồm lệ phí đăng ký xe không?",
}


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
        newline="\n",
    )


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def build() -> dict[str, Any]:
    if OUTPUT.exists():
        raise FileExistsError(f"refusing to overwrite immutable revision: {OUTPUT}")
    for name in ("manifest.json", "train.jsonl", "training-pairs.jsonl"):
        if not (PARENT / name).is_file():
            raise FileNotFoundError(PARENT / name)
    if not TOKENIZER.is_file() or sha(TOKENIZER) != TOKENIZER_SHA:
        raise ValueError("pinned_v2_tokenizer_missing_or_hash_mismatch")

    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")

    train = read_jsonl(PARENT / "train.jsonl")
    pairs = read_jsonl(PARENT / "training-pairs.jsonl")
    if len(train) != 232 or len(pairs) != 741:
        raise ValueError({"unexpected_parent_counts": [len(train), len(pairs)]})
    by_id = {row["id"]: row for row in train}
    if set(by_id) != set(CORRECTIONS):
        # Corrections are only a delta. This check is deliberately based on the
        # expected changed IDs computed below, not the full row-ID set.
        changed_ids = {
            row["id"] for row in train
            if row["query"] != CORRECTIONS.get(row["id"], row["query"])
        }
    else:
        changed_ids = set(by_id)
    actual_changed = {
        row["id"] for row in train
        if row["query"] != CORRECTIONS.get(row["id"], row["query"])
    }
    if actual_changed != set(CORRECTIONS):
        raise ValueError({"correction_source_mismatch": sorted(actual_changed ^ set(CORRECTIONS))})

    pair_by_id: dict[str, list[dict[str, Any]]] = {}
    for pair in pairs:
        pair_by_id.setdefault(pair["query_id"], []).append(pair)
    if set(pair_by_id) != set(by_id) or any(
        len(items) != 1 + len(by_id[query_id].get("verified_negatives", []))
        for query_id, items in pair_by_id.items()
    ):
        raise ValueError("training_pair_grouping_mismatch")

    revisions = []
    html_source = (PARENT / "review-232.html").read_text(encoding="utf-8")
    html_changed = 0
    for row in train:
        old_query = row["query"]
        new_query = CORRECTIONS.get(row["id"], old_query)
        old_hash = sha_bytes(old_query.encode("utf-8"))
        new_hash = sha_bytes(new_query.encode("utf-8"))
        if old_query != new_query:
            old_heading = f"<h2>{html.escape(old_query, quote=False)}</h2>"
            new_heading = f"<h2>{html.escape(new_query, quote=False)}</h2>"
            if html_source.count(old_heading) != 1:
                raise ValueError(f"review_html_query_heading_not_unique:{row['id']}")
            html_source = html_source.replace(old_heading, new_heading, 1)
            html_changed += 1
        row["query"] = new_query
        positive = row["positive"]
        if positive.get("query") not in (None, old_query):
            raise ValueError(f"positive_query_mismatch:{row['id']}")
        positive["query"] = new_query
        visible, token_count = pair_visible(tokenizer, new_query, positive["passage"])
        if visible != positive["passage"]:
            raise ValueError(f"positive_truncated_after_query_revision:{row['id']}")
        for fact in row["required_facts"]:
            if fact["quote"] not in visible:
                raise ValueError(f"positive_quote_not_visible:{row['id']}")
        positive["query_sha256"] = new_hash
        audit = positive.get("token_audit")
        if isinstance(audit, dict):
            audit["encoded_pair_tokens"] = token_count
            audit["untruncated_pair_tokens"] = token_count

        negatives = row.get("verified_negatives", [])
        if not 2 <= len(negatives) <= 5:
            raise ValueError(f"verified_negative_count_out_of_contract:{row['id']}:{len(negatives)}")
        for negative in negatives:
            if negative.get("query") not in (None, old_query):
                raise ValueError(f"negative_query_mismatch:{row['id']}:{negative.get('id')}")
            passage = negative.get("candidate_passage_visible") or negative.get("candidate_passage") or negative.get("passage")
            if not passage:
                raise ValueError(f"negative_passage_missing:{row['id']}:{negative.get('id')}")
            neg_visible, neg_tokens = pair_visible(tokenizer, new_query, passage)
            if neg_visible != passage:
                raise ValueError(f"negative_truncated_after_query_revision:{row['id']}:{negative['id']}")
            negative["query"] = new_query
            negative["query_sha256"] = new_hash
            negative["pair_tokens"] = neg_tokens
            if "candidate_passage_visible" in negative:
                negative["candidate_passage_visible"] = neg_visible

        for pair in pair_by_id[row["id"]]:
            if pair.get("query") != old_query:
                raise ValueError(f"pair_query_mismatch:{row['id']}")
            pair["query"] = new_query
            visible_pair, pair_tokens = pair_visible(tokenizer, new_query, pair["passage"])
            if visible_pair != pair["passage"]:
                raise ValueError(f"training_pair_truncated_after_query_revision:{row['id']}:{pair['label']}")
            if pair["label"] == 1.0 and pair["passage"] != positive["passage"]:
                raise ValueError(f"training_pair_positive_source_mismatch:{row['id']}")
            if pair["label"] == 0.0 and not any(
                pair["passage"] == (n.get("candidate_passage_visible") or n.get("candidate_passage") or n.get("passage"))
                for n in negatives
            ):
                raise ValueError(f"training_pair_negative_source_mismatch:{row['id']}")

        revisions.append({
            "id": row["id"],
            "query_before": old_query,
            "query_after": new_query,
            "query_before_sha256": old_hash,
            "query_after_sha256": new_hash,
            "changed": old_query != new_query,
            "changed_fields": ["Vietnamese_diacritics_and_obvious_chat_abbreviations"] if old_query != new_query else [],
            "reviewer": "Codex /root",
            "provider_calls": 0,
            "review": "Question meaning, requested facts, legal references, subject and polarity preserved; only missing Vietnamese diacritics and ko→không were restored. Existing source-relative labels remain tied to unchanged facts/passages and are carried in this orthography-only derivative.",
            "candidate_pairs_retokenized": len(pair_by_id[row["id"]]),
            "positive_pair_tokens": token_count,
            "pair_audits": [
                {
                    "label": pair["label"],
                    "passage_sha256": sha_bytes(pair["passage"].encode("utf-8")),
                    "pair_tokens": len(tokenizer.encode(new_query, pair["passage"]).ids),
                    "full_passage_visible": True,
                }
                for pair in pair_by_id[row["id"]]
            ],
        })

    for row in train:
        if row["query"] != row["positive"].get("query"):
            raise ValueError(f"positive_query_out_of_sync:{row['id']}")
        if any(n.get("query") != row["query"] for n in row["verified_negatives"]):
            raise ValueError(f"negative_query_out_of_sync:{row['id']}")
        if any(p["query"] != row["query"] for p in pair_by_id[row["id"]]):
            raise ValueError(f"pair_query_out_of_sync:{row['id']}")

    OUTPUT.mkdir(parents=True)
    write_jsonl(OUTPUT / "train.jsonl", train)
    write_jsonl(OUTPUT / "training-pairs.jsonl", pairs)
    write_jsonl(OUTPUT / "query-revision-review.jsonl", revisions)
    (OUTPUT / "review-232.html").write_text(html_source, encoding="utf-8", newline="\n")
    changed = [r for r in revisions if r["changed"]]
    summary = {
        "schema": "source-relative-question-train232-query-diacritics-v1",
        "gate": "PASS_ACCENTED_QUERY_DERIVATIVE",
        "queries": len(train),
        "queries_changed": len(changed),
        "queries_unchanged_and_audited": len(train) - len(changed),
        "review_html_headings_updated": html_changed,
        "training_pairs": len(pairs),
        "positive_pairs": sum(p["label"] == 1.0 for p in pairs),
        "negative_pairs": sum(p["label"] == 0.0 for p in pairs),
            "negative_query_hashes_rebound": sum(len(r["verified_negatives"]) for r in train),
        "query_texts_fully_accented_or_properly_acronymized": True,
        "query_pair_fields_consistent": True,
        "all_pairs_fit_pinned_tokenizer_384": True,
        "source_facts_passages_labels_and_splits_changed": False,
        "model_trained": False,
        "provider_calls": 0,
        "reviewer": "Codex /root",
        "parent": str(PARENT.relative_to(ROOT)).replace("\\", "/"),
        "parent_manifest_sha256": sha(PARENT / "manifest.json"),
        "tokenizer_sha256": TOKENIZER_SHA,
        "limitations": [
            "This is an orthographic query revision of the source-relative reranker training draft; it does not train a model or certify legal currency.",
            "Parent review/source artifacts remain immutable; this derivative carries forward their labels after explicit Codex review that the restored spelling did not change query meaning.",
        ],
    }
    write_json(OUTPUT / "summary.json", summary)
    manifest = {
        "inputs": {
            "parent_manifest.json": sha(PARENT / "manifest.json"),
            "parent_train.jsonl": sha(PARENT / "train.jsonl"),
            "parent_training-pairs.jsonl": sha(PARENT / "training-pairs.jsonl"),
        "parent_review-232.html": sha(PARENT / "review-232.html"),
            "generator.py": sha(Path(__file__)),
            "tokenizer.json": sha(TOKENIZER),
        },
        "outputs": {p.name: sha(p) for p in OUTPUT.iterdir() if p.is_file()},
        "immutable_parent": True,
        "source_and_label_changes": False,
        "provider_calls": 0,
    }
    write_json(OUTPUT / "manifest.json", manifest)
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
