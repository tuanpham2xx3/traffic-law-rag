"""Run the 80-case natural-policy benchmark through local 9Router."""
from __future__ import annotations
import argparse, json, sqlite3, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from scripts.benchmark_natural_policy import _cases
from scripts.generate_gold_provisional_9router import parse_router_wire
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig, RETRIEVER_BM25_SAFE_ROUTER
from traffic_rag.query_understanding.situation_parser import parse_situation

SYSTEM = """Bạn là trợ lý RAG pháp luật giao thông Việt Nam. Trả lời tiếng Việt tự nhiên.
Nếu câu hỏi chung hoặc thiếu loại xe/nồng độ/đơn vị, hãy trình bày các trường hợp đã có trong nguồn,
nói rõ dữ kiện còn thiếu chỉ để chốt mức cụ thể, không từ chối chỉ vì thiếu dữ kiện.
Không được bịa. Chỉ dùng evidence được cung cấp. Trả JSON duy nhất:
{\"answer\":\"...\",\"citations\":[\"chunk_id\"],\"needs_clarification\":false}"""

def active_key(path: Path) -> str:
    c=sqlite3.connect(path)
    try:
        row=c.execute("SELECT key FROM apiKeys WHERE isActive=1 ORDER BY createdAt DESC LIMIT 1").fetchone()
    finally: c.close()
    if not row: raise RuntimeError("No active 9Router key")
    return str(row[0])

def ask(url: str, key: str, model: str, question: str, evidence: list[dict]) -> tuple[dict, dict]:
    payload={"model":model,"temperature":0,"response_format":{"type":"json_object"},"messages":[
        {"role":"system","content":SYSTEM},
        {"role":"user","content":json.dumps({"question":question,"evidence":evidence},ensure_ascii=False)}]}
    req=urllib.request.Request(url.rstrip("/")+"/chat/completions",data=json.dumps(payload,ensure_ascii=False).encode(),headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=180) as resp:
        return parse_router_wire(resp.read().decode())

def main() -> int:
    p=argparse.ArgumentParser(); p.add_argument("--router-db",type=Path,default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite")); p.add_argument("--base-url",default="http://127.0.0.1:20128/v1"); p.add_argument("--model",default="ag/gemini-3.8-flash-high"); p.add_argument("--chunks",type=Path,default=Path("data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl")); p.add_argument("--workers",type=int,default=4); p.add_argument("--out",type=Path,default=Path("data/laws/workspace_v2/eval/natural_policy_9router_v1.json")); a=p.parse_args()
    key=active_key(a.router_db); retriever=RuntimeRetriever(RuntimeRetrieverConfig(variant=RETRIEVER_BM25_SAFE_ROUTER,chunks_path=a.chunks,top_k=8)); rows=_cases(); index=retriever.chunks_by_id
    def one(row):
        start=time.perf_counter()
        parsed = parse_situation(row["question"])
        expanded_query = parsed.issues[0].retrieval_query if parsed.issues else row["question"]
        ret=retriever.retrieve(expanded_query); ids=list(ret.get("retrieved_chunk_ids") or [])[:8]; evidence=[{"chunk_id":i,"doc_id":index.get(i,{}).get("doc_id"),"text":index.get(i,{}).get("text")} for i in ids if i in index];
        try: raw,usage=ask(a.base_url,key,a.model,row["question"],evidence); status="ok"
        except Exception as exc: raw={"answer":"","citations":[],"error":str(exc)}; usage={}; status="error"
        return {**row,"policy":"hybrid","status":status,"latency_ms":round((time.perf_counter()-start)*1000,1),"expanded_query":expanded_query,"retrieved_ids":ids,"response":raw,"usage":usage}
    # Exercise the real provider once before starting the worker pool. This
    # prevents an unavailable gateway/model from producing 80 useless errors.
    first = one(rows[0])
    if first["status"] != "ok":
        raise RuntimeError(f"9Router preflight failed: {first['response'].get('error', 'unknown error')}")
    results=[first]
    print(f"1/{len(rows)} (preflight ok)", flush=True)
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futures=[ex.submit(one,row) for row in rows[1:]]
        for f in as_completed(futures): results.append(f.result()); print(f"{len(results)}/{len(rows)}",flush=True)
    results.sort(key=lambda x:x["id"]); a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps({"schema_version":"natural-policy-9router-v1","model":a.model,"case_count":len(results),"results":results},ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); print(json.dumps({"case_count":len(results),"errors":sum(r["status"]!='ok' for r in results),"total_tokens":sum(int((r.get('usage') or {}).get('total_tokens') or 0) for r in results)},ensure_ascii=False)); return 0
if __name__=="__main__": raise SystemExit(main())
