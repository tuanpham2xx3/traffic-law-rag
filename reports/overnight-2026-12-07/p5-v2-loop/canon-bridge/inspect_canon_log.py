from pathlib import Path
log = Path("/content/canon_driver.log").read_text(encoding="utf-8", errors="replace").splitlines()
for line in log:
    if any(tag in line for tag in ("[C0]", "[C1", "[C2 ", "[C3 ", "C2 selected", "Packed", "No variant", "Step0", "Canonical FP32 ready")):
        print(line)
print("--- LAST 10 ---")
for line in log[-10:]:
    print(line)
