"""Reconstruct and verify first-pass author inputs from frozen deterministic allocation."""
import hashlib
import json
from collections import Counter

from tools.data.synthetic_500 import AUTHOR, ROOT, prepare, schema_errors, select_source
from tools.data.improve_synthetic_pilot import CHECKS, normalize


def main():
    state=json.loads((ROOT/'state.json').read_text(encoding='utf-8'))
    frozen,candidates,gold=prepare()
    original_ids={cid for g in frozen['groups'] if g['split']=='train' for cid in g['chunk_ids']}
    candidates=[s for s in candidates if s['chunk_id'] in original_ids]
    canary=[state['rows'][s['id']] for s in state['slots'][:50]]
    source_uses=Counter(r['source']['chunk_id'] for r in canary)
    family_uses=Counter(r['source']['family'] for r in canary)
    jobs=[]
    for slot in state['slots'][50:]:
        source=select_source(slot['topic'],candidates,source_uses,family_uses,slot['kind'])
        if source is None:raise RuntimeError('allocation_cannot_be_reconstructed')
        source=dict(source);source.update(slot);jobs.append(source)
        source_uses[source['chunk_id']]+=1;family_uses[source['family']]+=1
    # Every reconstructed batch must hash to an existing model response. This
    # prevents silently substituting today's allocation for an older dispatch.
    reviews={}
    for p in ROOT.glob('judge-r1-*.json'):
        response=json.loads(p.read_text(encoding='utf-8'))
        if response['ok']:
            for row in response['response'].get('reviews',[]):
                if int(row['id'].split('_')[-1])>50:reviews[row['id']]=row
    rows=[];batches=0
    for offset in range(0,len(jobs),8):
        batch=jobs[offset:offset+8]
        prompt=AUTHOR+json.dumps(batch,ensure_ascii=False)
        name='author-r1-'+hashlib.sha256(prompt.encode()).hexdigest()[:16]+'.json'
        path=ROOT/name
        if not path.exists():raise RuntimeError('dispatch_hash_not_verified:'+name)
        wire=json.loads(path.read_text(encoding='utf-8'));batches+=1
        cases={c['id']:c for c in wire.get('response',{}).get('cases',[])} if wire['ok'] else {}
        for source in batch:
            case=cases.get(source['id'],{});errors=schema_errors(case,source)
            judge=reviews.get(source['id'],{})
            if not all(judge.get(k) is True for k in CHECKS+('distinct_from_gold',)):errors.append('judge_not_passed_or_no_completed_response')
            rows.append({'id':source['id'],'source':source,'author_response':name,
                         'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
                         'case':case,'first_review':judge,'pre_dedup_errors':errors})
    seen={normalize(r['case']['question']) for r in canary}
    gold_exact={normalize(g['question']) for g in gold}
    kept=0
    for row in rows:
        q=normalize(row['case'].get('question',''))
        if not row['pre_dedup_errors'] and q not in seen and q not in gold_exact:
            kept+=1;seen.add(q)
    with (ROOT/'first-pass-ledger.jsonl').open('w',encoding='utf-8') as handle:
        for row in rows:handle.write(json.dumps(row,ensure_ascii=False)+'\n')
    report={'reconstructed_author_batches_verified_by_prompt_hash':batches,'full_first_pass_slots':len(rows),
            'canary_accepted_at_full_start':len(canary),'first_pass_accepted_including_canary':kept+len(canary),
            'historical_terminal_count_observed_in_console':469,
            'count_matches_observation':kept+len(canary)==469,
            'notes':'First-pass pre-dedup decisions come from original r1 judge responses. Identical-question winner IDs can depend on batch completion order; total count is invariant here.'}
    (ROOT/'first-pass-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report))
    if not report['count_matches_observation']:raise SystemExit(1)


if __name__=='__main__':main()
