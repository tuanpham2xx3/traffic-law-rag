"""Read-only checks for the independent BCA content-review derivative."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/"reports/unified37-train-ready-controller-v1/bca-content-review-v1"


def sha(data): return hashlib.sha256(data).hexdigest()
def read(path): return json.loads(path.read_text(encoding="utf-8"))
def rows(path): return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    manifest=read(HERE/"manifest.json")
    for rel,expected in manifest["inputs"].items():
        assert sha((ROOT/rel).read_bytes())==expected,rel
    for rel,expected in manifest["outputs"].items():
        assert sha((HERE/rel).read_bytes())==expected,rel
    queue=rows(ROOT/"reports/unified37-train-ready-controller-v1/bca-source-rebind-v1/bindings.jsonl")
    expected_ids={r["edge_id"] for r in queue if r["status"]=="BLOCKED_NO_FORMAT_ONLY_MATCH"}
    reviews=rows(HERE/"reviews.jsonl")
    assert len(reviews)==30 and len({r["edge_id"] for r in reviews})==30
    assert {r["edge_id"] for r in reviews}==expected_ids
    for row in reviews:
        source=(ROOT/row["source_path"]).read_bytes()
        assert sha(source)==row["source_sha256"]
        text=source.decode("utf-8")
        a,b=row["candidate_character_start"],row["candidate_character_end"]
        assert text[a:b]==row["current_candidate_quote"]
        assert sha(text[a:b].encode())==row["current_candidate_sha256"]
        assert text.count(row["current_candidate_quote"])==1
        c,d=row["article_character_start"],row["article_character_end"]
        assert c<=a<b<=d
        assert text[c:d]==row["article_context"]
        assert sha(text[c:d].encode())==row["article_context_sha256"]
        assert sha(row["historical_quote"].encode())==row["historical_quote_sha256"]
        assert row["provider_calls"]==0 and row["closure_complete"] is False and row["train_admitted"] is False
        if row["classification"]!="source_bound": assert row["visual_evidence"]
        for evidence in row["visual_evidence"]:
            assert sha((ROOT/evidence["image_path"]).read_bytes())==evidence["image_sha256"]
            assert sha((ROOT/evidence["pdf_path"]).read_bytes())==evidence["pdf_sha256"]
    counts=dict(Counter(r["classification"] for r in reviews))
    summary=read(HERE/"summary.json")
    assert counts==summary["classification_counts"]=={"source_bound":6,"substantive_difference":23,"structural_scope_mismatch":1}
    assert summary["unique_quote_scopes"]==len({(r["source_doc"],r["source_provision"],r["historical_quote_sha256"]) for r in reviews})==12
    assert summary["source_mutated"] is False and summary["historical_mutated"] is False
    print("PASS:30 reviewed edges/12 unique scopes;6 format-bound,23 lexical/legal-point differences,1 page-header intrusion; exact source/hash/page/image witnesses; no source/TRAIN mutation")


if __name__=="__main__": main()
