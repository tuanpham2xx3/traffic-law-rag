"""Audit BCA target-side quote bindings against pinned local target editions."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "data/laws/unified37/v1"
PRIOR = BASE / "relationships/current-bindings-v1/bindings.jsonl"
SOURCES = BASE / "sources.jsonl"
SOURCE_BINDINGS = ROOT / "reports/unified37-train-ready-controller-v1/bca-corrected-source-bindings-v1/bindings.jsonl"
CORR = ROOT / "reports/unified37-train-ready-controller-v1/bca-correction-v1/sources"
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-target-quote-audit-v2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def normalize(raw):
    raw = re.sub(r"<!--.*?-->", " ", raw, flags=re.S)
    raw = re.sub(r"\*\*|^#{1,6}(?=\s)|\\(?=[.)])", "", raw, flags=re.M)
    raw = re.sub(r"\A---\r?\n.*?\r?\n---(?=\r?\n)", "", raw, flags=re.S)
    raw = raw.translate(str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"}))
    return " ".join(raw.split())


def build():
    prior_manifest = json.loads((BASE / "relationships/current-bindings-v1/manifest.json").read_text(encoding="utf-8"))
    source_bind_manifest = json.loads((ROOT / "reports/unified37-train-ready-controller-v1/bca-corrected-source-bindings-v1/manifest.json").read_text(encoding="utf-8"))
    inputs = {
        "data/laws/unified37/v1/relationships/current-bindings-v1/manifest.json": sha((BASE / "relationships/current-bindings-v1/manifest.json").read_bytes()),
        "reports/unified37-train-ready-controller-v1/bca-corrected-source-bindings-v1/manifest.json": sha((ROOT / "reports/unified37-train-ready-controller-v1/bca-corrected-source-bindings-v1/manifest.json").read_bytes()),
        "data/laws/unified37/v1/sources.jsonl": sha((BASE / "sources.jsonl").read_bytes()),
    }
    for item in prior_manifest["files"]:
        name, expected = item["path"], item["sha256"]
        path = BASE / "relationships/current-bindings-v1" / name
        if sha(path.read_bytes()) != expected:
            raise ValueError(f"prior target binding input mismatch: {name}")
        inputs[path.relative_to(ROOT).as_posix()] = expected
    for name, expected in source_bind_manifest["outputs"].items():
        path = ROOT / "reports/unified37-train-ready-controller-v1/bca-corrected-source-bindings-v1" / name
        if sha(path.read_bytes()) != expected:
            raise ValueError(f"source binding input mismatch: {name}")
        inputs[path.relative_to(ROOT).as_posix()] = expected
    source_rows = {r["instrument_id"]: r for r in rows(SOURCES)}
    target_texts = {}
    target_hashes = {}
    for doc in ("ND-151-2024", "ND-184-2025"):
        row = source_rows[doc]
        path = CORR / f"{doc}.md" if doc == "ND-184-2025" else BASE / row["markdown_path"]
        data = path.read_bytes()
        expected = sha(data) if doc == "ND-184-2025" else row["markdown_sha256"]
        if doc == "ND-151-2024" and expected != row["markdown_sha256"]:
            raise ValueError("ND151 source markdown pin mismatch")
        target_texts[doc] = data.decode("utf-8")
        target_hashes[doc] = expected
        inputs[path.relative_to(ROOT).as_posix()] = expected

    prior = {r["edge_id"]: r for r in rows(PRIOR)}
    source_binding_rows = {r["edge_id"]: r for r in rows(SOURCE_BINDINGS)}
    result = []
    for edge_id, source_row in sorted(source_binding_rows.items()):
        old = prior[edge_id]
        target_doc = old.get("target_doc")
        provision = old.get("target_provisions")
        quote_obj = old.get("target_quote") or {}
        quote = quote_obj.get("quote") or ""
        record = {"edge_id": edge_id, "source_doc": old["source_doc"], "source_provision": old["source_provision"],
                  "operation": old.get("operation"), "target_doc": target_doc, "target_provisions": provision,
                  "historical_target_quote_sha256": sha(quote.encode("utf-8")) if quote else None,
                  "target_source_sha256": target_hashes.get(target_doc),
                  "target_edition_scope": "pinned_selected_original_or_corrected_candidate_only",
                  "target_locator_reverified": False, "relation_closure_complete": False, "train_admitted": False}
        if target_doc not in target_texts:
            record.update(status="BLOCKED_EXTERNAL_TARGET_SOURCE_NOT_IN_SELECTED37", target_quote_status=quote_obj.get("status"))
        elif not quote:
            if old.get("operation") == "adds":
                status = "ADDED_TARGET_PAYLOAD_AND_ABSENCE_PROOF_REQUIRED"
            elif any(str(x).startswith("Phụ lục") for x in (provision or [])) and old.get("operation") == "replaces":
                status = "REPLACED_APPENDIX_TARGET_PAYLOAD_BINDING_REQUIRED"
            else:
                status = "BLOCKED_NO_HISTORICAL_TARGET_QUOTE"
            record.update(status=status, target_quote_status=quote_obj.get("status"))
        else:
            text = target_texts[target_doc]
            key = normalize(quote)
            hay = normalize(text)
            count = hay.count(key) if key else 0
            if count == 1:
                record.update(status="PASS_UNIQUE_TARGET_QUOTE_TEXT", target_quote=quote,
                              target_quote_exact_hash=sha(quote.encode("utf-8")),
                              target_quote_status=quote_obj.get("status"),
                              target_locator_reverified=False)
            else:
                if old.get("operation") == "adds":
                    status = "ADDED_TARGET_ABSENCE_AND_PAYLOAD_PROOF_REQUIRED"
                else:
                    status = "BLOCKED_TARGET_QUOTE_NOT_UNIQUE_IN_PINNED_TEXT"
                record.update(status=status, target_quote_status=quote_obj.get("status"),
                              normalized_occurrence_count=count)
        result.append(record)
    counts = Counter(r["status"] for r in result)
    summary = {"schema": "unified37-bca-target-quote-audit-v2", "as_of": "2026-11-02",
               "reviewer": "Codex /root deterministic target quote audit", "provider_calls": 0,
               "records": len(result), "status_counts": dict(counts),
               "source_side_bindings": 102, "target_locator_reverified": False,
               "relation_closure_complete": False, "train_admitted": 0,
               "supersedes": "bca-target-quote-audit-v1; v1 incorrectly called four replaced appendices additions",
               "limitations": ["Exact phrase in a selected target text is not a verified provision locator or as-amended edition.",
                               "Added provisions need full-parent absence and source payload proof; replaced appendices need exact payload binding; external ND135 targets remain blocked."]}
    return {"inputs.json": (json.dumps({"inputs": inputs}, ensure_ascii=False, indent=2)+"\n").encode(),
            "target-bindings.jsonl": ("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in result)).encode(),
            "summary.json": (json.dumps(summary, ensure_ascii=False, indent=2)+"\n").encode()}


def main():
    if OUT.exists():
        raise SystemExit("REFUSE_OVERWRITE_CREATE_NEW_REVISION")
    outputs = build()
    OUT.mkdir(parents=True)
    for name, data in outputs.items(): (OUT / name).write_bytes(data)
    manifest = {"schema": "unified37-bca-target-quote-audit-manifest-v2", "outputs": {n: sha(d) for n,d in outputs.items()}, "builder_sha256": sha(Path(__file__).read_bytes())}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="")
    print(json.dumps(json.loads(outputs["summary.json"].decode()), ensure_ascii=False))


if __name__ == "__main__": main()
