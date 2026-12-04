"""Build replacement source packets for out-of-domain wave-v6 selections."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer
from tools.data.build_source_relative_question_wave_v6_50 import (
    H, OUT as PARENT, ROOT, TOKENIZER, TOKENIZER_SHA, canonical_chunk_family,
    canonical_unit_family, jsonl, norm_space, sha, sha_bytes,
)

OUT = H / "source-relative-question-wave-v6-replacements-v2"
QUOTAS = {
    "fees_finance": 1,
    "other_normative": 2,
    "procedures_documents": 1,
    "state_management": 5,
    "validity_amendment": 8,
}
EXCLUDED_DOCS = {"ND-67-2023", "ND-184-2025"}
REPLACES = {
    "fees_finance": ["wave6-001"],
    "other_normative": ["wave6-018", "wave6-019"],
    "procedures_documents": ["wave6-025"],
    "state_management": ["wave6-027", "wave6-030", "wave6-031", "wave6-032", "wave6-035"],
    "validity_amendment": ["wave6-039", "wave6-040", "wave6-041", "wave6-042", "wave6-044", "wave6-046", "wave6-048", "wave6-050"],
}


def build() -> dict[str, Any]:
    if OUT.exists():
        raise FileExistsError(OUT)
    parent_manifest = PARENT / "manifest.json"
    parent = json.loads(parent_manifest.read_text(encoding="utf-8"))
    for name, expected in parent.get("outputs", {}).items():
        path = PARENT / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"parent_packet_manifest_mismatch:{name}")
    if sha(TOKENIZER) != TOKENIZER_SHA:
        raise ValueError("tokenizer_hash_mismatch")
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")

    selected = jsonl(PARENT / "source-packets.jsonl")
    excluded_families = {x["canonical_family"] for x in selected}
    eligibility = {x["canonical_family"]: x for x in jsonl(ROOT / H / "source-relative-authoring-eligibility-v2" / "eligible-authoring-families.jsonl")}
    uncovered = {canonical_unit_family(x): x for x in jsonl(ROOT / H / "source-relative-question-train232-proposition-coverage-v1" / "uncovered-article-families.jsonl")}
    units = defaultdict(list)
    for unit in jsonl(ROOT / H / "coverage-inventory-v2" / "answer-units.jsonl"):
        units[canonical_unit_family(unit)].append(unit)
    chunks = defaultdict(list)
    for chunk in jsonl(ROOT / H / "train-chunk-revision-v2" / "chunks.jsonl"):
        family = canonical_chunk_family(chunk)
        if family:
            chunks[family].append(chunk)
    split_rows = json.loads((ROOT / H / "source-relative-question-next50-followon-train-admission-v2" / "split-decisions.json").read_text(encoding="utf-8"))
    split_by_family = defaultdict(list)
    for row in split_rows:
        split_by_family[row.get("canonical_family")].append(row)
    components = json.loads((ROOT / H / "source-relative-question-next50-followon-train-admission-v2" / "family-component-registry.json").read_text(encoding="utf-8"))
    component_by_family = {family: row for row in components for family in row.get("families", [])}

    options: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for family, article in uncovered.items():
        eligibility_row = eligibility.get(family)
        if not eligibility_row or family in excluded_families or eligibility_row.get("doc_id") in EXCLUDED_DOCS:
            continue
        component = component_by_family.get(family)
        if not component or component.get("split") != "quarantine" or component.get("train_admitted") is not False:
            continue
        witnesses = [r for r in split_by_family.get(family, []) if r.get("split") == "quarantine" and r.get("train_admitted") is False]
        if not witnesses:
            continue
        for unit in units.get(family, []):
            topic = unit.get("topic")
            if topic != article.get("primary_topic") or topic not in QUOTAS:
                continue
            unit_text = norm_space(unit.get("text", ""))
            if len(unit_text) < 100:
                continue
            # The user's corpus rule excludes blank appendix/form templates
            # from normative question coverage even when inventory labels a
            # form as a useful unit.
            if any(marker in unit_text for marker in ("Mẫu số", "Mẫu số:", "□", "[Cần điền thông tin]", "........")):
                continue
            candidates = []
            for chunk in chunks.get(family, []):
                path = chunk.get("source_md") or ""
                if (chunk.get("article_path") or {}).get("table") or (chunk.get("article_path") or {}).get("appendix"):
                    continue
                text = norm_space(chunk.get("text", ""))
                if not unit_text or unit_text not in text:
                    continue
                if len(tokenizer.encode("Theo quy định pháp luật giao thông, " + chunk["text"]).ids) > 384:
                    continue
                source_path = ROOT / path
                accepted_hashes = {x.get("sha256") for x in eligibility_row.get("accepted_source_files", []) if Path(x.get("path", "")).name == source_path.name}
                if not source_path.is_file() or sha(source_path) not in accepted_hashes:
                    continue
                candidates.append(chunk)
            if candidates:
                chunk = min(candidates, key=lambda x: (len(x.get("text", "")), x["chunk_id"]))
                options[topic][family].append({"unit": unit, "chunk": chunk, "eligibility": eligibility_row, "component": component, "witnesses": witnesses})

    rows = []
    for topic, replaces in REPLACES.items():
        family_options = []
        for family, candidates in options[topic].items():
            if family in excluded_families:
                continue
            if topic == "fees_finance" and family != "TT-155-2025-BTC::dieu_3":
                continue
            choice = max(candidates, key=lambda x: (min(int(x["unit"].get("complexity_score", 0)), 3), min(len(norm_space(x["unit"].get("text", ""))), 900), x["unit"]["unit_id"]))
            rank = (abs(min(int(choice["unit"].get("complexity_score", 0)), 3)-2), abs(len(norm_space(choice["unit"].get("text", "")))-420), hashlib.sha256(family.encode()).hexdigest())
            family_options.append((rank, family, choice))
        family_options.sort(key=lambda x: x[0])
        if len(family_options) < len(replaces):
            raise ValueError(f"insufficient_replacements:{topic}:{len(family_options)}<{len(replaces)}")
        for (rank, family, choice), replaced_id in zip(family_options, replaces, strict=False):
            chunk = choice["chunk"]
            rows.append({
                "id": f"wave6-r{len(rows)+1:03d}",
                "replaces": replaced_id,
                "canonical_family": family,
                "relation_component": choice["component"]["component_id"],
                "primary_topic": topic,
                "unit_id": choice["unit"]["unit_id"],
                "unit_text": choice["unit"]["text"],
                "unit_complexity_score": choice["unit"].get("complexity_score"),
                "unit_complexity_flags": choice["unit"].get("complexity_flags", []),
                "source_status": "accepted_source_exact_hash; currently_quarantined_pending_new_split_revision",
                "current_split": "quarantine",
                "train_admitted": False,
                "exact_split_witness_rows": choice["witnesses"],
                "source": {
                    "chunk_id": chunk["chunk_id"], "passage": chunk["text"],
                    "passage_sha256": sha_bytes(chunk["text"].encode("utf-8")),
                    "source_revision_sha256": chunk.get("source_revision_sha256"),
                    "source_edition": chunk.get("source_edition"), "source_md": chunk.get("source_md"),
                    "page_start": chunk.get("page_start"), "page_end": chunk.get("page_end"),
                    "article_path": chunk.get("article_path"),
                },
                "draft_question": None, "required_facts": [], "review_status": "SOURCE_PACKET_ONLY_NOT_QUESTION_OR_TRAIN_ADMITTED",
            })
    if len(rows) != 17 or len({r["canonical_family"] for r in rows}) != 17 or len({r["replaces"] for r in rows}) != 17:
        raise ValueError("replacement_identity_gate_failed")
    OUT.mkdir(parents=True)
    packet = OUT / "replacement-packets.jsonl"
    packet.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True)+"\n" for r in rows), encoding="utf-8")
    summary = {
        "schema": "source-relative-question-wave-v6-replacement-packets-v1",
        "gate": "PASS_17_UNIQUE_REPLACEMENT_SOURCE_PACKETS; QUESTION_AND_SPLIT_ADMISSION_PENDING",
        "selected": 17,
        "topic_counts": dict(Counter(r["primary_topic"] for r in rows)),
        "replacements": {r["replaces"]: r["id"] for r in rows},
        "excluded_documents": sorted(EXCLUDED_DOCS),
        "current_train_admitted": 0,
        "provider_calls": 0,
        "reviewer": "Codex /root",
        "source_packets_manifest_sha256": sha(parent_manifest),
        "limitations": ["Source packet only, not a question or TRAIN admission.", "Replacement must pass exact scope and evidence review."]
    }
    summary_path=OUT/"summary.json"
    summary_path.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    manifest={"schema":summary["schema"],"inputs":{"replacement-packets.jsonl":sha(packet),"summary.json":sha(summary_path)},"outputs":{"replacement-packets.jsonl":sha(packet),"summary.json":sha(summary_path)},"provider_calls":0}
    (OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
