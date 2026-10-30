from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.question_pool_campaign import digest, sha
from tools.data.question_pool_worker_route import load_config

ROOT = Path.cwd()
BASE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6"
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-probe-v1"
BUDGET = ROOT / "reports/question-pool-semantic-review-v1"
CAP_REQUESTS = 700
CAP_TOKENS = 15_000_000


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def main():
    if any((OUT / name).exists() for name in ("prompt.txt", "body.json", "preflight.json")):
        raise SystemExit("immutable_output_exists_choose_new_revision")
    OUT.mkdir(parents=True, exist_ok=True)
    dispositions = {x["id"]: x["verdict_effective"] for x in read_jsonl(BASE / "body-verdicts.jsonl")}
    packets = read_jsonl(BASE / "semantic-review-packets.jsonl")
    selected = None
    for packet in packets:
        for body in packet["bodies"]:
            if dispositions.get(body["id"]) == "unreviewed_blocked":
                selected = body
                break
        if selected:
            break
    if not selected:
        raise SystemExit("no_unreviewed_body_for_stream_probe")
    prefix = (BASE / "prompt.txt").read_text(encoding="utf-8")
    prompt = prefix + json.dumps([selected], ensure_ascii=False)
    request_files = list(BUDGET.rglob("*.request.json"))
    prior = [json.loads(p.read_text(encoding="utf-8")) for p in request_files]
    reservation = len(prompt.encode("utf-8")) + 8024
    cfg = load_config()
    if cfg["model"] != "ag/gemini-3.8-flash-high" or "gemini-3.8-flash-n" not in cfg["actual_models"] or cfg["timeout_seconds"] != 90:
        raise SystemExit("worker_route_drift")
    preflight = {
        "revision": "semantic-stream-probe-v1",
        "purpose": "one-body transport-only probe; no label or coverage promotion",
        "selected_body": selected["id"],
        "body_sha256": selected["body_sha256"],
        "unit_ids": [u["id"] for u in selected["units"]],
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "prompt_bytes": len(prompt.encode("utf-8")),
        "reservation": reservation,
        "prior_requests": len(prior),
        "prior_reserved_tokens": sum(x["reservation"] for x in prior),
        "projected_requests": len(prior) + 1,
        "projected_reserved_tokens": sum(x["reservation"] for x in prior) + reservation,
        "limits": {"requests": CAP_REQUESTS, "reserved_tokens": CAP_TOKENS},
        "model": cfg["model"],
        "actual_models": list(cfg["actual_models"]),
        "timeout_seconds": cfg["timeout_seconds"],
        "feasible": len(prior) + 1 <= CAP_REQUESTS and sum(x["reservation"] for x in prior) + reservation <= CAP_TOKENS,
        "training_admitted": False,
        "coverage_promotion": False,
        "input_hashes": {
            "prompt_template": sha(BASE / "prompt.txt"),
            "base_manifest": sha(BASE / "manifest-v1.json"),
            "base_packets": sha(BASE / "semantic-review-packets.jsonl"),
            "base_body_verdicts": sha(BASE / "body-verdicts.jsonl"),
        },
    }
    (OUT / "prompt.txt").write_text(prompt, encoding="utf-8")
    (OUT / "body.json").write_text(json.dumps(selected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "preflight.json").write_text(json.dumps(preflight, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(preflight, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
