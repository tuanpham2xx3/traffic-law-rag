import hashlib
import json
from pathlib import Path

for p in sorted(Path("/content").glob("p5_iter3*")):
    data = p.read_bytes()
    print(p.name, len(data), hashlib.sha256(data).hexdigest()[:12])
