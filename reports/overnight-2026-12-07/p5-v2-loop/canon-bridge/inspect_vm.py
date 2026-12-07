import json
import os
import subprocess

print("cpus=", os.cpu_count())
c0_p = "/content/canon/c0/c0_summary.json"
if os.path.exists(c0_p):
    c0 = json.loads(open(c0_p).read())
    print("=== C0 SUMMARY ===")
    print("val70_pt:", c0["val70_pt"]["gate1_pass"], c0["val70_pt"]["macro"])
    for k, v in c0["onnx_export"]["int8_variants"].items():
        print(f"onnx_{k}:", v["gate1_pass"], v["macro"], "lat:", v.get("cpu_latency_50cands_ms"))
    print("gate2_fp32:", c0["gate2_fp32"]["gate2_pass"], c0["gate2_fp32"]["observed"])

for name in ("C1a_canon_lr1e5_anch35", "C1b_canon_lr15e5_anch20_f4"):
    sp = f"/content/canon/runs/{name}/{name}_summary.json"
    if os.path.exists(sp):
        d = json.loads(open(sp).read())
        print(f"=== {name} ===")
        for r in d["runs"]:
            print(" ", r["run_id"], "G1=", r["gate1_pass"], "MRR=", round(r["macro"]["mrr10"], 4), "nDCG=", round(r["macro"]["ndcg10"], 4), "Drops=", len(r["role_group_drops"]))

c2_p = "/content/canon/c2_soup/c2_soup_val70_results.json"
if os.path.exists(c2_p):
    c2 = json.loads(open(c2_p).read())
    print("=== C2 SELECTED ===", c2.get("selected_for_c3"))
    for r in c2["results"]:
        if r["gate1_pass"]:
            print("  PASS:", r["run_id"], f"lam={r['lambda']}", f"MRR={r['macro']['mrr10']:.4f}", f"nDCG={r['macro']['ndcg10']:.4f}")

c3_p = "/content/canon/eval_c3/c3_eval_summary.json"
if os.path.exists(c3_p):
    c3 = json.loads(open(c3_p).read())
    print("=== C3 SUMMARY ===")
    for r in c3:
        print(" ", r["variant_id"], "G1=", r["gate1_pass"], "G2=", r["gate2_pass"], "g2_obs=", r.get("gate2_observed"))

print("=== ps ===")
out = subprocess.check_output(["ps", "-eo", "pid,pcpu,pmem,etime,cmd"], text=True)
for line in out.splitlines():
    if "python" in line.lower() or "pid" in line.lower():
        print(line)
