"""Build an immutable, page-evidenced BCA OCR correction derivative."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "data/laws/unified37/v1/sources.jsonl"
REVIEW = ROOT / "reports/unified37-train-ready-controller-v1/bca-content-review-v1"
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-correction-v1"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


EDITS = {
    ("ND-236-2026", "Điều5"): [("nỗi", "nối"), ("chỉ tiết", "chi tiết")],
    ("ND-236-2026", "Điều8"): [("cập phép", "cấp phép")],
    ("ND-236-2026", "Điều11/khoản1"): [("lắp rắp", "lắp ráp")],
    ("ND-236-2026", "Điều14"): [("kế từ", "kể từ")],
    ("ND-184-2025", "Điều21/khoản2"): [("ương:", "ương;")],
    ("ND-184-2025", "Điều21/khoản3"): [("Sửa đối,", "Sửa đổi,")],
    ("ND-184-2025", "Điều21/khoản5/điểmb"): [("điểm 1,", "điểm l,")],
}


def build():
    review_manifest = json.loads((REVIEW / "manifest.json").read_text(encoding="utf-8"))
    input_pins = review_manifest["inputs"]
    for rel, expected in input_pins.items():
        path = ROOT / rel
        if not path.is_file() or sha(path.read_bytes()) != expected:
            raise ValueError(f"review input hash mismatch: {rel}")
    for name, expected in review_manifest["outputs"].items():
        path = REVIEW / name
        if not path.is_file() or sha(path.read_bytes()) != expected:
            raise ValueError(f"review output hash mismatch: {name}")

    review_rows = rows(REVIEW / "reviews.jsonl")
    scopes = {}
    for row in review_rows:
        if row["classification"] not in ("substantive_difference", "structural_scope_mismatch"):
            continue
        key = (row["source_doc"], row["source_provision"], row["candidate_character_start"], row["candidate_character_end"])
        scopes.setdefault(key, row)

    source_rows = {row["instrument_id"]: row for row in rows(SOURCES)
                   if row["instrument_id"] in ("ND-184-2025", "ND-236-2026")}
    texts = {}
    source_hashes = {}
    for instrument, row in source_rows.items():
        path = ROOT / "data/laws/unified37/v1" / row["markdown_path"]
        data = path.read_bytes()
        if sha(data) != row["markdown_sha256"]:
            raise ValueError(f"selected Markdown source hash mismatch: {instrument}")
        texts[instrument] = data.decode("utf-8")
        source_hashes[instrument] = sha(data)

    change_rows = []
    by_doc = {}
    required = set(EDITS)
    found = set()
    for (instrument, provision, start, end), review in sorted(scopes.items()):
        key = (instrument, provision)
        if key not in EDITS and key != ("ND-184-2025", "Điều21/khoản2"):
            continue
        if key in EDITS:
            found.add(key)
        raw = texts[instrument]
        before = raw[start:end]
        if before != review["current_candidate_quote"] or sha(before.encode("utf-8")) != review["current_candidate_sha256"]:
            raise ValueError(f"reviewed source offsets no longer match: {key}")
        revised = before
        edits = []
        for old, new in EDITS.get(key, []):
            count = revised.count(old)
            if count != 1:
                raise ValueError(f"expected one exact correction {old!r} in {key}; found {count}")
            revised = revised.replace(old, new, 1)
            edits.append({"operation": "exact_replace", "before": old, "after": new, "occurrences": 1})
        if key == ("ND-184-2025", "Điều21/khoản2"):
            revised, count = re.subn(r"(<!--\s*tc_page:\s*35[^>]*-->\r?\n\r?\n)35(\r?\n\r?\n)", r"\1\2", revised)
            if count != 1:
                raise ValueError(f"expected one page-header 35 intrusion in {key}; found {count}")
            edits.append({"operation": "remove_standalone_repeated_page_header", "page": 35, "occurrences": 1})
        if not edits:
            continue
        visual = review["visual_evidence"]
        if not visual:
            raise ValueError(f"no visual evidence attached for {key}")
        for witness in visual:
            image = ROOT / witness["image_path"]
            pdf = ROOT / witness["pdf_path"]
            if sha(image.read_bytes()) != witness["image_sha256"] or sha(pdf.read_bytes()) != witness["pdf_sha256"]:
                raise ValueError(f"visual/PDF witness hash mismatch: {key}")
        by_doc.setdefault(instrument, []).append((start, end, revised))
        change_rows.append({
            "source_doc": instrument, "source_provision": provision,
            "source_path": row["markdown_path"], "source_sha256": row["markdown_sha256"],
            "source_character_start": start, "source_character_end": end,
            "before_sha256": sha(before.encode("utf-8")), "after_sha256": sha(revised.encode("utf-8")),
            "physical_pages": review["physical_pages_from_selected_markdown"],
            "visual_evidence": visual, "changes": edits,
            "review_classification": review["classification"],
            "reviewer": "Codex /root; source visual evidence originally reviewed by /root/bca_remaining_review",
            "candidate_only": True, "current_legal_validity_certified": False, "train_admitted": False,
        })
    if required != found:
        raise ValueError(f"expected correction scopes missing: {required - found}")

    revised_files = {}
    for instrument, original in texts.items():
        revised = original
        for start, end, replacement in sorted(by_doc.get(instrument, []), reverse=True):
            revised = revised[:start] + replacement + revised[end:]
        revised_files[instrument] = revised.encode("utf-8")
    summary = {
        "schema": "unified37-bca-correction-v1", "as_of": "2026-11-02",
        "reviewer": "Codex /root", "provider_calls": 0,
        "source_documents": len(revised_files), "exact_scopes_corrected": len(change_rows),
        "exact_edits": sum(len(row["changes"]) for row in change_rows),
        "input_sources_unchanged": True, "current_legal_validity_certified": False,
        "relation_closure_complete": False, "train_admitted": 0,
        "limitation": "New candidate source revision only; does not promote source approval, current-law status, relation closure, split, or TRAIN eligibility.",
    }
    outputs = {"input_manifest.json": json.dumps({"inputs": input_pins, "selected_source_hashes": source_hashes}, ensure_ascii=False, indent=2).encode()+b"\n",
              "changes.jsonl": ("".join(json.dumps(row, ensure_ascii=False)+"\n" for row in change_rows)).encode("utf-8"),
              "summary.json": (json.dumps(summary, ensure_ascii=False, indent=2)+"\n").encode("utf-8")}
    for instrument, data in revised_files.items():
        outputs[f"sources/{instrument}.md"] = data
    return outputs


def main():
    if OUT.exists():
        raise SystemExit("REFUSE_OVERWRITE_CREATE_NEW_REVISION")
    outputs = build()
    OUT.mkdir(parents=True)
    for name, data in outputs.items():
        path = OUT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    manifest = {"schema": "unified37-bca-correction-manifest-v1",
                "outputs": {name: sha(data) for name, data in outputs.items()},
                "builder_sha256": sha(Path(__file__).read_bytes())}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="")
    print(json.dumps({k:v for k,v in json.loads(outputs["summary.json"].decode()).items() if k not in ("limitation",)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
