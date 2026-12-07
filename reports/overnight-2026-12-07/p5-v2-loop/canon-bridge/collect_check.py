import json
import os
import subprocess

print("PID:", open("/content/c4_driver.pid").read().strip() if os.path.exists("/content/c4_driver.pid") else None)
print("RC:", open("/content/c4_driver.rc").read().strip() if os.path.exists("/content/c4_driver.rc") else None)
out = subprocess.check_output(["bash", "-lc", "ps -ef | grep -E 'python|colab_canon' | grep -v grep || true"], text=True)
print("PROCS:\n" + out)
if os.path.isfile("/content/c4_driver.log"):
    lines = open("/content/c4_driver.log", encoding="utf-8", errors="replace").read().splitlines()
    print(f"LOG LINES: {len(lines)}")
    for line in lines[-60:]:
        print(line)
print("EXPORT_PARTS:", sorted(os.listdir("/content/canon/export_parts")) if os.path.isdir("/content/canon/export_parts") else None)
eval_c4 = "/content/canon/eval_c4"
if os.path.isdir(eval_c4):
    print("EVAL_C4:", sorted(os.listdir(eval_c4)))
    for d in sorted(os.listdir(eval_c4)):
        p = os.path.join(eval_c4, d)
        if os.path.isdir(p):
            print(" ", d, "->", sorted(os.listdir(p)))
    summary_p = os.path.join(eval_c4, "c4_eval_summary.json")
    if os.path.isfile(summary_p):
        print("C4_EVAL_SUMMARY:")
        print(open(summary_p, encoding="utf-8").read())
