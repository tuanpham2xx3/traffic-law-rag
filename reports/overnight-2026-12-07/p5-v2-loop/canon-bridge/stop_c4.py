import os, subprocess
lines = open("/content/c4_driver.log", encoding="utf-8", errors="replace").read().splitlines()
print(f"LOG LINES: {len(lines)}")
for line in lines[-25:]:
    print(line)
print("Killing colab_canon_c4...")
subprocess.run(["bash", "-lc", "pkill -f colab_canon_c4 || true"], check=False)
import time; time.sleep(1)
out = subprocess.check_output(["bash", "-lc", "ps -ef | grep -E 'python|colab_canon' | grep -v grep || true"], text=True)
print("PROCS AFTER KILL:\n" + out)
