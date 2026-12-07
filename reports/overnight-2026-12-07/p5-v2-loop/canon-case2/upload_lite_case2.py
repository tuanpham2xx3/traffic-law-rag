from __future__ import annotations

import base64
from pathlib import Path
import time
import requests

from colab_cli.common import state
from colab_cli.contents import ContentsClient
from colab_cli.state import StateStore

CFG = "/root/.config/colab-cli/canon2-sessions.json"
SESS = "p5-case2"
DIR_LITE = Path("/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/upload_lite")


def main() -> None:
    store = StateStore(CFG)
    s = store.get(SESS)
    assert s is not None, f"{SESS} missing from {CFG}"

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

    all_files = sorted(p for p in DIR_LITE.iterdir() if p.is_file())
    files = [p for p in all_files if p.name not in existing]
    print(f"Lite upload files: {len(files)} (skipping {len(all_files) - len(files)} existing)", flush=True)

    t0 = time.perf_counter()
    for idx, p in enumerate(files, 1):
        raw = p.read_bytes()
        b64_content = base64.b64encode(raw).decode("ascii")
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
                    timeout=45,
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
        print(f"Uploaded {idx}/{len(files)}: {p.name} ({len(raw)/1024:.1f} KB) in {time.perf_counter()-t0:.1f}s", flush=True)

    print("ALL_LITE_UPLOADS_DONE", flush=True)


if __name__ == "__main__":
    main()
