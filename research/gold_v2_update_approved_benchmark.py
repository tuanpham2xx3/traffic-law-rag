"""Record approved Gold v2 benchmark outputs in manifest and reports."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "evals" / "gold" / "manifest.json"
RELEASE_REPORT = ROOT / "evals" / "gold" / "gold-v2-release-approved.md"
BENCHMARK_REPORT = ROOT / "evals" / "gold" / "gold-v2-approved-benchmark.md"
DOC_REPORT = ROOT / "docs" / "traffic-rag-gold-v2-bao-cao-trien-khai-benchmark.md"

BASELINE_JSON = ROOT / "data" / "laws" / "eval" / "research" / "gold_v2_approved_baseline" / "corpus_v1_research_ablation_report.json"
PHASE4_JSON = ROOT / "data" / "laws" / "eval" / "research" / "gold_v2_approved_phase4_e5" / "phase4_retrieval_report.json"
DECISION_JSON = ROOT / "data" / "laws" / "eval" / "research" / "gold_v2_approved_decision" / "decision.json"
DECISION_MD = ROOT / "data" / "laws" / "eval" / "research" / "gold_v2_approved_decision" / "decision.md"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def fmt(value: float) -> str:
    return f"{value:.3f}"


def write_benchmark_report(decision: dict[str, Any]) -> None:
    base = decision["baseline_metrics"]
    candidate = decision["candidate_metrics"]
    lines = [
        "# Gold Question v2 approved benchmark",
        "",
        "- Benchmark date: `2026-06-26`",
        "- Dataset version: `2.0`",
        "- Dataset status: `gold_v2_approved`",
        f"- Retrieval-eligible cases: `{decision['gold_case_count']}`",
        f"- Decision: `{decision['decision']}`",
        "",
        "## Retrieval decision",
        "",
        f"The approved benchmark keeps `{decision['true_baseline']}`. The best Phase 4 candidate is `{decision['best_phase4_candidate']}`, but it does not beat the true baseline on the required recall/MRR gates.",
        "",
        "| Metric | bm25_baseline | Best Phase 4 candidate | Phase 4 passes |",
        "|---|---:|---:|---|",
        f"| All Recall@10 | {fmt(base['all_recall_at_10'])} | {fmt(candidate['all_recall_at_10'])} | {decision['gate_checks']['all_recall']} |",
        f"| Mean Chunk Recall@10 | {fmt(base['mean_relevant_chunk_recall_at_10'])} | {fmt(candidate['mean_relevant_chunk_recall_at_10'])} | {decision['gate_checks']['chunk_recall']} |",
        f"| Supporting Doc Recall@10 | {fmt(base['mean_supporting_doc_recall_at_10'])} | {fmt(candidate['mean_supporting_doc_recall_at_10'])} | {decision['gate_checks']['doc_recall']} |",
        f"| MRR@10 | {fmt(base['mrr_at_10'])} | {fmt(candidate['mrr_at_10'])} | {decision['gate_checks']['mrr']} |",
        f"| Avg latency ms | {fmt(base['latency_ms_avg'])} | {fmt(candidate['latency_ms_avg'])} | informational |",
        "",
        "## Artifacts",
        "",
        "- Baseline: `data/laws/eval/research/gold_v2_approved_baseline/`",
        "- Phase 4 E5: `data/laws/eval/research/gold_v2_approved_phase4_e5/`",
        "- Decision: `data/laws/eval/research/gold_v2_approved_decision/`",
        "",
        "## Caveat",
        "",
        "The test split was consumed for this approved decision. Replace or refresh the sealed test split before future tuning/release cycles.",
        "",
    ]
    BENCHMARK_REPORT.write_text("\n".join(lines), encoding="utf-8")


def write_doc_report(decision: dict[str, Any]) -> None:
    base = decision["baseline_metrics"]
    candidate = decision["candidate_metrics"]
    lines = [
        "# Traffic-RAG - Báo cáo Gold Question v2 approved và benchmark",
        "",
        "Ngày chốt: 2026-06-26.",
        "",
        "## 1. Trạng thái Gold v2",
        "",
        "| Hạng mục | Kết quả |",
        "|---|---:|",
        "| Tổng intent | 120 |",
        "| Dev / Validation / Test | 70 / 20 / 30 |",
        "| Answerable / Unanswerable | 105 / 15 |",
        "| Single-hop / Multi-hop / Temporal / Refusal / Adversarial | 50 / 25 / 20 / 15 / 10 |",
        "| Human Approval | 120/120 |",
        "| Validator `--require-approval` | Pass |",
        "| Full tests | 82 passed |",
        "",
        "Gold v2 hiện là bản `2.0` đã được human-approved, trạng thái `gold_v2_approved`.",
        "",
        "## 2. Benchmark retrieval approved",
        "",
        "Benchmark dùng 105 case có `relevant_chunk_ids`; 15 refusal case dành cho answer/refusal evaluator.",
        "",
        "| Variant | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Avg ms |",
        "|---|---:|---:|---:|---:|---:|",
        f"| `bm25_baseline` | {fmt(base['all_recall_at_10'])} | {fmt(base['mean_relevant_chunk_recall_at_10'])} | {fmt(base['mean_supporting_doc_recall_at_10'])} | {fmt(base['mrr_at_10'])} | {fmt(base['latency_ms_avg'])} |",
        f"| `{decision['best_phase4_candidate']}` | {fmt(candidate['all_recall_at_10'])} | {fmt(candidate['mean_relevant_chunk_recall_at_10'])} | {fmt(candidate['mean_supporting_doc_recall_at_10'])} | {fmt(candidate['mrr_at_10'])} | {fmt(candidate['latency_ms_avg'])} |",
        "",
        "## 3. Quyết định retrieval",
        "",
        f"- Decision: `{decision['decision']}`.",
        "- Không promote Phase 4/E5 vì không vượt `bm25_baseline` trên All Recall, Chunk Recall, Doc Recall và MRR.",
        "- Nếu production đang dùng `bm25_safe_router`, cần một thay đổi riêng để chuyển sang `bm25_baseline` kèm regression test.",
        "",
        "## 4. Artifact",
        "",
        "- Dataset: `evals/gold/dev.yaml`, `validation.yaml`, `test.yaml`.",
        "- Manifest: `evals/gold/manifest.json`.",
        "- Release report: `evals/gold/gold-v2-release-approved.md`.",
        "- Benchmark report: `evals/gold/gold-v2-approved-benchmark.md`.",
        "- Baseline benchmark: `data/laws/eval/research/gold_v2_approved_baseline/`.",
        "- Phase 4 E5 benchmark: `data/laws/eval/research/gold_v2_approved_phase4_e5/`.",
        "- Decision report: `data/laws/eval/research/gold_v2_approved_decision/`.",
        "",
        "## 5. Lưu ý",
        "",
        "Test split đã được dùng cho quyết định approved này. Trước các vòng tuning/release sau, cần thay hoặc refresh sealed test split để tránh leakage.",
        "",
    ]
    DOC_REPORT.write_text("\n".join(lines), encoding="utf-8")


def append_release_benchmark_section(decision: dict[str, Any]) -> None:
    text = RELEASE_REPORT.read_text(encoding="utf-8")
    marker = "\n## Approved retrieval benchmark\n"
    if marker in text:
        text = text.split(marker)[0].rstrip() + "\n"
    section = [
        "## Approved retrieval benchmark",
        "",
        f"- Benchmark decision: `{decision['decision']}`",
        f"- True baseline: `{decision['true_baseline']}`",
        f"- Best Phase 4 candidate: `{decision['best_phase4_candidate']}`",
        "- Benchmark report: `evals/gold/gold-v2-approved-benchmark.md`",
        "- Decision report: `data/laws/eval/research/gold_v2_approved_decision/decision.md`",
        "",
    ]
    RELEASE_REPORT.write_text(text.rstrip() + "\n\n" + "\n".join(section), encoding="utf-8")


def update_manifest(decision: dict[str, Any]) -> None:
    manifest = load_json(MANIFEST)
    manifest["approved_benchmark"] = {
        "benchmark_date": "2026-06-26",
        "retrieval_eligible_cases": decision["gold_case_count"],
        "decision": decision["decision"],
        "true_baseline": decision["true_baseline"],
        "best_phase4_candidate": decision["best_phase4_candidate"],
        "baseline_report": str(BASELINE_JSON.relative_to(ROOT)),
        "baseline_report_sha256": sha256(BASELINE_JSON),
        "phase4_report": str(PHASE4_JSON.relative_to(ROOT)),
        "phase4_report_sha256": sha256(PHASE4_JSON),
        "decision_report": str(DECISION_JSON.relative_to(ROOT)),
        "decision_report_sha256": sha256(DECISION_JSON),
        "benchmark_report": str(BENCHMARK_REPORT.relative_to(ROOT)),
        "benchmark_report_sha256": sha256(BENCHMARK_REPORT),
    }
    manifest["release_report_sha256"] = sha256(RELEASE_REPORT)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def main() -> int:
    decision = load_json(DECISION_JSON)
    write_benchmark_report(decision)
    write_doc_report(decision)
    append_release_benchmark_section(decision)
    update_manifest(decision)
    print(json.dumps({"updated": True, "decision": decision["decision"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
