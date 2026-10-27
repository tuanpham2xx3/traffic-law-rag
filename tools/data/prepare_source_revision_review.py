"""Prepare a fresh Silver rejudge revision from conservative corrected sources."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.coverage_campaign import digest, write
from tools.data.repair_reranker_dataset import TOKENIZER, audit_pair, runtime_text_function
from tools.data.coverage_scope_review import build_packets, PROMPT

BASE=Path('reports/reranker-ready-20261025/semantic-audit-v1')
OLD=Path('reports/reranker-coverage-20261026')
CORRECTION=Path('reports/reranker-source-correction-20261027')
OUT=Path('reports/reranker-rejudge-20261027')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def lines(path):return [json.loads(s) for s in Path(path).read_text(encoding='utf-8').splitlines() if s.strip()]
def jsonl(path,rows):path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')


def verify_outputs(root):
    root=Path(root)
    for name,h in read(root/'manifest.json')['outputs'].items():
        if sha(root/name)!=h:raise ValueError('candidate_output_changed:'+name)


def rebind_positive(old,chunk,group,textfn):
    row={k:old[k] for k in ('id','query','answer','required_facts','topic','style','query_stage') if k in old}
    row.update(positive_chunk_id=chunk['chunk_id'],doc_id=chunk['doc_id'],passage=textfn(chunk),
        source_group=group,prior_record_sha256=digest(old),prior_positive_chunk_id=old['positive_chunk_id'],
        source_sha256=hashlib.sha256(textfn(chunk).encode()).hexdigest(),
        fact_revision_sha256=digest(old['required_facts']),train_admitted=False,
        edition='corrected-source-rejudge-v1',
        source_locator={k:chunk.get(k) for k in ('source_md','source_pdf','page_start','page_end')})
    return row


def prepare(out=OUT):
    out=Path(out)
    if out.exists():raise FileExistsError('Immutable review edition already exists')
    relation=CORRECTION/'relations-v2'
    verify_outputs(CORRECTION/'candidate-v5')
    manifest=read(relation/'manifest.json')
    for field in ('inputs','code'):
        for name,h in manifest[field].items():
            if sha(name)!=h:raise ValueError('relation_input_changed:'+name)
    for name,h in manifest['outputs'].items():
        if sha(relation/name)!=h:raise ValueError('relation_output_changed:'+name)
    if read(relation/'summary.json')['gate']!='PASS_CONSERVATIVE_RELATIONS_FOR_REJUDGE':raise ValueError('relation_gate')
    corpus_path=CORRECTION/'candidate-v5/source-corpus.candidate.jsonl'
    corpus=lines(corpus_path);byid={r['chunk_id']:r for r in corpus}
    decisions={r['chunk_id']:r for r in read(relation/'chunk-decisions.json')}
    original=lines(BASE/'frozen-draft.jsonl')+lines(OLD/'positives-new.jsonl')
    preflight={r['id']:r for r in read(CORRECTION/'candidate-v5/rejudge-preflight.json')['records']}
    manual={r['id']:r for r in read(CORRECTION/'four-mapping-review.json')['records']}
    veto={r['id'] for p in OLD.glob('*-codex-review.json') for r in read(p)['decisions']
          if r.get('verdict')!='PASS_SOURCE_RELATIVE'}
    tokenizer=Tokenizer.from_file(str(TOKENIZER));textfn=runtime_text_function()
    positives=[];quarantine=[]
    for old in original:
        qid=old['id'];record=preflight[qid];destinations=record['destinations']
        if qid in manual:
            if qid=='s500_0394':
                quarantine.append({'id':qid,'reason':'confirmed_corrected_family_intersects_frozen_gold; split facts also need multiple positives','prior_record_sha256':digest(old)});continue
            destinations=manual[qid]['proposed_destinations']
        ids=[d.get('chunk_id') for d in destinations]
        if len(ids)!=1 or ids[0] not in byid:
            quarantine.append({'id':qid,'reason':'ambiguous_or_missing_destination','proposed_ids':ids});continue
        sid=ids[0];decision=decisions[sid]
        if not decision['eligible_for_rejudge_only']:
            quarantine.append({'id':qid,'reason':'source_not_eligible_for_rejudge','source_decision':decision});continue
        if qid in veto:
            quarantine.append({'id':qid,'reason':'prior_Codex_nonPASS_not_overridden_by_LLM','prior_record_sha256':digest(old)});continue
        row=rebind_positive(old,byid[sid],decision['component_id'],textfn)
        row['token_audit']=audit_pair(tokenizer,row['query'],row['passage'],[f['quote'] for f in row['required_facts']])
        if not row['token_audit']['all_evidence_visible']:
            quarantine.append({'id':qid,'reason':'quote_not_visible_in_actual_384_pair','token_audit':row['token_audit']});continue
        positives.append(row)
    if not positives:raise ValueError('Empty source-rejudge queue')
    packets=build_packets(positives,corpus,tokenizer,textfn)
    out.mkdir(parents=True)
    jsonl(out/'positives-new.jsonl',positives)
    inventory=[]
    for sid,d in decisions.items():
        if not d['eligible_for_rejudge_only']:continue
        c=byid[sid]
        inventory.append({'source_id':sid,'chunk_id':sid,'doc_id':c['doc_id'],'status':'structural_pending_semantic',
            'split':'train','source_group':d['component_id'],'runtime_passage':textfn(c),'source_revision':sha(corpus_path),
            **{k:c.get(k) for k in ('source_md','source_pdf','page_start','page_end')}})
    jsonl(out/'source-inventory.jsonl',inventory)
    write(out/'quarantine-input.json',quarantine)
    write(out/'scope-packets.prepared.json',packets)
    # Fresh campaign authorized by the user's continuation; no old receipt/counter reset.
    write(out/'budget.json',{'request_limit':1000,'reported_token_limit':12000000,'model':'ag/gemini-3.8-flash-high',
        'timeout_seconds':600,'workers':2,'attempts_per_packet':2,'consecutive_failure_stop':3,
        'old_campaign_budget_unchanged':True,'scope':'Rejudge this corrected-source queue, negatives and finite semantic neighbors only; no generation/training/deployment.'})
    inputs=[corpus_path,relation/'manifest.json',relation/'summary.json',relation/'chunk-decisions.json',
            relation/'family-decisions.json',CORRECTION/'four-mapping-review.json',TOKENIZER,
            CORRECTION/'candidate-v5/manifest.json',CORRECTION/'candidate-v5/rejudge-preflight.json',
            CORRECTION/'candidate-v5/chunk-mapping.json',
            BASE/'frozen-draft.jsonl',OLD/'positives-new.jsonl',out/'positives-new.jsonl',out/'source-inventory.jsonl',
            *sorted(OLD.glob('*-codex-review.json'))]
    inputs.extend(Path(row['path']) for row in manifest['gold_inputs'])
    write(out/'admission-gate.json',{'gate':'PASS_CONSERVATIVE_RELATIONS_FOR_REJUDGE','train_admitted':0,
        'old_source_hold_retained':True,'inputs':{str(p):sha(p) for p in inputs}})
    result={'gate':'PREPARED_REJUDGE_ONLY','original_queries':len(original),'queries':len(positives),
        'baseline':sum(p['id'].startswith('s500_') for p in positives),'new':sum(not p['id'].startswith('s500_') for p in positives),
        'quarantined':len(quarantine),'reasons':dict(Counter(q['reason'] for q in quarantine)),
        'source_pool':len(inventory),'scope_minimum_requests':(len(positives)+2)//3,
        'scope_payload_bytes':sum(len(json.dumps(p,ensure_ascii=False).encode()) for p in packets.values()),
        'train_admitted':0,'api_requests':0,'limits':'Silver review queue only. Conservative exclusions are not wrong-answer counts; no current-law or independent evaluation certification.'}
    write(out/'prepare-summary.json',result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=OUT)
    print(json.dumps(prepare(parser.parse_args().out),ensure_ascii=False))
