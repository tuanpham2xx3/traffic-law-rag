"""Corrected-source author/judge adapter; no training admission or hidden API run."""
from __future__ import annotations
import argparse
import hashlib,json,os
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from tokenizers import Tokenizer
from tools.data import coverage_expansion as protocol
from tools.data.coverage_slots import build_slots
from tools.data.improve_synthetic_pilot import normalize,gold_inventory
from tools.data.prepare_source_revision_review import CORRECTION,OUT as REJUDGE,BASE as OLD_BASE,OLD,read,lines,jsonl,sha
from tools.data.prepare_corrected_coverage_wave import verify_baseline
from tools.data.run_corrected_coverage_qualification import audit as audit_qualification
from tools.data.coverage_campaign import digest,write,lock_json
from tools.data.revision_review_client import RevisionClient
from tools.data.repair_reranker_dataset import TOKENIZER

ROOT=Path('reports/reranker-expansion-20261028/qualification-v1')
BASELINE=REJUDGE/'scope-v2/freeze-v1/frozen-draft.jsonl'
CORPUS=CORRECTION/'candidate-v5/source-corpus.candidate.jsonl'
ORIGINAL_NEIGHBOR_POOL=protocol._neighbor_pool


def select_slots(slots,records,accepted_final,baseline_count,max_slots):
    if type(accepted_final) is not int or accepted_final<0:raise ValueError('invalid accepted_final')
    remaining=max(0,550-baseline_count-accepted_final)
    if not remaining:return []
    pending=[s for s in slots if records.get(s['slot_id'],{}).get('status') not in ('accepted_positive','quarantine')]
    room=max(0,320-len(records));selected=[]
    for slot in pending:
        if slot['slot_id'] not in records:
            if not room:continue
            room-=1
        selected.append(slot)
        if len(selected)>=min(max_slots,remaining):break
    if not selected and pending and len(records)>=320:raise ValueError('attempt_cap320')
    return selected


def require_pilot_review(records,review):
    if not isinstance(review,dict) or review.get('reviewer')!='Codex' or review.get('gate')!='PASS_PILOT_FULL_REVIEW':
        raise ValueError('STOP_PILOT_REVIEW_REQUIRED')
    ds=review.get('decisions',[])
    if len(ds)!=len(records) or {d.get('id') for d in ds}!=set(records):raise ValueError('pilot_review_ids_incomplete')
    for d in ds:
        if d.get('slot_sha256')!=records[d['id']]['slot_sha256']:raise ValueError('pilot_review_revision_changed')
        if type(d.get('accepted')) is not bool or not isinstance(d.get('reason'),str) or not d['reason'].strip():raise ValueError('pilot_review_schema')
        positive=records[d['id']].get('positive')
        if positive is not None and d.get('positive_sha256')!=digest(positive):raise ValueError('pilot_positive_revision_changed')
    if not records or sum(d['accepted'] for d in ds)/len(records)<.8:raise ValueError('STOP_PILOT_BELOW80_PERCENT')


def prepare(root=ROOT):
    root=Path(root);audit_qualification(root);baseline=verify_baseline(BASELINE,False)
    if baseline.get('provisional'):raise ValueError('frozen_baseline_required')
    stage=root/'generation-stage'
    if stage.exists():raise FileExistsError('Generation edition already exists; audit/resume, never overwrite prepare')
    atoms=lines(root/'atoms.jsonl');inventory=lines(root/'source-inventory.jsonl');base=lines(BASELINE)
    # Previous quarantined attempts still prevent exact fact/quote recycling;
    # their source counts do not consume the current accepted baseline caps.
    prior=lines(OLD_BASE/'frozen-draft.jsonl')+lines(OLD/'positives-new.jsonl')
    facts={normalize(f['fact']) for p in prior for f in p['required_facts']}
    quotes={normalize(f['quote']) for p in prior for f in p['required_facts']}
    eligible=[a for a in atoms if normalize(a['fact']) not in facts and normalize(a['quote']) not in quotes]
    gold,_,gold_inputs=gold_inventory()
    expected={str(Path(r['path'])):r['sha256'] for r in read(CORRECTION/'relations-v2/manifest.json')['gold_inputs']}
    if {str(Path(r['path'])):r['sha256'] for r in gold_inputs}!=expected:raise ValueError('Gold inventory changed')
    for name,h in expected.items():
        if sha(name)!=h:raise ValueError('Gold input changed')
    slots,report=build_slots(eligible,inventory,base,gold,200)
    pseudo=[{'id':s['slot_id'],'positive_chunk_id':s['source_id'],'query':'','required_facts':s['facts'],'style':s['style']} for s in slots]
    extra,extra_report=build_slots(eligible,inventory,base+pseudo,gold,120)
    slots+=extra
    if len({s['slot_id'] for s in slots})!=len(slots):raise ValueError('duplicate_slot_ids')
    stage.mkdir();jsonl(stage/'source-inventory.jsonl',inventory);write(stage/'slots-all.json',slots)
    # Add all prior attempted questions to comparison examples (not evidence).
    for s in slots:
        known={n['id'] for n in s.get('existing_neighbors',[])}
        s['existing_neighbors'] += [{'id':p['id'],'query':p['query'],'required_facts':p['required_facts']} for p in prior
            if p['source_group']==s['source_group'] and p['id'] not in known]
    write(stage/'slots-all.json',slots)
    (stage/'budget.json').write_bytes((root/'budget.json').read_bytes())
    write(stage/'billing.json',{'root':str(root)})
    gate=read(root/'admission-gate.json');gate['inputs'].update({str(stage/'slots-all.json'):sha(stage/'slots-all.json'),str(BASELINE):sha(BASELINE),
        str(root/'qualification-manifest.json'):sha(root/'qualification-manifest.json'),str(root/'atoms.jsonl'):sha(root/'atoms.jsonl')})
    write(stage/'admission-gate.json',gate)
    paths=[stage/'slots-all.json',stage/'source-inventory.jsonl',BASELINE,CORPUS,TOKENIZER,root/'qualification-manifest.json']
    result={'gate':'PREPARED_PILOT20_ONLY','baseline_queries':len(base),'needed_final_new':max(0,550-len(base)),
        'slots':len(slots),'attempt_cap':320,'pilot_size':min(20,len(slots)),'train_admitted':0,'api_requests':0,
        'capacity_gate':'ENOUGH_STRUCTURAL_SLOTS_NOT_SEMANTIC_GUARANTEE' if len(slots)>=550-len(base) else 'STOP_NOT_MET_STRUCTURAL_CAPACITY',
        'initial_dispositions':report['disposition_counts'],'extra_dispositions':extra_report['disposition_counts']}
    write(stage/'prepare-summary.json',result)
    code=[Path(__file__),Path(protocol.__file__),Path('tools/data/coverage_slots.py'),Path('tools/data/revision_review_client.py'),
          Path('tools/data/repair_reranker_dataset.py'),Path('traffic_rag/runtime/onnx_reranker.py')]
    write(stage/'prepared-manifest.json',{'inputs':{str(p):sha(p) for p in paths},'code':{str(p):sha(p) for p in code},'train_admitted':0})
    return result


def configure(root):
    root=Path(root);stage=root/'generation-stage';client=RevisionClient(stage)
    protocol.ROOT=stage;protocol.BASE=BASELINE.parent;protocol.CORPUS=CORPUS
    prior=lines(OLD_BASE/'frozen-draft.jsonl')+lines(OLD/'positives-new.jsonl')
    protocol._neighbor_pool=lambda base,records:ORIGINAL_NEIGHBOR_POOL(prior+base,records)
    def request(prompt,kind,attempt=0):
        result,prov=client.request(prompt,kind,attempt)
        path=stage/prov['raw']
        return result,{**prov,'raw_sha256':sha(path) if path.exists() else None,
            'receipt_sha256':sha(path.with_suffix('.request.json'))}
    protocol.campaign=SimpleNamespace(ROOT=stage,BASE=BASELINE.parent,TOPICS={'sanctions','registration','inspection','traffic_rules','road_infrastructure','fees','license_points'},
        digest=digest,write=write,request=request)
    return client,stage


def verify_prepared(stage):
    prepared=read(stage/'prepared-manifest.json')
    for field in ('inputs','code'):
        for name,h in prepared[field].items():
            if sha(name)!=h:raise ValueError('generation_dependency_changed:'+name)


def inside_raw(stage,provenance):
    path=(stage/provenance['raw']).resolve()
    if not path.is_relative_to((stage/'raw').resolve()):raise ValueError('generation_raw_path_escape')
    return path


def validate_raw(root=ROOT):
    root=Path(root);client,stage=configure(root);client.check_gate();verify_prepared(stage)
    slots={s['slot_id']:s for s in read(stage/'slots-all.json')};state=read(stage/'generation-state.json')
    tokenizer=Tokenizer.from_file(str(TOKENIZER));accepted=[]
    for qid,record in state['records'].items():
        slot=slots[qid]
        if record['slot_sha256']!=digest(slot):raise ValueError('slot_revision_changed')
        good=None
        for attempt,entry in record['attempts'].items():
            ap=entry.get('author_provenance');rawpath=inside_raw(stage,ap);receipt=read(rawpath.with_suffix('.request.json'))
            if not receipt['prompt'].startswith(protocol.AUTHOR):raise ValueError('author_provenance')
            if ap.get('raw_sha256')!=sha(rawpath) or ap.get('receipt_sha256')!=sha(rawpath.with_suffix('.request.json')):raise ValueError('author_raw_bytes_changed')
            if receipt.get('model')!=client.config['model'] or read(rawpath).get('model')!=client.config['model']:raise ValueError('author_model_changed')
            if receipt['prompt_sha256']!=hashlib.sha256(receipt['prompt'].encode()).hexdigest() or ap['prompt_sha256']!=receipt['prompt_sha256']:raise ValueError('author_prompt_changed')
            packet=next(p for p in json.loads(receipt['prompt'][len(protocol.AUTHOR):]) if p['id']==qid)
            if digest(packet)!=entry['author_packet_sha256']:raise ValueError('author_packet_changed')
            raw=read(rawpath);case=protocol.extract_unique(raw.get('response',{}),'cases',{p['id'] for p in json.loads(receipt['prompt'][len(protocol.AUTHOR):])}).get(qid) if raw.get('ok') else None
            if case!=entry['case']:raise ValueError('author_case_not_raw')
            errors,tokencheck=protocol.validate_case(slot,case,tokenizer)
            if tokencheck!=entry['token_audit']:raise ValueError('token_audit_changed')
            if errors:continue
            if 'judge_provenance' not in entry:continue
            jp=entry['judge_provenance'];jrpath=inside_raw(stage,jp);jreceipt=read(jrpath.with_suffix('.request.json'));jr=read(jrpath)
            if jp.get('raw_sha256')!=sha(jrpath) or jp.get('receipt_sha256')!=sha(jrpath.with_suffix('.request.json')):raise ValueError('judge_raw_bytes_changed')
            if jreceipt.get('model')!=client.config['model'] or jr.get('model')!=client.config['model']:raise ValueError('judge_model_changed')
            if not jreceipt['prompt'].startswith(protocol.JUDGE):raise ValueError('judge_prefix_changed')
            if jreceipt['prompt_sha256']!=hashlib.sha256(jreceipt['prompt'].encode()).hexdigest() or jp['prompt_sha256']!=jreceipt['prompt_sha256']:raise ValueError('judge_prompt_changed')
            jpacket=next(p for p in json.loads(jreceipt['prompt'][len(protocol.JUDGE):]) if p['id']==qid)
            if jpacket!=entry['judge_packet']:raise ValueError('judge_packet_changed')
            visible,tokens,end=protocol.visible_passage(tokenizer,case['query'],slot['runtime_passage'])
            if jpacket['source_visible']!=visible or jpacket['pair_tokens']!=tokens:raise ValueError('judge_actualquery_visible_changed')
            verdict=protocol.extract_unique(jr.get('response',{}),'reviews',{p['id'] for p in json.loads(jreceipt['prompt'][len(protocol.JUDGE):])}).get(qid) if jr.get('ok') else None
            if verdict!=entry.get('judge_verdict'):raise ValueError('judge_verdict_not_raw')
            if not protocol.validate_judgment(slot,case,verdict):good=entry
        if record['status']=='accepted_positive':
            if good is None:raise ValueError('accepted_without_valid_raw:'+qid)
            p=record['positive']
            if (p['query']!=good['case']['query'] or p['answer']!=good['case']['answer'] or p['required_facts']!=good['case']['required_facts']
                or p['passage']!=slot['runtime_passage'] or p['positive_chunk_id']!=slot['source_id'] or p['source_group']!=slot['source_group']
                or p['fact_revision_sha256']!=digest(p['required_facts']) or p['judge']!=good['judge_verdict']):raise ValueError('positive_export_revision_changed')
            accepted.append(p)
    if sorted(accepted,key=lambda p:p['id'])!=lines(stage/'positives-new.jsonl'):raise ValueError('positive_export_not_raw_derived')
    result={'gate':'PASS_RAW_CORRECTED_GENERATION','records':len(state['records']),'accepted_positives':len(accepted),'train_admitted':0}
    write(stage/'generation-raw-integrity.json',result);return result


def run(command,root=ROOT,max_slots=50,accepted_final=0):
    root=Path(root);client,stage=configure(root);client.check_gate()
    verify_prepared(stage)
    allslots=read(stage/'slots-all.json');state=read(stage/'generation-state.json') if (stage/'generation-state.json').exists() else {'records':{}}
    if state['records']:validate_raw(root)
    base_count=read(stage/'prepare-summary.json')['baseline_queries']
    # Stop authoring when primary positives already fill the missing count.
    # A later final-audit rejection needs an explicit new replacement revision,
    # not extra unbounded positives hidden behind a default CLI counter.
    accepted_final=max(accepted_final,sum(r.get('status')=='accepted_positive' for r in state['records'].values()))
    if command=='pilot':selected=allslots[:20]
    else:
        pilotids={s['slot_id'] for s in allslots[:20]};records={k:v for k,v in state['records'].items() if k in pilotids}
        require_pilot_review(records,read(stage/'pilot-codex-review.json') if (stage/'pilot-codex-review.json').exists() else None)
        selected=select_slots(allslots,state['records'],accepted_final,base_count,max_slots)
    if not selected:return {'gate':'NO_NEW_SLOTS_TARGET_OR_CAPACITY','train_admitted':0}
    existing=read(stage/'slots.json') if (stage/'slots.json').exists() else []
    known={s['slot_id'] for s in existing};write(stage/'slots.json',existing+[s for s in selected if s['slot_id'] not in known])
    # protocol wave uses max_slots; only the explicitly appended immutable queue
    # is visible. Its actual query384 validator runs before the independent judge.
    protocol.run('wave',len(selected))
    result=validate_raw(root)
    if command!='pilot':
        manual=read(stage/'pilot-codex-review.json')
        veto={d['id'] for d in manual['decisions'] if d['accepted'] is False}
        write(stage/'manual-veto-ids.json',sorted(veto))
        jsonl(stage/'proposed-positives-after-manual-veto.jsonl',[p for p in lines(stage/'positives-new.jsonl') if p['id'] not in veto])
    result['gate']='STOP_PILOT_REVIEW_REQUIRED' if command=='pilot' else 'POSITIVE_WAVE_REVIEW_REQUIRED'
    write(stage/'generation-checkpoint.json',result);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','pilot','wave','audit']);parser.add_argument('--root',type=Path,default=ROOT);parser.add_argument('--max-slots',type=int,default=50);parser.add_argument('--accepted-final',type=int,default=0);a=parser.parse_args()
    if not 1<=a.max_slots<=50:parser.error('max-slots1..50')
    print(json.dumps(prepare(a.root) if a.command=='prepare' else validate_raw(a.root) if a.command=='audit' else run(a.command,a.root,a.max_slots,a.accepted_final),ensure_ascii=False))
