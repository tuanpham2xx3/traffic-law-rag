from __future__ import annotations
import base64
from pathlib import Path
import time
import requests

from colab_cli.common import state
from colab_cli.contents import ContentsClient
from colab_cli.state import StateStore

CFG = "/root/.config/colab-cli/iter3-sessions.json"
DIR_3M = Path("/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/upload_parts_3m")

store = StateStore(CFG)
s = store.get("p5-iter3")
assert s is not None, "p5-iter3 missing from iter3-sessions.json"

assigns = state.client.list_assignments()
match = [a for a in assigns if a.endpoint == s.endpoint]
if match:
    s.token = match[0].runtime_proxy_info.token
    s.url = match[0].runtime_proxy_info.url
    store.add(s)

http = requests.Session()
client = ContentsClient(s)
listing = client.list_dir("/content")
existing = {item["name"] for item in listing.get("content", [])}

files = sorted(p for p in DIR_3M.iterdir() if p.is_file() and p.name not in existing)
print(f"Remaining 3MB subparts: {len(files)} (skipping {len(list(DIR_3M.iterdir())) - len(files)} existing)", flush=True)

t0 = time.perf_counter()
for idx, p in enumerate(files, 1):
    b64_content = base64.b64encode(p.read_bytes()).decode("ascii")
    payload = {
        "name": p.name,
        "path": f"/content/{p.name}",
        "type": "file",
        "format": "base64",
        "content": b64_content,
        "chunk": 1,
    }
    url = f"{s.url.rstrip('/')}/api/contents/content/{p.name}"
    for attempt in range(1, 6):
        try:
            resp = http.put(
                url,
                params={"authuser": "0", "colab-runtime-proxy-token": s.token},
                json=payload,
                timeout=300,
            )
            if resp.status_code in (401, 403):
                assigns = state.client.list_assignments()
                match = [a for a in assigns if a.endpoint == s.endpoint]
                if match:
                    s.token = match[0].runtime_proxy_info.token
                    store.add(s)
                continue
            resp.raise_for_status()
            break
        except Exception as exc:
            print(f"RETRY {p.name} attempt={attempt}: {exc}", flush=True)
            time.sleep(3 * attempt)
    else:
        raise RuntimeError(f"Failed to upload {p.name}")

    if idx % 10 == 0 or idx == len(files):
        elapsed = time.perf_counter() - t0
        mb = idx * 3.0
        rate = mb / elapsed if elapsed > 0 else 0.0
        print(f"Uploaded {idx}/{len(files)} ({p.name}) elapsed={elapsed:.1f}s rate={rate:.2f}MB/s", flush=True)

print("ALL_3M_UPLOADS_DONE", flush=True)
