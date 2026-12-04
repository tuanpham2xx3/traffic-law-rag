"""Target-blind context rendering and standalone table rows from pinned sources.

All documents receive the same heading-prefix rule; all Markdown tables receive
the same row/header/unit rule. No evaluation query or fact is an input.
"""
import copy
import hashlib
import json
import re
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.train432_readiness_artifacts import snapshot, jsonl, encode
from traffic_corpus.chunking.parser import parse_markdown_file, body_blocks_with_pages

FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "08-context-corpus-v3"
OLD = ROOT / "reports/train432-pretrain-v3/05-independent-eval-corpus-v2/chunks.jsonl"
REGISTRY = ROOT / "reports/missing12-source-revision-bundle-v2/source-files.jsonl"


def render_table(header: str, separator: str, row: str, title: str, unit: str) -> str:
    return "\n".join(x for x in (title, unit, header, separator, row) if x)


def main() -> None:
    if OUT.exists():
        raise FileExistsError(OUT)
    chunks = load_jsonl(OLD)
    output = []
    for chunk in chunks:
        row = copy.deepcopy(chunk)
        prefix = "\n".join(h for h in row.get("heading_chain", []) if h.strip() and h.strip() not in row["text"])
        row["text"] = (prefix + "\n" + row["text"]).strip()
        row["enriched_text"] = row["text"]
        row["chunk_id"] = "context-v3::" + row["chunk_id"]
        row["rendering"] = "generic source heading chain plus original chunk"
        output.append(row)
    added = 0
    source_inputs = []
    for source in load_jsonl(REGISTRY):
        path = Path(source["markdown_path"])
        if not path.is_absolute():
            path = ROOT / "data/laws/unified37/v1" / path
        source_inputs.append(path)
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != source["markdown_sha256"]:
            raise ValueError(f"source_changed:{path}")
        parsed = parse_markdown_file(path)
        blocks = body_blocks_with_pages(parsed.body)
        title, unit, appendix = "", "", None
        template = next(c for c in chunks if c["source_id"] == source["source_id"])
        for block in blocks:
            lines = block.text.splitlines()
            for line in lines:
                clean = line.strip()
                if re.match(r"^#{1,6}\s", clean):
                    title = clean.lstrip("# ")
                    unit = ""
                    appendix = title if re.match(r"Phụ lục\b", title, re.I) else None
                if re.match(r"Đơn vị tính\s*:", clean, re.I):
                    unit = clean
            start = next((i for i in range(len(lines)-1) if lines[i].lstrip().startswith("|") and re.match(r"^\s*\|[\s:|\-]+\|\s*$", lines[i+1])), None)
            if start is None:
                continue
            header, separator = lines[start], lines[start+1]
            for index, line in enumerate(lines[start+2:], start+2):
                if not line.lstrip().startswith("|"):
                    break
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                row = copy.deepcopy(template)
                row["chunk_id"] = f"context-v3-table::{source['source_id']}::{added:05d}"
                row["article_path"] = {key: None for key in template["article_path"]}
                row["article_path"].update(appendix=appendix, table=title or "Markdown table")
                row["heading_chain"] = [title] if title else []
                row["text"] = render_table(header, separator, line, title, unit)
                row["enriched_text"] = row["text"]
                row["page_start"], row["page_end"] = block.page_start, block.page_end
                row["rendering"] = "generic full-row with exact column headers, nearest source heading and unit"
                row["source_row_cells"] = cells
                output.append(row)
                added += 1
    status = {"gate": "CONTEXT_CORPUS_BUILT_REVIEW_PENDING", "source_files": 37, "original_chunks": len(chunks), "context_chunks": len(output), "table_rows": added, "evaluation_inputs_used": 0, "model_training_authorized": False}
    snapshot(OUT, {"chunks.jsonl": jsonl(output), "summary.json": encode(status)}, [OLD, REGISTRY, *source_inputs, Path(__file__)])
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
