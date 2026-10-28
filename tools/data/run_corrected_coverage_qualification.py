"""Fresh corrected-source atom extraction, independent Silver review and raw audit.

Preparation alone grants no API activation. A final frozen baseline and an
explicit activation/budget manifest must be verified before RevisionClient can
reserve anything. This module never authors questions or admits train data.
"""
from __future__ import annotations
import argparse
import concurrent.futures
from collections import Counter
import hashlib,json
from pathlib import Path
from tools.data.coverage_campaign import digest,lock_json,validate_atom
from tools.data.prepare_corrected_coverage_wave import EXTRACT,JUDGE,verify_baseline,read,lines,sha,write,jsonl
from tools.data.revision_review_client import RevisionClient

ATOM_FIELDS=('fact','quote','coverage','covered_by','topic','intent','subject','vehicle','conditions','exceptions','risk','reason')
DEFAULT_ROOT=Path('reports/reranker-expansion-20261028/qualification-v1')


def valid_extraction(row,packet):
    if not isinstance(row,dict) or row.get('id')!=packet['id']:return False
    if (any(type(row.get(k)) is not bool for k in ('source_complete','needs_external_context','more_atoms_possible'))
        or not isinstance(row.get('reason'),str) or not row['reason'].strip()
        or not isinstance(row.get('atoms'),list) or len(row['atoms'])>4):return False
    known={q['id'] for q in packet['existing_questions']}
    for a in row['atoms']:
        if not isinstance(a,dict) or any(k not in a for k in ATOM_FIELDS):return False
        if validate_atom(a,packet['visible_passage'],known):return False
        ids=a['covered_by']
        if (any(not isinstance(i,str) for i in ids) or len(ids)!=len(set(ids))
            or (a['coverage']=='covered' and not ids) or (a['coverage']=='new' and ids)):return False
    return True


def valid_judgment(row,packet,extraction):
    if not isinstance(row,dict) or row.get('id')!=packet['id']:return False
    if (any(type(row.get(k)) is not bool for k in ('source_complete','needs_external_context'))
        or not isinstance(row.get('reason'),str) or not row['reason'].strip()):return False
    vs=row.get('atoms');count=len(extraction['atoms']);known={q['id'] for q in packet['existing_questions']}
    if (not isinstance(vs,list) or len(vs)!=count or any(not isinstance(v,dict) or type(v.get('index')) is not int for v in vs)
        or {v['index'] for v in vs}!=set(range(count))):return False
    for v in vs:
        ids=v.get('covered_by')
        if (type(v.get('accepted')) is not bool or v.get('coverage') not in ('new','covered','uncertain')
            or not isinstance(ids,list) or any(not isinstance(i,str) or i not in known for i in ids)
            or len(ids)!=len(set(ids)) or not isinstance(v.get('reason'),str) or not v['reason'].strip()
            or (v['coverage']=='covered' and not ids) or (v['coverage']=='new' and ids)):return False
    return True


def verify_activation(root):
    root=Path(root);summary=read(root/'summary.json')
    if summary.get('gate')!='PREPARED_FRESH_QUALIFICATION_ONLY' or summary.get('execution_allowed') is not True:
        raise ValueError('planning_or_unprepared_packets_not_executable')
    activation=read(root/'qualification-activation.json')
    if activation.get('gate')!='PASS_FRESH_QUALIFICATION_ACTIVATED':raise ValueError('qualification_not_activated')
    if activation.get('prepared_manifest_sha256')!=sha(root/'manifest.json'):raise ValueError('activation_prepared_manifest_changed')
    for p,h in activation.get('inputs',{}).items():
        if sha(p)!=h:raise ValueError('activation_input_changed:'+p)
    # Root must pin the exact budget it allocated, not a proposed estimate.
    if activation.get('budget_sha256')!=sha(root/'budget.json'):raise ValueError('activation_budget_changed')
    prepared=read(root/'manifest.json')
    if prepared.get('planning_only') is not False:raise ValueError('planning_manifest_cannot_activate')
    for field in ('inputs','code'):
        for p,h in prepared[field].items():
            if sha(p)!=h:raise ValueError('prepared_dependency_changed:'+p)
    for name,h in prepared['outputs'].items():
        p=(root/name).resolve()
        if not p.is_relative_to(root.resolve()):raise ValueError('prepared_output_path_escape')
        if sha(p)!=h:raise ValueError('prepared_output_changed:'+name)
    for row in prepared['gold_inputs']:
        if sha(row['path'])!=row['sha256']:raise ValueError('gold_input_changed:'+row['path'])
    baseline=verify_baseline(Path(summary['baseline']['path']),False)
    if baseline!=summary['baseline']:raise ValueError('baseline_revision_changed')
    prompts=read(root/'qualification-prompts.json')
    if prompts!={'extract':EXTRACT,'judge':JUDGE}:raise ValueError('qualification_prompt_revision_changed')
    return activation


def selected(entry,kind):
    return next((a for a in entry.get(kind+'_attempts',{}).values() if a.get('valid') is True),None)


def judge_packet(packet,extract):
    return {'id':packet['id'],'packet':packet,'extraction':extract['response'],
            'extraction_sha256':digest(extract['response']),'extraction_raw_sha256':extract['raw_sha256']}


def response_for(raw,batch,qid,kind,packet,extract=None):
    rows=raw.get('response',{}).get('sources',[]) if isinstance(raw.get('response'),dict) else []
    expected={p['id'] for p in batch}
    if (not raw.get('ok') or not isinstance(rows,list)
        or any(not isinstance(r,dict) or r.get('id') not in expected for r in rows)):return None,False
    matches=[r for r in rows if r['id']==qid]
    row=matches[0] if len(matches)==1 else None
    valid=valid_extraction(row,packet) if kind=='extract' else valid_judgment(row,packet,extract['response'])
    return row,bool(valid)


def verify_attempt(root,packet,kind,attempt,extract=None):
    prov=attempt['provenance'];rawpath=(root/prov['raw']).resolve()
    if not rawpath.is_relative_to(root.resolve()):raise ValueError('qualification_raw_path_escape')
    receipt=read(rawpath.with_suffix('.request.json'));prompt=receipt['prompt'];prefix=EXTRACT if kind=='extract' else JUDGE
    model=read(root/'budget.json')['model']
    if (receipt.get('model')!=model or prov.get('model_requested')!=model
        or receipt.get('prompt_sha256')!=hashlib.sha256(prompt.encode()).hexdigest()
        or prov.get('prompt_sha256')!=receipt['prompt_sha256'] or not prompt.startswith(prefix)):
        raise ValueError('qualification_request_provenance_changed')
    batch=json.loads(prompt[len(prefix):]);expected=packet if kind=='extract' else judge_packet(packet,extract)
    if sum(p==expected for p in batch)!=1:raise ValueError('qualification_packet_absent_or_changed')
    if not rawpath.exists():
        if attempt.get('valid') is not False or attempt.get('response') is not None or attempt.get('raw_sha256') is not None:
            raise ValueError('missing_raw_claimed_verdict')
        return
    raw=read(rawpath)
    if sha(rawpath)!=attempt['raw_sha256'] or raw.get('model')!=model:raise ValueError('qualification_raw_hash_or_model_changed')
    row,valid=response_for(raw,batch,packet['id'],kind,packet,extract)
    if type(attempt.get('valid')) is not bool or attempt['valid']!=valid or attempt.get('response')!=row:
        raise ValueError('qualification_verdict_differs_from_raw')


def verify_state(root,jobs,state,require_complete=False):
    byid={p['id']:p for p in jobs}
    if len(byid)!=len(jobs):raise ValueError('duplicate_qualification_source_ids')
    if set(state['records'])-set(byid):raise ValueError('qualification_unknown_state_source')
    for qid,entry in state['records'].items():
        if entry.get('packet_sha256')!=digest(byid[qid]):raise ValueError('qualification_state_packet_changed')
        for a in entry.get('extract_attempts',{}).values():verify_attempt(root,byid[qid],'extract',a)
        ex=selected(entry,'extract')
        for a in entry.get('judge_attempts',{}).values():
            if not ex:raise ValueError('judge_without_valid_extraction')
            verify_attempt(root,byid[qid],'judge',a,ex)
    if require_complete and (set(state['records'])!=set(byid) or any(not selected(e,'judge') for e in state['records'].values())):
        raise ValueError('qualification_review_scope_incomplete')


def assemble(jobs,state):
    atoms=[];dispositions=[]
    for p in jobs:
        entry=state['records'].get(p['id'],{});ex=selected(entry,'extract');review=selected(entry,'judge')
        if not ex or not review:
            dispositions.append({'source_id':p['id'],'status':'pending_extract' if not ex else 'pending_review','qualified':False});continue
        extraction=ex['response'];verdict=review['response']
        sourceok=(extraction['source_complete'] is True and extraction['needs_external_context'] is False
                  and verdict['source_complete'] is True and verdict['needs_external_context'] is False)
        for v in verdict['atoms']:
            a=extraction['atoms'][v['index']]
            atoms.append({**{k:a[k] for k in ATOM_FIELDS},'coverage':v['coverage'],'covered_by':v['covered_by'],
                'atom_id':'atom_'+digest([p['id'],p['source_revision_sha256'],a['fact'],a['quote']])[:16],
                'source_id':p['id'],'source_group':p['source_group'],'doc_id':p['doc_id'],
                'source_revision_sha256':p['source_revision_sha256'],
                'qualified':bool(sourceok and v['accepted'] is True and v['coverage']!='uncertain'),
                'qualification_reason':v['reason'],'extract_provenance':ex['provenance'],'judge_provenance':review['provenance'],
                'extract_response_sha256':digest(extraction),'judge_response_sha256':digest(verdict),
                'reviewer_type':'Gemini_Silver','train_admitted':False,'source_locator':p['source_locator']})
        dispositions.append({'source_id':p['id'],'status':'reviewed_fresh' if sourceok else 'rejected_context',
            'source_complete':sourceok,'more_atoms_possible':extraction['more_atoms_possible'],
            'preview_truncated':p['passage_truncated'],'extract_reason':extraction['reason'],'judge_reason':verdict['reason']})
    if len({a['atom_id'] for a in atoms})!=len(atoms):raise ValueError('duplicate_extracted_atom_content')
    return atoms,dispositions


def export(root,jobs,state,client):
    atoms,dispositions=assemble(jobs,state)
    complete=all(selected(state['records'].get(p['id'],{}),'judge') for p in jobs)
    summary={'gate':'PASS_FRESH_ATOM_SCOPE' if complete else 'STOP_NOT_MET_QUALIFICATION_INCOMPLETE',
        'sources':len(jobs),'extracted_sources':sum(bool(selected(e,'extract')) for e in state['records'].values()),
        'reviewed_sources':sum(bool(selected(e,'judge')) for e in state['records'].values()),'atoms':len(atoms),
        'qualified_new':sum(a['qualified'] and a['coverage']=='new' for a in atoms),
        'qualified_covered':sum(a['qualified'] and a['coverage']=='covered' for a in atoms),
        'uncertain_or_rejected':sum(not a['qualified'] for a in atoms),'reviewer':client.config['model'],
        'reviewer_type':'Gemini_Silver','old_qualified_flags_inherited':False,'new_questions_generated':0,
        'train_admitted':0,'train_ready':False,'usage':client.usage(),
        'limits':['Silver/source-relative only, not expert or current-law certification.',
                  'Sibling/full context only detects defects. Each later authored query requires actual384 evidence audit.',
                  'Atom scope completion is not accepted question count or proof target550 can be reached.']}
    jsonl(root/'atoms.jsonl',atoms);write(root/'atom-source-dispositions.json',dispositions);write(root/'atom-summary.json',summary)
    return summary


def audit(root=DEFAULT_ROOT):
    root=Path(root);verify_activation(root);client=RevisionClient(root);client.check_gate()
    jobs=read(root/'qualification-jobs.json');state=read(root/'qualification-state.json')
    verify_state(root,jobs,state,True)
    atoms,dispositions=assemble(jobs,state)
    if lines(root/'atoms.jsonl')!=atoms or read(root/'atom-source-dispositions.json')!=dispositions:
        raise ValueError('qualification_export_not_derived_from_raw')
    result={'gate':'PASS_RAW_FRESH_QUALIFICATION_INTEGRITY','sources':len(jobs),'atoms':len(atoms),
        'qualified_new':sum(a['qualified'] and a['coverage']=='new' for a in atoms),'train_admitted':0,
        'state_sha256':sha(root/'qualification-state.json'),'jobs_sha256':sha(root/'qualification-jobs.json'),
        'export_sha256':sha(root/'atoms.jsonl')}
    write(root/'qualification-raw-integrity.json',result)
    write(root/'qualification-manifest.json',{'gate':result['gate'],'prepared_manifest_sha256':sha(root/'manifest.json'),
        'worker_input_sha256':sha(root/'qualification-worker-input.json'),
        'artifacts':{str(p.relative_to(root)).replace('\\','/'):sha(p) for p in sorted(root.rglob('*'))
                     if p.is_file() and p.name!='qualification-manifest.json'},'train_admitted':0})
    return result


def run(root=DEFAULT_ROOT,client=None):
    root=Path(root);verify_activation(root)
    client=client or RevisionClient(root);client.check_gate()
    jobs=read(root/'qualification-jobs.json')
    fixed={'prepared_manifest_sha256':sha(root/'manifest.json'),'jobs_sha256':sha(root/'qualification-jobs.json'),
        'model':client.config['model'],'extract_prompt_sha256':textsha(EXTRACT),'judge_prompt_sha256':textsha(JUDGE),
        'worker_code_sha256':sha(__file__),'batch_sizes':{'extract':3,'judge':2},'attempts_per_packet':2,'workers':2}
    lock_json(root/'qualification-worker-input.json',fixed)
    statepath=root/'qualification-state.json';state=read(statepath) if statepath.exists() else {'records':{}}
    verify_state(root,jobs,state)
    def execute(kind):
        prefix=EXTRACT if kind=='extract' else JUDGE;size=3 if kind=='extract' else 2
        for attempt in range(2):
            pending=[p for p in jobs if not selected(state['records'].get(p['id'],{}),kind)
                and str(attempt) not in state['records'].get(p['id'],{}).get(kind+'_attempts',{})
                and (kind=='extract' or selected(state['records'].get(p['id'],{}),'extract'))]
            batches=iter([pending[i:i+size] for i in range(0,len(pending),size)])
            def send(batch):
                payload=batch if kind=='extract' else [judge_packet(p,selected(state['records'][p['id']],'extract')) for p in batch]
                raw,prov=client.request(prefix+json.dumps(payload,ensure_ascii=False),'fresh-atoms-'+kind,attempt)
                return batch,payload,raw,prov
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                running={}
                def submit():
                    batch=next(batches,None)
                    if batch:running[pool.submit(send,batch)]=batch
                submit();submit()
                while running:
                    done,_=concurrent.futures.wait(running,return_when=concurrent.futures.FIRST_COMPLETED)
                    for future in done:
                        running.pop(future);batch,payload,raw,prov=future.result()
                        rawpath=root/prov['raw']
                        for packet in batch:
                            qid=packet['id'];entry=state['records'].setdefault(qid,{'packet_sha256':digest(packet),'extract_attempts':{},'judge_attempts':{}})
                            ex=selected(entry,'extract') if kind=='judge' else None
                            response,valid=response_for(raw,payload,qid,kind,packet,ex)
                            entry[kind+'_attempts'][str(attempt)]={'response':response,'valid':valid,'provenance':prov,
                                'raw_sha256':sha(rawpath) if rawpath.exists() else None}
                        write(statepath,state)
                        print(json.dumps({'stage':'fresh-atom-'+kind,'reviewed_sources':sum(bool(selected(e,kind)) for e in state['records'].values()),
                            'requests':client.usage()['reserved_or_sent_requests']}),flush=True)
                        submit()
    try:
        execute('extract');execute('judge');verify_state(root,jobs,state)
        result=export(root,jobs,state,client)
        if result['gate']=='PASS_FRESH_ATOM_SCOPE':audit(root)
        return result
    except Exception as exc:
        write(statepath,state);export(root,jobs,state,client)
        write(root/'qualification-stop.json',{'gate':'STOP_NOT_MET','error':type(exc).__name__,'detail':str(exc)[:400],
                                             'usage':client.usage(),'train_admitted':0})
        raise


def textsha(text):return hashlib.sha256(text.encode()).hexdigest()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=DEFAULT_ROOT);parser.add_argument('--audit',action='store_true')
    args=parser.parse_args();print(json.dumps(audit(args.root) if args.audit else run(args.root),ensure_ascii=False))
