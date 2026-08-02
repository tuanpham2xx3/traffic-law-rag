from pathlib import Path
import json, re, collections

ROOT = Path(".")
OUT = Path("data/laws/eval/rf11_setup_inventory")
OUT.mkdir(parents=True, exist_ok=True)

patterns = [
    "*chunk*.jsonl", "*chunks*.jsonl",
    "*validity*.json", "*validity*.jsonl", "*validity*.yaml", "*validity*.yml",
    "*metadata*.json", "*metadata*.jsonl", "*metadata*.yaml", "*metadata*.yml",
    "*location*.json", "*location*.jsonl",
    "*graphiti*", "*answer_benchmark_report.json", "*retrieval_benchmark_report.json"
]
ignore_parts = {".git", ".venv", "venv", "__pycache__", "node_modules", ".mypy_cache", ".pytest_cache", "rf11_setup_inventory"}

def ignored(p: Path):
    return any(part in ignore_parts for part in p.parts)

found = []
for pat in patterns:
    for p in ROOT.rglob(pat):
        if ignored(p) or not p.is_file():
            continue
        try:
            size = p.stat().st_size
        except OSError:
            size = None
        found.append({"path": str(p).replace("\\", "/"), "size": size})
found = sorted({x["path"]: x for x in found}.values(), key=lambda x: x["path"])
(OUT / "candidate_data_files.json").write_text(json.dumps(found, ensure_ascii=False, indent=2), encoding="utf-8")

jsonl_files = [Path(x["path"]) for x in found if x["path"].endswith(".jsonl")]
schema_reports = []
interesting_keys = {"chunk_id", "id", "doc_id", "text", "content", "legal_path", "article", "clause", "point", "parent_id", "children_ids", "sibling_ids", "effective_from", "effective_to", "validity", "expected_citations", "retrieved_citations", "expected_required_facts"}
for p in jsonl_files[:200]:
    field_counter = collections.Counter()
    samples = []
    try:
        with p.open("r", encoding="utf-8") as f:
            for i, line in enumerate(f):
                if i >= 50:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if isinstance(obj, dict):
                    field_counter.update(obj.keys())
                    if len(samples) < 3:
                        samples.append({k: obj.get(k) for k in obj.keys() if k in interesting_keys})
    except Exception as e:
        schema_reports.append({"path": str(p).replace("\\", "/"), "error": repr(e)})
        continue
    if field_counter:
        schema_reports.append({"path": str(p).replace("\\", "/"), "top_fields": field_counter.most_common(80), "has_interesting_fields": sorted([k for k in field_counter if k in interesting_keys]), "samples": samples})
(OUT / "jsonl_schema_probe.json").write_text(json.dumps(schema_reports, ensure_ascii=False, indent=2), encoding="utf-8")

id_pattern = re.compile(r"(ND|TT|QH|NQ|CP|LUAT|LAW)[-_A-Za-z0-9]*::dieu[_\-]?\d+", re.IGNORECASE)
hits = []
for p in list(ROOT.rglob("*.jsonl"))[:1000] + list(ROOT.rglob("*.json"))[:1000]:
    if ignored(p) or not p.is_file():
        continue
    try:
        text = p.read_text(encoding="utf-8", errors="ignore")[:500000]
    except Exception:
        continue
    m = id_pattern.search(text)
    if m:
        hits.append({"path": str(p).replace("\\", "/"), "sample_match": m.group(0)})
(OUT / "legal_chunk_id_locations.json").write_text(json.dumps(hits, ensure_ascii=False, indent=2), encoding="utf-8")
print("RF11 setup inventory written to:", OUT)
print("Candidate files:", len(found))
print("JSONL schema probes:", len(schema_reports))
print("Legal chunk id locations:", len(hits))
