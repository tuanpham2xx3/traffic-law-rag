import json
import os
import time

eval_c4 = "/content/canon/eval_c4"
for d in sorted(os.listdir(eval_c4)):
    p = os.path.join(eval_c4, d)
    if not os.path.isdir(p):
        continue
    print("=== RECIPE:", d, "===")
    for root, dirs, files in os.walk(p):
        rel = os.path.relpath(root, p)
        if rel == "checkpoint":
            continue
        for f in sorted(files):
            fp = os.path.join(root, f)
            st = os.stat(fp)
            print(f"  {rel}/{f}  size={st.st_size}  mtime={time.strftime('%H:%M:%S', time.gmtime(st.st_mtime))}")
            if f == "summary.json":
                try:
                    data = json.load(open(fp, encoding="utf-8"))
                    print("   GATE2:", json.dumps(data.get("gate2"), ensure_ascii=False))
                except Exception as e:
                    print("   ERR:", e)
