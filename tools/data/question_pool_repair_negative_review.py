"""Current root-approved repair negatives: Gemini Silver, no TRAIN admission."""
import json,hashlib
from pathlib import Path
from collections import Counter
from tools.data.question_pool_campaign import rows,digest,sha
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.question_pool_semantic_review import BoundedClient,capture,write
from tools.data.question_pool_negative_review import adjudicate_negative
from tools.data.question_pool_proposition_pilot import safe_sender
from tools.data.question_pool_gemini_repair_worker import provider_lock,POLICY
from tools.data.verify_reranker_negatives import PROMPT,accepts_negative

def project(job):
    return {'id':job['id'],'query':job['query'],'required_facts':job['required_facts'],
        'candidate_doc_id':job['candidate_source'].get('chunk_id',(job['candidate_source'].get('chunk_ids') or ['unknown'])[0]).split('::')[0],
        'candidate_passage_visible':job['candidate_passage_visible'],
        'fact_revision_sha256':job['fact_revision_sha256'],'parent_positive_revision_sha256':job.get('positive_repair_sha256',job.get('parent_positive_packet_sha256')),
        'candidate_source_sha256':digest(job['candidate_source'])}

def strict_negative(packet,result):
    decision=adjudicate_negative(packet,result)
    if decision['verified_negative'] and not accepts_negative(result):
        return {**decision,'verified_negative':False,'label':'unlabeled'}
    return decision

def prepare(root):
    folder=root/'reports/question-pool-repair-negative-jobs-v1'
    if errors:=verify_manifest(root,folder):raise ValueError(errors)
    jobs=rows(folder/'jobs.jsonl');manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    ten=root/'reports/question-pool-semantic-repair-drafts-v1'
    forty=root/'reports/question-pool-independent-positive-audit-v1/repair-wave-v5'
    parents={p['id']:p for p in rows(ten/'repair-drafts.jsonl')+json.loads((forty/'drafts.json').read_text(encoding='utf-8'))}
    reviews={p['id']:p for p in json.loads((ten/'root-independent-review.json').read_text(encoding='utf-8'))['reviews']+json.loads((forty/'root-independent-acceptance.json').read_text(encoding='utf-8'))['reviews']}
    tokenizer_path=next(Path(p) for p in manifest['inputs'] if p.endswith('tokenizer.json'))
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(tokenizer_path));tokhash=sha(tokenizer_path)
    for j in jobs:
        parent=parents[j['query_id']];review=reviews[j['query_id']]
        assert review['positive_pass'] is True and review['reviewer']=='Codex /root'
        assert review['fact_revision_sha256']==j['fact_revision_sha256']==parent['fact_revision_sha256']
        assert j['positive_repair_sha256']==digest(parent)
        assert j['query']==parent['query'] and j['required_facts']==[f['fact'] for f in parent.get('facts',parent.get('required_facts'))]
        assert j['candidate_source']['split']=='train'
        assert j['tokenizer_sha256']==tokhash
        c=capture(tok,j['query'],j['candidate_source']['passage'])
        assert c['positive_visible']==j['candidate_passage_visible'] and c['pair_tokens']==j['pair_tokens'] and c['query_complete'] is True
        assert sha_text(j['candidate_passage_visible'])==j['candidate_visible_sha256']
        assert digest({k:v for k,v in j.items() if k!='packet_sha256'})==j['packet_sha256']
    assert len(jobs)==114 and len({j['query_id'] for j in jobs})==57
    return jobs,folder

def sha_text(value):return hashlib.sha256(value.encode()).hexdigest()

def prepare_historical(root):
    folder=root/'reports/question-pool-historical-negative-jobs-v1'
    if errors:=verify_manifest(root,folder):raise ValueError(errors)
    jobs=rows(folder/'jobs.jsonl');manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    tokenizer_path=next(Path(p) for p in manifest['inputs'] if p.endswith('tokenizer.json'))
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(tokenizer_path))
    originals={p['id']:p for p in rows(root/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl')}
    for j in jobs:
        p=originals[j['query_id']]
        assert j['parent_positive_packet_sha256']==p['packet_sha256'] and j['query']==p['query']
        assert j['fact_revision_sha256']==p['fact_revision_sha256'] and j['required_facts']==[f['fact'] for f in p['facts']]
        assert j['candidate_source']['split']=='train' and j['candidate_source']['protected'] is False
        assert j['historical_review_proof']['historical_review_verified'] is True
        assert all(sha(Path(v['path']))==v['sha256'] for v in j['historical_review_proof'].get('proofs',[]))
        capture_now=capture(tok,j['query'],j['candidate_passage_visible'])
        assert capture_now['query_complete'] and capture_now['positive_visible']==j['candidate_passage_visible'] and capture_now['pair_tokens']==j['pair_tokens']
        assert sha_text(j['candidate_passage_visible'])==j['candidate_visible_sha256'] and j['tokenizer_sha256']==sha(tokenizer_path)
        assert digest({k:v for k,v in j.items() if k!='packet_sha256'})==j['packet_sha256']
    assert len(jobs)==266 and len({j['query_id'] for j in jobs})==115
    return jobs,folder

def run(historical=False):
    root=Path.cwd();jobs,folder=prepare_historical(root) if historical else prepare(root)
    prefix='historical' if historical else 'repair'
    out=root/('reports/question-pool-'+prefix+'-negative-review-v1');out.mkdir(exist_ok=False)
    budgetroot=root/'reports/question-pool-semantic-review-v1';rawfolder=budgetroot/(prefix+'-negatives-v1');rawfolder.mkdir(exist_ok=False)
    packets=[project(j) for j in jobs];batches=[packets[i:i+4] for i in range(0,len(packets),4)]
    prior=[json.loads(p.read_text(encoding='utf-8')) for p in budgetroot.rglob('*.request.json')]
    reserve=sum(len((PROMPT+json.dumps(b,ensure_ascii=False)).encode())+8024 for b in batches)
    assert len(prior)+len(batches)<=500 and sum(p['reservation'] for p in prior)+reserve<=15000000
    write(out/'packets.json',packets);write(out/'preflight.json',{'jobs':len(jobs),'queries':len({j['query_id'] for j in jobs}),'planned_calls':len(batches),'prior_calls':len(prior),'total_reservation':sum(p['reservation'] for p in prior)+reserve,'policy':POLICY})
    client=BoundedClient(rawfolder,'ag/gemini-3-flash',budget_root=budgetroot,send=safe_sender(rawfolder),policy=POLICY)
    entries=[]
    for batch in batches:
        prompt=PROMPT+json.dumps(batch,ensure_ascii=False)
        with provider_lock(budgetroot):raw,name=client.request(prompt)
        rawpath=rawfolder/(name+'.json');values=raw.get('response',{}).get('verdicts',[]) if isinstance(raw.get('response'),dict) else []
        for p in batch:
            found=[v for v in values if isinstance(v,dict) and v.get('id')==p['id']];v=found[0] if len(found)==1 else None
            entries.append({'id':p['id'],'packet_sha256':digest(p),'fact_revision_sha256':p['fact_revision_sha256'],
              'verdict':v,'decision':strict_negative(p,v),'reviewer':'9router/ag/gemini-3-flash',
              'raw':str(rawpath),'raw_sha256':sha(rawpath),'request':str(rawpath.with_name(rawpath.stem+'.request.json')),
              'prompt_sha256':sha_text(prompt),'batch_ids':[v['id'] for v in batch]})
        write(out/'results.json',{'reviews':entries,'train_admitted':False,'independent_review_pending':True})
        print(json.dumps({'reviewed':len(entries),'negative':sum(e['decision']['verified_negative'] for e in entries)}),flush=True)
        if raw.get('ok') is not True:write(out/'stop.json',{'reason':'provider_failed','raw':str(rawpath)});break
    counts=Counter()
    seen={}
    byid={e['id']:e for e in entries}
    for j in jobs:
        if byid.get(j['id'],{}).get('decision',{}).get('verified_negative'):
            seen.setdefault(j['query_id'],set()).add(j['candidate_visible_sha256'])
    summary={'jobs':len(jobs),'reviewed':len(entries),'schema_valid':sum(e['decision']['schema_valid'] for e in entries),
        'labels':dict(Counter(e['decision']['label'] for e in entries)),'queries_with_two_negatives':sum(len(v)>=2 for v in seen.values()),
        'deficit_query_ids':[q for q in sorted({j['query_id'] for j in jobs}) if len(seen.get(q,set()))<2],
        'train_admitted':False,'independent_review_pending':True,'calls':len(list(rawfolder.glob('*.request.json')))}
    write(out/'summary.json',summary)
    write(out/'manifest.json',{'inputs':{str(folder/'manifest.json'):sha(folder/'manifest.json'),str(folder/'jobs.jsonl'):sha(folder/'jobs.jsonl')},
      'outputs':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'raw_receipts':{str(p):sha(p) for p in rawfolder.iterdir() if p.is_file()}})
    print(json.dumps(summary))

if __name__=='__main__':
    import sys
    run('--historical' in sys.argv)
