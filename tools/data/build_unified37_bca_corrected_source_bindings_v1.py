"""Rebind BCA operative quotes to the corrected source candidate, without promotion."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "data/laws/unified37/v1"
PRIOR = BASE / "relationships/current-bindings-v1/bindings.jsonl"
REVIEW = ROOT / "reports/unified37-train-ready-controller-v1/bca-content-review-v1"
CORR = ROOT / "reports/unified37-train-ready-controller-v1/bca-correction-v1"
REBIND = ROOT / "reports/unified37-train-ready-controller-v1/bca-source-rebind-v1/bindings.jsonl"
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-corrected-source-bindings-v1"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def key_offsets(raw: str):
    omitted = set()
    for pattern in (r"<!--.*?-->", r"\*\*", r"(?m)^#{1,6}(?=\s)", r"\\(?=[.)])",
                    r"\A---\r?\n.*?\r?\n---(?=\r?\n)"):
        for match in re.finditer(pattern, raw, re.S):
            omitted.update(range(match.start(), match.end()))
    chars, offsets = [], []
    quotes = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})
    for i, char in enumerate(raw):
        if i in omitted:
            continue
        char = char.translate(quotes)
        if char.isspace():
            if chars and chars[-1] != " ":
                chars.append(" "); offsets.append(i)
        else:
            chars.append(char); offsets.append(i)
    if chars and chars[-1] == " ":
        chars.pop(); offsets.pop()
    return "".join(chars), offsets


def corrected_review_quote(row):
    text = row["current_candidate_quote"]
    edits = {
        ("ND-236-2026", "Điều5"): [("nỗi", "nối"), ("chỉ tiết", "chi tiết")],
        ("ND-236-2026", "Điều8"): [("cập phép", "cấp phép")],
        ("ND-236-2026", "Điều11/khoản1"): [("lắp rắp", "lắp ráp")],
        ("ND-236-2026", "Điều14"): [("kế từ", "kể từ")],
        ("ND-184-2025", "Điều21/khoản2"): [("ương:", "ương;")],
        ("ND-184-2025", "Điều21/khoản3"): [("Sửa đối,", "Sửa đổi,")],
        ("ND-184-2025", "Điều21/khoản5/điểmb"): [("điểm 1,", "điểm l,")],
    }
    for old, new in edits.get((row["source_doc"], row["source_provision"]), []):
        if text.count(old) != 1:
            raise ValueError(f"expected one review correction {old!r} in {row['edge_id']}")
        text = text.replace(old, new, 1)
    if row["source_doc"] == "ND-184-2025" and row["source_provision"] == "Điều21/khoản2":
        text, n = re.subn(r"(<!--\s*tc_page:\s*35[^>]*-->\r?\n\r?\n)35(\r?\n\r?\n)", r"\1\2", text)
        if n != 1:
            raise ValueError(f"page-header correction not unique: {row['edge_id']}")
    return text


def build():
    review_manifest = json.loads((REVIEW / "manifest.json").read_text(encoding="utf-8"))
    corr_manifest = json.loads((CORR / "manifest.json").read_text(encoding="utf-8"))
    for rel, expected in review_manifest["inputs"].items():
        if sha((ROOT / rel).read_bytes()) != expected:
            raise ValueError(f"review input hash mismatch: {rel}")
    for name, expected in review_manifest["outputs"].items():
        if sha((REVIEW / name).read_bytes()) != expected:
            raise ValueError(f"review output hash mismatch: {name}")
    for name, expected in corr_manifest["outputs"].items():
        if sha((CORR / name).read_bytes()) != expected:
            raise ValueError(f"correction output hash mismatch: {name}")
    inputs = {
        "data/laws/unified37/v1/relationships/current-bindings-v1/bindings.jsonl": sha(PRIOR.read_bytes()),
        "reports/unified37-train-ready-controller-v1/bca-source-rebind-v1/bindings.jsonl": sha(REBIND.read_bytes()),
        "reports/unified37-train-ready-controller-v1/bca-content-review-v1/manifest.json": sha((REVIEW / "manifest.json").read_bytes()),
        "reports/unified37-train-ready-controller-v1/bca-correction-v1/manifest.json": sha((CORR / "manifest.json").read_bytes()),
    }
    prior = {r["edge_id"]: r for r in rows(PRIOR)}
    rebind_rows = {r["edge_id"]: r for r in rows(REBIND)}
    reviews = {r["edge_id"]: r for r in rows(REVIEW / "reviews.jsonl")}
    texts = {doc: (CORR / f"sources/{doc}.md").read_bytes().decode("utf-8")
             for doc in ("ND-184-2025", "ND-236-2026")}
    correction_hashes = {doc: sha((CORR / f"sources/{doc}.md").read_bytes()) for doc in texts}
    output = []
    status_counts = {}
    for edge_id, old in sorted(prior.items()):
        if old["source_doc"] not in texts:
            continue
        doc = old["source_doc"]
        source_key, source_offsets = key_offsets(texts[doc])
        old_quote = old["source_quote"].get("quote") or ""
        needle, _ = key_offsets(old_quote)
        if not needle:
            raise ValueError(f"empty operative source quote {edge_id}")
        positions = []
        cursor = 0
        while (pos := source_key.find(needle, cursor)) >= 0:
            positions.append(pos); cursor = pos + 1
        review = reviews.get(edge_id)
        method = "EXACT_HISTORICAL_QUOTE_IN_CORRECTED_SOURCE"
        if len(positions) != 1 and review:
            updated_quote = key_offsets(corrected_review_quote(review))[0]
            positions = []
            cursor = 0
            while (pos := source_key.find(updated_quote, cursor)) >= 0:
                positions.append(pos); cursor = pos + 1
            needle = updated_quote
            method = "REVIEWED_CORRECTED_SCOPE_REBOUND"
        status = "PASS_UNIQUE_SOURCE_BINDING" if len(positions) == 1 else "BLOCKED_NO_UNIQUE_CORRECTED_SOURCE_BINDING"
        status_counts[status] = status_counts.get(status, 0) + 1
        record = {
            "edge_id": edge_id, "source_doc": doc, "source_provision": old["source_provision"],
            "old_source_quote_sha256": sha(old_quote.encode("utf-8")),
            "corrected_source_sha256": correction_hashes[doc], "status": status,
            "binding_method": method if status.startswith("PASS") else "unresolved",
            "target_document": old.get("target_doc"), "target_provisions": old.get("target_provisions"),
            "target_locator_reverified": False, "relation_closure_complete": False, "train_admitted": False,
        }
        if len(positions) == 1:
            pos = positions[0]
            start = source_offsets[pos]
            end = source_offsets[pos + len(needle) - 1] + 1
            excerpt = texts[doc][start:end]
            page_markers = [(m.start(), int(m.group(1))) for m in re.finditer(r"<!--\s*tc_page:\s*(\d+)[^>]*-->", texts[doc])]
            pages = {p for at, p in page_markers if start <= at < end}
            preceding = [p for at, p in page_markers if at <= start]
            if preceding:
                pages.add(preceding[-1])
            record.update({"corrected_quote": excerpt, "corrected_quote_sha256": sha(excerpt.encode("utf-8")),
                           "character_start": start, "character_end": end,
                           "physical_pages": sorted(pages),
                           "review_record_sha256": sha(json.dumps(review, ensure_ascii=False, sort_keys=True).encode()) if review else None})
        output.append(record)
    summary = {"schema": "unified37-bca-corrected-source-bindings-v1", "as_of": "2026-11-02",
               "reviewer": "Codex /root deterministic corrected-source binder", "provider_calls": 0,
               "records": len(output), "status_counts": status_counts,
               "target_locator_reverified": False, "relation_closure_complete": False, "train_admitted": 0,
               "limitations": ["Source side only; target editions and reverse closure remain unverified.",
                               "Historical source quotes are preserved by hash; corrected quotes belong only to the pinned candidate revision."]}
    return {"inputs.json": (json.dumps({"inputs": inputs}, ensure_ascii=False, indent=2)+"\n").encode(),
            "bindings.jsonl": ("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in output)).encode(),
            "summary.json": (json.dumps(summary, ensure_ascii=False, indent=2)+"\n").encode()}


def main():
    if OUT.exists():
        raise SystemExit("REFUSE_OVERWRITE_CREATE_NEW_REVISION")
    outputs = build()
    OUT.mkdir(parents=True)
    for name, data in outputs.items():
        (OUT / name).write_bytes(data)
    manifest = {"schema": "unified37-bca-corrected-source-bindings-manifest-v1",
                "outputs": {name: sha(data) for name, data in outputs.items()},
                "builder_sha256": sha(Path(__file__).read_bytes())}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="")
    print(json.dumps(json.loads(outputs["summary.json"].decode()), ensure_ascii=False))


if __name__ == "__main__":
    main()
