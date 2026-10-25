"""Mechanical audit of the full semantic edition and raw judge provenance."""
import hashlib
import json
from collections import Counter
from tokenizers import Tokenizer
from tools.data.full_semantic_audit import ROOT,PARENT,adjudicate
from tools.data.repair_reranker_dataset import TOKENIZER,CORPUS,audit_pair,runtime_text_function
from tools.data.verify_reranker_negatives import visible_passage,accepts_negative


def main():
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    lines=lambda p:[json.loads(l) for l in p.read_text(encoding='utf-8').splitlines()]
    errors=[];manifest=read(ROOT/'frozen-manifest.json')
    for name,digest in manifest.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:errors.append('hash:'+name)
    original={p['id']:p for p in lines(PARENT/'corrected-v1/draft.jsonl')}
    out=lines(ROOT/'frozen-draft.jsonl');ns=lines(ROOT/'frozen-negatives.jsonl');state=read(ROOT/'state.json')
    effective=read(ROOT/'effective-reviews.json')
    rawrefs={e['raw'] for e in effective.values()}|{e['raw'] for e in state['duplicates'].values()}
    if (ROOT/'cross-state.json').exists():rawrefs|={e['raw'] for e in read(ROOT/'cross-state.json')['groups'].values()}
    for name in rawrefs-set(manifest):errors.append('unlocked_raw_reference:'+name)
    patches={p['id']:p for p in read(ROOT/'approved-fact-repairs.json')} if (ROOT/'approved-fact-repairs.json').exists() else {}
    ds=read(ROOT/'dispositions.json');quarantine=read(ROOT/'quarantine.json')
    inputmanifest=read(ROOT/'input-manifest.json')
    for name,digest in inputmanifest['files'].items():
        if hashlib.sha256((PARENT/'corrected-v1'/name).read_bytes()).hexdigest()!=digest:errors.append('input:'+name)
    ids=[r['id'] for r in out];qids=[r['question']['id'] for r in quarantine]
    if len(ids)!=len(set(ids)) or len(qids)!=len(set(qids)) or set(ids)&set(qids) or set(ids)|set(qids)!=set(original):errors.append('disposition_partition')
    if Counter(d['id'] for d in ds)!=Counter(original.keys()):errors.append('disposition_inventory')
    for d in ds:
        if d['id'] in ids and (d['status']!='accepted_silver' or d['reasons']):errors.append(d['id']+':accepted_disposition')
        if d['id'] in qids and (d['status']!='quarantine' or not d['reasons']):errors.append(d['id']+':quarantine_disposition')
    chunks={c['chunk_id']:c for c in lines(CORPUS)};tok=Tokenizer.from_file(str(TOKENIZER));textfn=runtime_text_function()
    alln={n['id']:n for n in ns}
    if len(alln)!=len(ns):errors.append('duplicate_negative_id')
    used_negative_ids=set()
    for row in out:
        p=dict(original[row['id']]);entry=effective[row['id']];v=entry['verdict'];packet=entry['packet'];decision=adjudicate(packet,v)
        if row['id'] in patches and packet['facts']!=p['required_facts']:
            if packet['facts']!=patches[row['id']]['required_facts']:errors.append(row['id']+':unapproved_fact_change')
            p['required_facts']=patches[row['id']]['required_facts']
        if not decision['positive_pass'] or len(decision['negative_ids'])<2:errors.append(row['id']+':semantic_gate')
        for k in ('query','required_facts','positive_chunk_id','passage','source_group'):
            if row[k]!=p[k]:errors.append(row['id']+':mutated_'+k)
        if packet['query']!=p['query'] or packet['facts']!=p['required_facts'] or packet['positive_visible']!=visible_passage(tok,p['query'],p['passage'])[0]:errors.append(row['id']+':judge_input')
        raw=read(ROOT/entry['raw'])
        if not raw.get('ok') or raw.get('model')!=inputmanifest['model']:errors.append(row['id']+':judge_identity')
        matches=[r for r in raw.get('response',{}).get('reviews',[]) if r.get('id')==row['id']]
        if len(matches)!=1 or matches[0]!=v:errors.append(row['id']+':raw_provenance')
        if p['passage']!=textfn(chunks[p['positive_chunk_id']]) or not audit_pair(tok,p['query'],p['passage'],[f['quote'] for f in p['required_facts']])['all_evidence_visible']:errors.append(row['id']+':positive_source_tokens')
        chosen=[alln[nid] for nid in decision['negative_ids'] if nid in alln]
        if len(chosen)!=len(decision['negative_ids']) or len({n['candidate_passage'] for n in chosen})!=len(chosen):errors.append(row['id']+':negative_inventory')
        if row['negative_ids']!=[n['candidate_chunk_id'] for n in chosen] or row['negative_passages']!=[n['candidate_passage'] for n in chosen]:errors.append(row['id']+':negative_bundle')
        for n in chosen:
            used_negative_ids.add(n['id'])
            fact_hash=hashlib.sha256(json.dumps(row['required_facts'],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
            if n['query_id']!=row['id'] or n['query']!=row['query'] or n['required_facts']!=[f['fact'] for f in row['required_facts']] or n['fact_revision_sha256']!=fact_hash:errors.append(n['id']+':stale_fact_revision')
            nverdict=next(x for x in v['negatives'] if x['id']==n['id'])
            if n['verdict']!=nverdict or not accepts_negative(nverdict) or n['label']!=0:errors.append(n['id']+':negative_label')
            if n['candidate_passage']!=textfn(chunks[n['candidate_chunk_id']]) or n['candidate_passage_visible']!=visible_passage(tok,p['query'],n['candidate_passage'])[0]:errors.append(n['id']+':negative_source_tokens')
            packetnegative=next((x for x in packet['negatives'] if x['id']==n['id']),None)
            if not packetnegative or packetnegative['passage']!=n['candidate_passage_visible']:errors.append(n['id']+':negative_judge_input')
        if row['train_admitted'] is not False:errors.append(row['id']+':unexpected_train_admission')
    if used_negative_ids!=set(alln):errors.append('unreferenced_negative_pairs')
    report={'gate':'PASS' if not errors else 'FAIL','errors':errors,'input':len(original),'accepted':len(out),'quarantined':len(quarantine),'negative_pairs':len(ns),'train_ready':False}
    (ROOT/'integrity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
