"""Create a source-only derivative for BCA quotes differing in Markdown/quote style."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "data/laws/unified37/v1"
PRIOR = BUNDLE / "relationships/current-bindings-v1"
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-source-rebind-v1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def key_offsets(raw):
    omitted = set()
    patterns = [r"<!--.*?-->", r"\*\*", r"(?m)^#{1,6}(?=\s)", r"\\(?=[.)])"]
    if raw.startswith("---"):
        patterns.append(r"\A---\r?\n.*?\r?\n---(?=\r?\n)")
    for pattern in patterns:
        for match in re.finditer(pattern, raw, re.S):
            omitted.update(range(match.start(), match.end()))
    chars, offsets = [], []
    quotes = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})
    for index, char in enumerate(raw):
        if index in omitted:
            continue
        char = char.translate(quotes)
        if char.isspace():
            if chars and chars[-1] != " ":
                chars.append(" "); offsets.append(index)
        else:
            chars.append(char); offsets.append(index)
    if chars and chars[-1] == " ":
        chars.pop(); offsets.pop()
    return "".join(chars), offsets


def main():
    assert not OUT.exists(), "create a new revision rather than overwrite"
    manifest = json.loads((PRIOR / "manifest.json").read_text(encoding="utf-8"))
    inputs = {}
    for entry in manifest["files"]:
        path = PRIOR / entry["path"]
        assert sha(path.read_bytes()) == entry["sha256"]
        inputs[path.relative_to(ROOT).as_posix()] = entry["sha256"]
    sources = [json.loads(line) for line in (BUNDLE / "sources.jsonl").read_text(encoding="utf-8").splitlines()]
    selected = []
    for row in sources:
        if row["instrument_id"] not in ("ND-236-2026", "ND-184-2025"):
            continue
        path = BUNDLE / row["markdown_path"]
        data = path.read_bytes()
        assert sha(data) == row["markdown_sha256"]
        inputs[path.relative_to(ROOT).as_posix()] = sha(data)
        raw = data.decode("utf-8")
        key, offsets = key_offsets(raw)
        selected.append((row, raw, key, offsets))
    prior_rows = [json.loads(line) for line in (PRIOR / "bindings.jsonl").read_text(encoding="utf-8").splitlines()]
    results = []
    for row in prior_rows:
        if row["source_doc"] not in ("ND-236-2026", "ND-184-2025"):
            continue
        result = {"edge_id": row["edge_id"], "source_doc": row["source_doc"], "source_provision": row["source_provision"],
                  "prior_source_status": row["source_quote"]["status"], "prior_row_sha256": sha(json.dumps(row, ensure_ascii=False, sort_keys=True).encode()),
                  "status": "UNCHANGED_PRIOR_BINDING", "matches": [], "closure_complete": False, "train_admitted": False}
        if row["source_quote"]["status"] == "QUOTE_NOT_FOUND_CURRENT_MARKDOWN":
            needle, _ = key_offsets(row["source_quote"]["quote"] or "")
            for source, raw, haystack, offsets in selected:
                if source["instrument_id"] != row["source_doc"] or not needle:
                    continue
                cursor = 0
                while (pos := haystack.find(needle, cursor)) >= 0:
                    start, end = offsets[pos], offsets[pos + len(needle) - 1] + 1
                    excerpt = raw[start:end]
                    assert key_offsets(excerpt)[0] == needle
                    markers = [(m.end(), int(m.group(1))) for m in re.finditer(r"<!--\s*tc_page:\s*(\d+)[^>]*-->", raw)]
                    pages = {number for at, number in markers if start < at < end}
                    previous = [number for at, number in markers if at <= start]
                    if previous:
                        pages.add(previous[-1])
                    result["matches"].append({"source_id": source["source_id"], "source_sha256": source["markdown_sha256"],
                        "markdown_path": source["markdown_path"], "character_start": start, "character_end": end,
                        "raw_excerpt": excerpt, "raw_excerpt_sha256": sha(excerpt.encode()), "physical_pages": sorted(pages),
                        "normalization": "whitespace, Markdown emphasis/headings/escaped list punctuation, typographic quote glyphs only"})
                    cursor = pos + 1
            result["status"] = "PASS_UNIQUE_FORMAT_ONLY_SOURCE_BINDING" if len(result["matches"]) == 1 else "BLOCKED_NO_FORMAT_ONLY_MATCH" if not result["matches"] else "BLOCKED_AMBIGUOUS_MATCH"
        results.append(result)
    summary = {"records": len(results), "status_counts": dict(Counter(r["status"] for r in results)),
               "provider_calls": 0, "reviewer": "Codex /root deterministic format-only rebind", "closure_complete": False,
               "target_locator_reverified": False, "train_admitted": 0, "inputs": inputs}
    OUT.mkdir(parents=True)
    (OUT / "bindings.jsonl").write_bytes("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in results).encode())
    (OUT / "summary.json").write_bytes((json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode())
    outputs = {path.name: sha(path.read_bytes()) for path in OUT.iterdir() if path.is_file()}
    (OUT / "manifest.json").write_bytes((json.dumps({"inputs": inputs, "outputs": outputs, "builder_sha256": sha(Path(__file__).read_bytes())}, indent=2) + "\n").encode())
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}))


if __name__ == "__main__":
    main()
