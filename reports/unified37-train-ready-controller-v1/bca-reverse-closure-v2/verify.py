import hashlib,json
from pathlib import Path
D=Path(__file__).resolve().parent
def h(p): return hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((D/"manifest.json").read_text(encoding="utf-8"))
for p,x in m["outputs"].items():
    assert h(D/p)==x,(p,"output hash mismatch")
for p,x in m["inputs"].items():
    q=D.parents[2]/p
    assert q.exists() and h(q)==x,(p,"input hash mismatch")
rows=[json.loads(x) for x in (D/"marker-dispositions.jsonl").read_text(encoding="utf-8").splitlines() if x]
assert len(rows)==102 and len({x["edge_id"] for x in rows})==102
assert all(x["relation_closed"] is False and x["train_admitted"] is False for x in rows)
s=json.loads((D/"summary.json").read_text(encoding="utf-8"))
assert s["incoming_queue_empty"] is False and s["relation_closure_complete"] is False and s["train_admitted"]==0
print("PASS BCA reverse closure v2: 102/102 outgoing marker dispositions; incoming queue open; closure=false; TRAIN=0; read-only hashes match")
