"""Independently verify corrected edition against immutable sources and reviews."""
import hashlib
import json
from tokenizers import Tokenizer
from tools.data.refill_reranker_500 import ROOT
from tools.data.repair_reranker_dataset import TOKENIZER,CORPUS,audit_pair,runtime_text_function
from tools.data.verify_reranker_negatives import accepts_negative,visible_passage
from tools.data.improve_synthetic_pilot import family


def main():
    target=ROOT/'corrected-v1'
    read=lambda path:json.loads(path.read_text(encoding='utf-8'))
    lines=lambda path:[json.loads(l) for l in path.read_text(encoding='utf-8').splitlines()]
    parents={p['id']:p for p in lines(ROOT/'positive_candidates.jsonl')}
    draft=lines(target/'draft.jsonl');negatives=lines(target/'negatives.jsonl')
    reviews={n['id']:n for n in read(target/'fact-rejudgments.json')['pairs']}
    corpus={c['chunk_id']:c for c in lines(CORPUS)}
    original=read(ROOT/'negative-state.json')['rows']
    changes={c['id']:c for c in read(target/'fact-changes.json')}
    groups=read(ROOT.parent/'synthetic-500-20261025/split-manifest.json')['groups']
    trainfamilies={f for g in groups if g['split']=='train' for f in g['families']}
    tok=Tokenizer.from_file(str(TOKENIZER));textfn=runtime_text_function();errors=[]
    summary=read(target/'summary.json')
    for key,path in [('source_sha256',ROOT/'positive_candidates.jsonl'),('corpus_sha256',CORPUS),('tokenizer_sha256',TOKENIZER)]:
        if summary[key]!=hashlib.sha256(path.read_bytes()).hexdigest():errors.append(key+':changed')
    for name,digest in read(target/'manifest.json').items():
        if hashlib.sha256((target/name).read_bytes()).hexdigest()!=digest:errors.append(name+':hash')
    if len(draft)!=498 or len({p['id'] for p in draft})!=498:errors.append('query_inventory')
    for p in draft:
        ancestor=parents[p['id']]
        if any(p[k]!=ancestor[k] for k in ['query','passage','positive_chunk_id','source_group']):errors.append(p['id']+':source_or_query_changed')
        if p['id'] in changes:
            if p['required_facts']!=changes[p['id']]['new_facts']:errors.append(p['id']+':fact_revision')
        elif p['required_facts']!=ancestor['required_facts']:errors.append(p['id']+':unreviewed_fact_change')
        if not audit_pair(tok,p['query'],p['passage'],[f['quote'] for f in p['required_facts']])['all_evidence_visible']:errors.append(p['id']+':positive_tokens')
        if p['passage']!=textfn(corpus[p['positive_chunk_id']]):errors.append(p['id']+':positive_source')
        ns=[n for n in negatives if n['query_id']==p['id']]
        if len(ns)<2 or len({n['candidate_passage'] for n in ns})!=len(ns):errors.append(p['id']+':negative_diversity')
        if p['negative_ids']!=[n['candidate_chunk_id'] for n in ns] or p['negative_passages']!=[n['candidate_passage'] for n in ns]:errors.append(p['id']+':bundle_mismatch')
        for n in ns:
            if n['required_facts']!=[f['fact'] for f in p['required_facts']] or not accepts_negative(n['verdict']) or n['label']!=0 or n['verified_negative'] is not True:errors.append(n['id']+':fact_or_label')
            if family(n['candidate_chunk_id']) not in trainfamilies:errors.append(n['id']+':heldout')
            text=textfn(corpus[n['candidate_chunk_id']])
            if text!=n['candidate_passage'] or visible_passage(tok,p['query'],text)!=(n['candidate_passage_visible'],n['pair_tokens'],n['visible_char_end']):errors.append(n['id']+':source_tokens')
            if p['id'] in changes:
                if n!=reviews[n['id']]:errors.append(n['id']+':review_provenance')
                packet={'query':n['query'],'facts':n['required_facts'],'visible':n['candidate_passage_visible']}
                if hashlib.sha256(json.dumps(packet,ensure_ascii=False,sort_keys=True).encode()).hexdigest()!=n['review_packet_sha256']:errors.append(n['id']+':packet_hash')
            elif n!=original[n['id']]:errors.append(n['id']+':ancestor_label_changed')
    report={'gate':'PASS' if not errors else 'FAIL','errors':errors,'queries':len(draft),'negatives':len(negatives),'train_ready':False,'scope':'Mechanical integrity and explicit review provenance; no exhaustive semantic certification.'}
    (target/'integrity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
