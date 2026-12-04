"""Build a fresh source packet for the next 50 source-relative questions.

This is an allocation/source-packet stage only. It deliberately does not mark
rows TRAIN-admitted: each selected family is currently quarantined until the
question labels and a new exact split revision are reviewed.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
OUT = H / "source-relative-question-wave-v6-50"
PARENTS = {
    "train232": H / "source-relative-question-train232-query-diacritics-v2",
    "topic_audit": H / "source-relative-question-train232-topic-audit-v1",
    "coverage": H / "source-relative-question-train232-proposition-coverage-v1",
    "eligibility": H / "source-relative-authoring-eligibility-v2",
    "split": H / "source-relative-question-next50-followon-train-admission-v2",
    "chunks": H / "train-chunk-revision-v2",
}
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
TOKENIZER_SHA = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
QUOTAS = {
    "fees_finance": 2,
    "infrastructure_safety": 8,
    "licensing_training": 6,
    "other_normative": 6,
    "procedures_documents": 4,
    "state_management": 9,
    "transport_business": 3,
    "validity_amendment": 12,
}


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def norm_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def canonical_chunk_family(chunk: dict[str, Any]) -> str | None:
    article_path = chunk.get("article_path") or {}
    match = re.search(r"(\d+)", str(article_path.get("article") or ""))
    if not match:
        return None
    doc_id = re.sub(r"-PART\d+$", "", str(chunk.get("doc_id") or ""))
    return f"{doc_id}::dieu_{int(match.group(1))}"


def canonical_unit_family(unit: dict[str, Any]) -> str:
    return re.sub(r"-PART\d+(?=::)", "", str(unit["article_family"]))


def load_parent_hashes() -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for name, rel in PARENTS.items():
        folder = ROOT / rel
        manifest = folder / "manifest.json"
        if not manifest.is_file():
            raise FileNotFoundError(manifest)
        value = json.loads(manifest.read_text(encoding="utf-8"))
        for relpath, expected in value.get("outputs", {}).items():
            path = folder / relpath
            if not path.is_file() or sha(path) != expected:
                raise ValueError(f"parent_manifest_mismatch:{name}:{relpath}")
        result[name] = {"manifest_sha256": sha(manifest)}
    return result


def build() -> dict[str, Any]:
    if OUT.exists():
        raise FileExistsError(OUT)
    parent_hashes = load_parent_hashes()
    tokenizer_bytes = TOKENIZER.read_bytes()
    if sha_bytes(tokenizer_bytes) != TOKENIZER_SHA:
        raise ValueError("pinned_tokenizer_hash_mismatch")
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")

    eligible = {r["canonical_family"]: r for r in jsonl(ROOT / PARENTS["eligibility"] / "eligible-authoring-families.jsonl")}
    uncovered = jsonl(ROOT / PARENTS["coverage"] / "uncovered-article-families.jsonl")
    units = jsonl(ROOT / PARENTS["coverage"].parent / "coverage-inventory-v2" / "answer-units.jsonl")
    chunks = jsonl(ROOT / PARENTS["chunks"] / "chunks.jsonl")
    split_rows = json.loads((ROOT / PARENTS["split"] / "split-decisions.json").read_text(encoding="utf-8"))
    component_rows = json.loads((ROOT / PARENTS["split"] / "family-component-registry.json").read_text(encoding="utf-8"))
    component_by_family = {family: row for row in component_rows for family in row.get("families", [])}
    split_by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in split_rows:
        split_by_family[row.get("canonical_family")].append(row)
    chunk_by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for chunk in chunks:
        family = canonical_chunk_family(chunk)
        if family:
            chunk_by_family[family].append(chunk)
    units_by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for unit in units:
        units_by_family[canonical_unit_family(unit)].append(unit)

    uncovered_by_family = {canonical_unit_family(row): row for row in uncovered}
    candidates: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for family, article in uncovered_by_family.items():
        eligibility = eligible.get(family)
        if not eligibility or family == "ND-67-2023::dieu_7":
            continue
        component = component_by_family.get(family)
        if not component or component.get("split") != "quarantine" or component.get("train_admitted") is not False:
            continue
        witnesses = [r for r in split_by_family.get(family, []) if r.get("split") == "quarantine" and r.get("train_admitted") is False]
        if not witnesses:
            raise ValueError(f"missing_exact_quarantine_witness:{family}")
        for unit in units_by_family.get(family, []):
            topic = unit.get("topic")
            if topic != article.get("primary_topic") or topic not in QUOTAS:
                continue
            unit_text = norm_space(unit.get("text", ""))
            if len(unit_text) < 100:
                continue
            for chunk in chunk_by_family.get(family, []):
                if (chunk.get("article_path") or {}).get("table") or (chunk.get("article_path") or {}).get("appendix"):
                    continue
                source_text = norm_space(chunk.get("text", ""))
                if not unit_text or unit_text not in source_text:
                    continue
                if len(tokenizer.encode("Theo quy định pháp luật giao thông, " + chunk["text"]).ids) > 384:
                    continue
                source_path = ROOT / str(chunk.get("source_md") or "")
                accepted = eligibility.get("accepted_source_files") or []
                accepted_hashes = {a.get("sha256") for a in accepted if Path(str(a.get("path", ""))).name == source_path.name}
                if not source_path.is_file() or sha(source_path) not in accepted_hashes:
                    raise ValueError(f"accepted_source_hash_mismatch:{family}:{chunk.get('chunk_id')}")
                candidates[topic][family].append({
                    "unit": unit,
                    "chunk": chunk,
                    "eligibility": eligibility,
                    "component": component,
                    "quarantine_witnesses": witnesses,
                })
                break

    selected: list[dict[str, Any]] = []
    selected_families: set[str] = set()
    selected_by_topic: Counter[str] = Counter()
    # Deterministic rank favors moderate, independently answerable propositions
    # while retaining exact source and one-family-per-question coverage.
    for topic, quota in QUOTAS.items():
        options = []
        for family, rows in candidates[topic].items():
            if family in selected_families:
                continue
            row = max(rows, key=lambda x: (
                min(int(x["unit"].get("complexity_score", 0)), 3),
                min(len(norm_space(x["unit"].get("text", ""))), 900),
                x["unit"]["unit_id"],
            ))
            score = (abs(min(int(row["unit"].get("complexity_score", 0)), 3) - 2),
                     abs(len(norm_space(row["unit"].get("text", ""))) - 420),
                     hashlib.sha256(family.encode("utf-8")).hexdigest())
            options.append((score, family, row))
        options.sort(key=lambda x: x[0])
        if len(options) < quota:
            raise ValueError(f"insufficient_fresh_exact_source_candidates:{topic}:{len(options)}<{quota}")
        for _, family, row in options[:quota]:
            selected_families.add(family)
            selected_by_topic[topic] += 1
            chunk = row["chunk"]
            component = row["component"]
            selected.append({
                "slot": len(selected) + 1,
                "id": f"wave6-{len(selected)+1:03d}",
                "canonical_family": family,
                "relation_component": component["component_id"],
                "primary_topic": topic,
                "unit_id": row["unit"]["unit_id"],
                "unit_text": row["unit"]["text"],
                "unit_complexity_score": row["unit"].get("complexity_score"),
                "unit_complexity_flags": row["unit"].get("complexity_flags", []),
                "source_status": "accepted_source_exact_hash; currently_quarantined_pending_new_split_revision",
                "current_split": component.get("split"),
                "train_admitted": False,
                "exact_split_witness_rows": row["quarantine_witnesses"],
                "source": {
                    "chunk_id": chunk["chunk_id"],
                    "passage": chunk["text"],
                    "passage_sha256": sha_bytes(chunk["text"].encode("utf-8")),
                    "source_revision_sha256": chunk.get("source_revision_sha256"),
                    "source_edition": chunk.get("source_edition"),
                    "source_md": chunk.get("source_md"),
                    "page_start": chunk.get("page_start"),
                    "page_end": chunk.get("page_end"),
                    "article_path": chunk.get("article_path"),
                },
                "draft_question": None,
                "required_facts": [],
                "negative_candidates": [],
                "review_status": "SOURCE_PACKET_ONLY_NOT_QUESTION_OR_TRAIN_ADMITTED",
            })

    if len(selected) != 50 or len(selected_families) != 50:
        raise ValueError("exact_50_unique_family_gate_failed")
    OUT.mkdir(parents=True)
    packet_path = OUT / "source-packets.jsonl"
    packet_path.write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in selected), encoding="utf-8")
    summary = {
        "schema": "source-relative-question-wave-v6-source-packets-v1",
        "gate": "PASS_50_UNIQUE_UNCOVERED_SOURCE_PACKETS; QUESTION_AND_SPLIT_ADMISSION_PENDING",
        "passed": True,
        "selected_packets": len(selected),
        "unique_article_families": len(selected_families),
        "selected_primary_topic_counts": dict(selected_by_topic),
        "eligible_uncovered_families_seen": len(uncovered_by_family),
        "selected_topic_quota": QUOTAS,
        "candidate_selection": "one fresh uncovered family per query; exact answer-unit text contained in accepted source chunk; source file hash pinned; tokenizer placeholder pair <=384",
        "current_train_admitted": 0,
        "current_status": "selected families have exact quarantine witnesses; questions/facts/negative labels and new split revision are not yet created",
        "provider_calls": 0,
        "reviewer": "Codex /root",
        "parent_manifest_sha256": parent_hashes,
        "tokenizer_sha256": TOKENIZER_SHA,
        "limitations": [
            "This source packet is not a question set and is not TRAIN-admitted.",
            "No question/fact/negative labels have been authored or reviewed yet.",
            "Source-relative; does not certify current legal effect.",
            "Inspection has no uncovered eligible families in the pinned coverage inventory; sanctions has no eligible fresh family in the authoring inventory.",
        ],
    }
    summary_path = OUT / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": summary["schema"],
        "parents": parent_hashes,
        "inputs": {
            "source-packets.jsonl": sha(packet_path),
            "summary.json": sha(summary_path),
        },
        "outputs": {
            "source-packets.jsonl": sha(packet_path),
            "summary.json": sha(summary_path),
        },
        "selected": len(selected),
        "provider_calls": 0,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
