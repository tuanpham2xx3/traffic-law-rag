from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "reports/current-law-v1/gold60-bounded-demo/cases.json"
SOURCE_AWARE = ROOT / "reports/source-aware-retrieval-next-v1/source-aware-result.json"
OUT = ROOT / "reports/current-law-v1/gold60-bounded-demo/retrieval-replay.json"


def score(rows: list[dict], arm: str) -> dict:
    recalls10 = recalls20 = allhit10 = 0
    rr = ndcg = 0.0
    used = 0
    for row in rows:
        expected = set(row.get("expected", []))
        ranked = row.get(arm, [])
        if not expected or not ranked:
            continue
        used += 1
        top10, top20 = ranked[:10], ranked[:20]
        recalls10 += int(bool(expected & set(top10)))
        recalls20 += int(bool(expected & set(top20)))
        allhit10 += int(expected <= set(top10))
        first = next((i + 1 for i, x in enumerate(ranked[:10]) if x in expected), None)
        if first:
            rr += 1.0 / first
            ndcg += 1.0 / math.log2(first + 1)
    return {
        "cases": used,
        "recall10": recalls10 / used if used else None,
        "recall20": recalls20 / used if used else None,
        "all_hit10": allhit10 / used if used else None,
        "mrr10": rr / used if used else None,
        "ndcg10": ndcg / used if used else None,
    }


def main() -> None:
    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    legacy_ids = {x["id"] for x in gold if x.get("bounded_scope") == "reviewed_corpus_demo"}
    source = json.loads(SOURCE_AWARE.read_text(encoding="utf-8"))
    rows = [r for r in source["rows"]["baseline"] if r["id"] in legacy_ids]
    if len(rows) != 30:
        raise SystemExit(f"expected_30_legacy_rows:{len(rows)}")
    result = {
        "schema_version": 1,
        "kind": "bounded_demo_retrieval_replay",
        "scope": "30 legacy source-reviewed cases selected into bounded Gold60",
        "not_fresh_live_run": True,
        "source_artifact": str(SOURCE_AWARE.relative_to(ROOT)),
        "arms": {
            "baseline_pre_rerank": score(rows, "pre_rerank_top50"),
            "candidate_post_rerank": score(rows, "post_rerank"),
        },
        "temporal_30": "not scored by this legacy retrieval replay; evaluated by source-relative temporal gate",
        "production_promotion": False,
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
