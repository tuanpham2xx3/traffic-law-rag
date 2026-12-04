#!/usr/bin/env python3
# runner-v3.py
import argparse, hashlib, json, sys, time
from pathlib import Path

OUTPUT = Path("reports/question-pool-historical-negative-independent-singleton-v2")
RAWFOLDER = Path("reports/question-pool-semantic-review-v1/historical-negative-singleton-v2/raw")
OLD_PACKETS = Path("old-packets")
PARTIAL_PROGRESS = Path("partial-progress")
SCRIPT = Path("runner-v3.py")
MODEL = "claude-sonnet-4-6"

PENDING_IDS = [
 "amendment-question-002::historical-rejudge::1","amendment-question-005::historical-rejudge::1",
 "amendment-question-008::historical-rejudge::1","amendment-question-011::historical-rejudge::1",
 "amendment-question-014::historical-rejudge::1","amendment-question-017::historical-rejudge::1",
 "amendment-question-020::historical-rejudge::1","amendment-question-023::historical-rejudge::1",
 "amendment-question-026::historical-rejudge::1","amendment-question-029::historical-rejudge::1",
 "amendment-question-032::historical-rejudge::1","amendment-question-035::historical-rejudge::1",
 "amendment-question-038::historical-rejudge::1","amendment-question-041::historical-rejudge::1",
 "amendment-question-044::historical-rejudge::1","amendment-question-047::historical-rejudge::1",
 "amendment-question-050::historical-rejudge::1","amendment-question-053::historical-rejudge::1",
 "amendment-question-056::historical-rejudge::1","amendment-question-059::historical-rejudge::1",
 "amendment-question-062::historical-rejudge::1","amendment-question-065::historical-rejudge::1",
 "amendment-question-068::historical-rejudge::1","amendment-question-071::historical-rejudge::1",
 "amendment-question-074::historical-rejudge::1","amendment-question-077::historical-rejudge::1",
 "amendment-question-080::historical-rejudge::1","amendment-question-083::historical-rejudge::1",
 "amendment-question-086::historical-rejudge::1","amendment-question-089::historical-rejudge::1",
 "amendment-question-092::historical-rejudge::1","amendment-question-095::historical-rejudge::1",
 "amendment-question-098::historical-rejudge::1","amendment-question-101::historical-rejudge::1",
 "amendment-question-104::historical-rejudge::1","amendment-question-107::historical-rejudge::1",
 "amendment-question-110::historical-rejudge::1","amendment-question-113::historical-rejudge::1",
]

STATIC_INSTRUCTIONS = """You are a strict evidence-based fact-support adjudicator. Given a packet with required_facts and a candidate_passage_visible, determine if the passage supports each fact.

Rules:
- support values: none|partial|full|uncertain
- evidence_quotes must be exact substrings of candidate_passage_visible
- If any fact is partial/full supported, aggregate support is at least partial
- If all facts are none, aggregate is none
- If all facts are full, aggregate is full
- If any fact is uncertain, set uncertain:true at top level
- supported_fact_indices: indices of facts with partial or full support (no duplicates)
- per_fact_support: list one entry per fact, fact_index as int, support string, quotes list of strings, reason string
- For uncertain facts with no source evidence, quotes may be empty
- For none facts, quotes must be empty
- For partial/full facts, quotes must be non-empty exact substrings
- Different document does not automatically mean negative; unresolved references mean uncertain
- Any partial fact support prevents a none aggregate verdict
- needs_external_context: false unless passage references external unreachable context
- train_admitted: false always

Respond ONLY with valid JSON matching exactly:
{"verdicts":[{"id":"<packet_id>","support":"none|partial|full|uncertain","supported_fact_indices":[],"uncertain":false,"needs_external_context":false,"evidence_quotes":[],"reason":"string","per_fact_support":[{"fact_index":0,"support":"none","quotes":[],"reason":"string"}]}]}"""

def sha256_file(p: Path) -> str:
 h = hashlib.sha256()
 h.update(p.read_bytes())
 return h.hexdigest()

def sha256_str(s: str) -> str:
 return hashlib.sha256(s.encode("utf-8")).hexdigest()

def load_json(p: Path):
 return json.loads(p.read_text(encoding="utf-8"))

def save_json(p: Path, obj):
 p.parent.mkdir(parents=True, exist_ok=True)
 p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")

def find_packet(pid: str, packets_v3: list) -> dict | None:
 for p in packets_v3:
 if p.get("id") == pid:
 return p
 return None

def load_packets_v3() -> list:
 p = Path("packets-v3.json")
 if p.exists():
 return load_json(p)
 packets = []
 for src in list(OLD_PACKETS.glob("*.json")) + list(PARTIAL_PROGRESS.glob("*.json")):
 try:
 data = load_json(src)
 if isinstance(data, list):
 packets.extend(data)
 elif isinstance(data, dict) and "id" in data:
 packets.append(data)
 except Exception:
 pass
 seen, deduped = set(), []
 for pk in packets:
 if pk.get("id") not in seen:
 seen.add(pk.get("id"))
 deduped.append(pk)
 save_json(p, deduped)
 return deduped

def load_existing_results() -> dict:
 results = {}
 if not OUTPUT.exists():
 return results
 for f in OUTPUT.glob("*.json"):
 if f.name.startswith("item-"):
 try:
 item = load_json(f)
 if "id" in item:
 results[item["id"]] = item
 except Exception:
 pass
 return results

def verify_item(item: dict, packet: dict) -> bool:
 try:
 if item.get("id") != packet.get("id"):
 return False
 if item.get("packet_sha256") != sha256_str(json.dumps(packet, ensure_ascii=False, sort_keys=True)):
 return False
 raw_path = RAWFOLDER / item.get("raw_name", "")
 if not raw_path.with_suffix(".wire.json").exists():
 return False
 verdict = item.get("verdict", {})
 if not isinstance(verdict.get("verdicts"), list) or len(verdict["verdicts"]) != 1:
 return False
 v = verdict["verdicts"][0]
 if v.get("id") != packet.get("id"):
 return False
 return True
 except Exception:
 return False

def validate_verdict(verdict: dict, packet: dict) -> tuple[bool, str]:
 try:
 vs = verdict.get("verdicts")
 if not isinstance(vs, list) or len(vs) != 1:
 return False, "verdicts must be list of length 1"
 v = vs[0]
 if v.get("id") != packet.get("id"):
 return False, f"id mismatch: {v.get('id')} != {packet.get('id')}"
 support = v.get("support")
 if support not in ("none", "partial", "full", "uncertain"):
 return False, f"invalid support: {support}"
 uncertain = v.get("uncertain")
 if not isinstance(uncertain, bool):
 return False, "uncertain must be bool"
 needs_ext = v.get("needs_external_context")
 if not isinstance(needs_ext, bool):
 return False, "needs_external_context must be bool"
 eq = v.get("evidence_quotes", [])
 if not isinstance(eq, list):
 return False, "evidence_quotes must be list"
 for q in eq:
 if not isinstance(q, str) or not q:
 return False, "evidence_quotes entries must be non-empty strings"
 if q not in packet.get("candidate_passage_visible", ""):
 return False, f"evidence_quote not substring: {q[:40]}"
 reason = v.get("reason", "")
 if not isinstance(reason, str) or not reason:
 return False, "reason must be non-empty string"
 pfs = v.get("per_fact_support", [])
 facts = packet.get("required_facts", [])
 if len(pfs) != len(facts):
 return False, f"per_fact_support length {len(pfs)} != facts length {len(facts)}"
 seen_idx = set()
 partial_full_indices = set()
 for pf in pfs:
 fi = pf.get("fact_index")
 if not isinstance(fi, int):
 return False, "fact_index must be int"
 if fi < 0 or fi >= len(facts):
 return False, f"fact_index {fi} out of range"
 if fi in seen_idx:
 return False, f"duplicate fact_index {fi}"
 seen_idx.add(fi)
 fs = pf.get("support")
 if fs not in ("none", "partial", "full", "uncertain"):
 return False, f"per_fact support invalid: {fs}"
 fq = pf.get("quotes", [])
 if not isinstance(fq, list):
 return False, "quotes must be list"
 if fs in ("partial", "full"):
 if not fq:
 return False, f"fact {fi} {fs} must have non-empty quotes"
 for q in fq:
 if not isinstance(q, str) or not q:
 return False, "quote must be non-empty string"
 if q not in packet.get("candidate_passage_visible", ""):
 return False, f"quote not substring: {q[:40]}"
 partial_full_indices.add(fi)
 elif fs == "none":
 if fq:
 return False, f"fact {fi} none must have empty quotes"
 fr = pf.get("reason", "")
 if not isinstance(fr, str) or not fr:
 return False, f"fact {fi} reason must be non-empty"
 sfi = v.get("supported_fact_indices", [])
 if not isinstance(sfi, list):
 return False, "supported_fact_indices must be list"
 if set(sfi) != partial_full_indices:
 return False, f"supported_fact_indices {sfi} != partial/full indices {partial_full_indices}"
 if len(sfi) != len(set(sfi)):
 return False, "supported_fact_indices has duplicates"
 return True, "ok"
 except Exception as e:
 return False, str(e)

def build_prompt(packet: dict) -> str:
 return STATIC_INSTRUCTIONS + "\n\nPacket:\n" + json.dumps(packet, ensure_ascii=False, indent=2)

def budget_preflight(client, pending_packets: list) -> bool:
 from tools.data.question_pool_coverage_execution_v3_2 import BoundedClient
 total_tokens = sum(len(build_prompt(pk).encode("utf-8")) + 8024 for pk in pending_packets)
 return total_tokens < 15_000_000

def compute_inputs_map(packets_v3_path: Path) -> dict:
 m = {}
 for src in list(OLD_PACKETS.glob("*.json")) + list(PARTIAL_PROGRESS.glob("*.json")):
 m[str(src)] = sha256_file(src)
 if SCRIPT.exists():
 m[str(SCRIPT)] = sha256_file(SCRIPT)
 if packets_v3_path.exists():
 m[str(packets_v3_path)] = sha256_file(packets_v3_path)
 return m

def save_summary(results: dict, pending_ids: list, usage_cumulative: dict, inputs_map: dict):
 summary = {
 "train_admitted": False,
 "global_gate": False,
 "usage_cumulative": usage_cumulative,
 "pending": [pid for pid in pending_ids if pid not in results or not verify_item(results[pid], {})],
 "completed": list(results.keys()),
 "inputs": inputs_map,
 }
 save_json(OUTPUT / "summary-v3.json", summary)
 outputs = {}
 for f in OUTPUT.glob("*.json"):
 if f.name != "manifest-v3.json":
 outputs[f.name] = sha256_file(f)
 for f in RAWFOLDER.glob("*.json"):
 outputs[str(f.relative_to(OUTPUT.parent.parent) if OUTPUT.parent.parent in f.parents else f)] = sha256_file(f)
 manifest = {"inputs": inputs_map, "outputs": outputs}
 save_json(OUTPUT / "manifest-v3.json", manifest)

def main():
 parser = argparse.ArgumentParser()
 parser.add_argument("--limit", type=int, default=38)
 args = parser.parse_args()
 limit = args.limit

 from tools.data.question_pool_coverage_execution_v3_2 import BoundedClient, provider_lock, parse_json_response
 from tools.data.question_pool_negative_review import adjudicate_negative

 OUTPUT.mkdir(parents=True, exist_ok=True)
 RAWFOLDER.mkdir(parents=True, exist_ok=True)

 packets_v3_path = Path("packets-v3.json")
 packets_v3 = load_packets_v3()
 inputs_map = compute_inputs_map(packets_v3_path)

 script_sha = sha256_file(SCRIPT) if SCRIPT.exists() else ""
 print(f"Script SHA256: {script_sha}", flush=True)

 existing = load_existing_results()
 usage_cumulative = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

 pending_packets = []
 for pid in PENDING_IDS:
 if pid in existing:
 pk = find_packet(pid, packets_v3)
 if pk and verify_item(existing[pid], pk):
 continue
 pk = find_packet(pid, packets_v3)
 if pk:
 pending_packets.append(pk)

 pending_packets = pending_packets[:limit]

 if not pending_packets:
 print("No pending packets.", flush=True)
 save_summary(existing, PENDING_IDS, usage_cumulative, inputs_map)
 return

 import anthropic
 budget = {"request_limit": 500, "token_reservation_limit": 15_000_000, "authorization": "userrootapproved"}
 policy = {"request_limit": 500, "token_reservation_limit": 15_000_000, "authorization": "userrootapproved"}

 client = BoundedClient(RAWFOLDER, MODEL,
 send=lambda prompt, name: __import__('tools.data.question_pool_coverage_execution_v3_2',
 fromlist=['_post_router'])._post_router(RAWFOLDER, prompt, name, model=MODEL, timeout_seconds=90),
 budget_root=budget, policy=policy)

 if not budget_preflight(client, pending_packets):
 print("ERROR: Budget preflight failed.", flush=True)
 sys.exit(1)

 valid_count = 0
 for i, packet in enumerate(pending_packets):
 pid = packet["id"]
 prompt = build_prompt(packet)
 prompt_sha = sha256_str(prompt)
 packet_sha = sha256_str(json.dumps(packet, ensure_ascii=False, sort_keys=True))

 print(f"[{i+1}/{len(pending_packets)}] Processing {pid}", flush=True)

 try:
 with provider_lock(budget):
 raw, name = client.request(prompt)
 except Exception as e:
 print(f"STOP: request failed for {pid}: {e}", flush=True)
 item = {"id": pid, "error": str(e), "packet_sha256": packet_sha, "raw_name": "", "verdict": None}
 item_path = OUTPUT / f"item-{pid.replace('::', '-')}.json"
 if not item_path.exists():
 save_json(item_path, item)
 save_summary(existing, PENDING_IDS, usage_cumulative, inputs_map)
 sys.exit(1)

 if not raw.get("ok"):
 print(f"STOP: API error for {pid}: {raw.get('error')}", flush=True)
 item = {"id": pid, "error": raw.get("error"), "packet_sha256": packet_sha, "raw_name": name, "verdict": None}
 item_path = OUTPUT / f"item-{pid.replace('::', '-')}.json"
 if not item_path.exists():
 save_json(item_path, item)
 save_summary(existing, PENDING_IDS, usage_cumulative, inputs_map)
 sys.exit(1)

 usage = raw.get("usage", {})
 for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
 usage_cumulative[k] = usage_cumulative.get(k, 0) + usage.get(k, 0)

 response_text = parse_json_response(RAWFOLDER / f"{name}.wire.json")
 try:
 verdict = json.loads(response_text) if isinstance(response_text, str) else response_text
 except Exception as e:
 verdict = None

 valid, err = (False, "verdict is None") if verdict is None else validate_verdict(verdict, packet)

 if valid:
 label_result = adjudicate_negative(verdict, packet)
 else:
 label_result = {"label": None, "error": err}

 item = {
 "id": pid,
 "packet_sha256": packet_sha,
 "prompt_sha256": prompt_sha,
 "raw_name": name,
 "model": raw.get("model"),
 "finish_reason": raw.get("finish_reason"),
 "usage": usage,
 "verdict": verdict,
 "valid": valid,
 "validation_error": err if not valid else None,
 "label": label_result.get("label") if valid else None,
 "train_admitted": False,
 }

 item_path = OUTPUT / f"item-{pid.replace('::', '-')}.json"
 if not item_path.exists():
 save_json(item_path, item)
 existing[pid] = item

 if valid:
 valid_count += 1

 save_summary(existing, PENDING_IDS, usage_cumulative, inputs_map)
 print(f" -> valid={valid}, label={item.get('label')}, usage={usage}", flush=True)

 if limit == 2 and valid_count >= 2:
 print("Pilot complete: 2 valid results. Auto-bulk allowed.", flush=True)

 print(f"Done. {valid_count}/{len(pending_packets)} valid.", flush=True)
 save_summary(existing, PENDING_IDS, usage_cumulative, inputs_map)

if __name__ == "__main__":
 main()
