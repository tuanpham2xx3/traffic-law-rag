import json
from pathlib import Path

root = Path("reports/overnight-2026-12-07/colab-p5/runs_extracted")
step0 = json.loads(Path("reports/overnight-2026-12-07/colab-p5/step0_summary.json").read_text(encoding="utf-8"))
bm = step0["baseline_macro"]
print(
    f"BASELINE: MRR={bm['mrr10']:.6f} nDCG={bm['ndcg10']:.6f} AllFact={bm['all_fact_coverage10']:.4f} "
    f"DocMis={bm['document_mismatch10']} 007={step0['baseline_diag']['v3-val-007']['fact_first_ranks']} "
    f"026={step0['baseline_diag']['v3-val-026']['fact_first_ranks']}"
)
tm = step0["teacher_val70_macro"]
print(
    f"TEACHER ({step0['teacher_model']}): MRR={tm['mrr10']:.6f} nDCG={tm['ndcg10']:.6f} "
    f"AllFact={tm['all_fact_coverage10']:.4f} DocMis={tm['document_mismatch10']} "
    f"Gate={step0['teacher_val70_selection_check']['decision']} "
    f"007={step0['teacher_diag']['v3-val-007']['fact_first_ranks']} "
    f"026={step0['teacher_diag']['v3-val-026']['fact_first_ranks']}"
)
for p in sorted(root.glob("*/run_summary.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    print("===", d["mode"], "===")
    for r in d["runs"]:
        m = r["macro"]
        ci = r["delta_ndcg10_ci95"]
        print(
            f"  {r['run_id']}: MRR={m['mrr10']:.6f} nDCG={m['ndcg10']:.6f} "
            f"(ci95=[{ci['ci95_low']:+.4f}, {ci['ci95_high']:+.4f}]) "
            f"AllFact={m['all_fact_coverage10']:.4f} DocMis={m['document_mismatch10']} "
            f"Drops={len(r['role_group_drops'])} Gate={r['role_group_decision']} Strict={r['strict_promotion_gate_pass']} "
            f"007={r['diag_ranks']['v3-val-007']['fact_first_ranks']} "
            f"026={r['diag_ranks']['v3-val-026']['fact_first_ranks']} Time={r['elapsed_seconds']:.1f}s"
        )
