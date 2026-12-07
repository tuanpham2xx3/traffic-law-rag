"""Fast resumable 3MB chunk uploader for p5-exp2 using colab-cli's StateStore + persistent Session."""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import threading
import time
import requests

from colab_cli.common import state
from colab_cli.contents import ContentsClient
from colab_cli.state import StateStore

CFG = "/root/.config/colab-cli/exp2-sessions.json"
SESS_NAME = "p5-exp2"
DIR_3M = Path("/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/colab-exp2/upload_parts_3m")


def main() -> None:
    store = StateStore(CFG)
    s = store.get(SESS_NAME)
    assert s is not None, f"{SESS_NAME} missing from {CFG}"

    lock = threading.Lock()
    tls = threading.local()

    def refresh_token() -> None:
        with lock:
            assigns = state.client.list_assignments()
            match = [a for a in assigns if a.endpoint == s.endpoint]
            if match:
                s.token = match[0].runtime_proxy_info.token
                s.url = match[0].runtime_proxy_info.url
                store.add(s)

    refresh_token()
    client = ContentsClient(s)
    listing = client.list_dir("/content")
    existing = {item["name"] for item in listing.get("content", [])}

    meta = json.loads((DIR_3M / "p5_exp2_payload.parts.json").read_text(encoding="utf-8"))
    all_names = ["p5_exp2_payload.parts.json"] + list(meta["parts"])
    pending = [DIR_3M / name for name in all_names if name not in existing]
    print(f"[upload_exp2_3m] Pending files: {len(pending)}/{len(all_names)} (skipping {len(all_names) - len(pending)} existing)", flush=True)

    def upload_one(p: Path) -> str:
        if not hasattr(tls, "http"):
            tls.http = requests.Session()
        http: requests.Session = tls.http
        b64_content = base64.b64encode(p.read_bytes()).decode("ascii")
        payload = {
            "name": p.name,
            "path": f"/content/{p.name}",
            "type": "file",
            "format": "base64",
            "content": b64_content,
            "chunk": 1,
        }
        for attempt in range(1, 6):
            url = f"{s.url.rstrip('/')}/api/contents/content/{p.name}"
            try:
                resp = http.put(
                    url,
                    params={"authuser": "0", "colab-runtime-proxy-token": s.token},
                    json=payload,
                    timeout=180,
                )
                if resp.status_code in (401, 403):
                    refresh_token()
                    continue
                resp.raise_for_status()
                return p.name
            except Exception as exc:
                print(f"[upload_exp2_3m] RETRY {p.name} attempt={attempt}: {exc}", flush=True)
                time.sleep(2 * attempt)
        raise RuntimeError(f"Failed to upload {p.name}")

    t0 = time.perf_counter()
    done = 0
    with ThreadPoolExecutor(max_workers=1) as pool:
        futs = [pool.submit(upload_one, p) for p in pending]
        for fut in as_completed(futs):
            name = fut.result()
            done += 1
            if done % 20 == 0 or done == len(pending):
                elapsed = time.perf_counter() - t0
                mb = done * 3.0
                rate = mb / elapsed if elapsed > 0 else 0.0
                print(f"[upload_exp2_3m] Uploaded {done}/{len(pending)} (last={name}) elapsed={elapsed:.1f}s rate={rate:.2f}MB/s", flush=True)

    print("[upload_exp2_3m] ALL_3M_UPLOADS_DONE", flush=True)


if __name__ == "__main__":
    main()
