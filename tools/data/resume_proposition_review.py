"""Recover immutable raw-backed Silver labels, sharing the original API budget."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from tools.data import run_proposition_review as base
from tools.data import pilot_synthetic_questions as api


def combined_usage(roots):
    totals=Counter();reserved=0;unknown=0;completed=[]
    for root in roots:
        for receipt in (Path(root)/'raw').glob('*.request.json'):
            reserved+=1;raw=receipt.with_name(receipt.name.replace('.request.json','.json'))
            request=base.load(receipt)
            if not raw.exists():unknown+=request.get('token_reservation_proxy',0);continue
            row=base.load(raw);completed.append((raw.stat().st_mtime_ns,row))
            if not row.get('usage'):unknown+=request.get('token_reservation_proxy',0)
            for key,value in row.get('usage',{}).items():
                if type(value) in (int,float):totals[key]+=value
    failures=0
    for _,row in sorted(completed,reverse=True,key=lambda item:item[0]):
        if row.get('ok') is True:break
        failures+=1
    return {'reserved_requests':reserved,'completed_requests':len(completed),
            'reported_usage':dict(totals),'unknown_usage_reservation_proxy':unknown,
            'consecutive_failures':failures}


def recover_completed(prior):
    prior=Path(prior);manifest=base.load(prior/'manifest.json')
    for name,want in manifest['outputs'].items():
        path=(prior/name).resolve()
        if not path.is_relative_to(prior.resolve()) or base.sha(path)!=want:raise ValueError('prior_output_drift:'+name)
    if (prior/'recovery-contract.json').exists():
        contract=base.load(prior/'recovery-contract.json')
        state=recover_completed(Path(contract['prior_root']))
        if base.sha(Path(contract['prior_root'])/'manifest.json')!=contract['prior_manifest_sha256']:raise ValueError('prior_chain_drift')
        todo=[p for p in state['packets'] if p['family'] not in state['completed_families']]
        done=set(state['completed_families']);props=list(state['propositions']);records=list(state['provenance']);pending=[]
        for author_file in sorted((prior/'raw').glob('api-recovery-*-author-*.json')):
            if author_file.name.endswith('.request.json'):continue
            author=base.load(author_file)
            if author.get('ok') is not True:continue
            index=int(re.search(r'api-recovery-(\d+)-author-',author_file.name).group(1));batch=todo[index*2:index*2+2]
            receipt=base.load(author_file.with_name(author_file.stem+'.request.json'))
            prompt=base.AUTHOR+json.dumps(batch,ensure_ascii=False)
            if receipt['prompt']!=prompt or receipt['prompt_sha256']!=hashlib.sha256(prompt.encode()).hexdigest():raise ValueError('recovery_prompt_drift')
            if author.get('model')!=base.MODEL or base.validate_author(author['response'],batch):raise ValueError('recovery_author_invalid')
            judges=[p for p in (prior/'raw').glob('api-recovery-'+str(index)+'-judge-*.json') if not p.name.endswith('.request.json')]
            if len(judges)!=1:
                pending.append({'batch':batch,'raw':str(author_file),'author':author});continue
            judge=base.load(judges[0])
            if judge.get('ok') is not True:pending.append({'batch':batch,'raw':str(author_file),'author':author});continue
            jreceipt=base.load(judges[0].with_name(judges[0].stem+'.request.json'))
            jprompt=base.JUDGE+json.dumps({'sources':batch,'proposal':author['response']},ensure_ascii=False)
            if jreceipt['prompt']!=jprompt or jreceipt['prompt_sha256']!=hashlib.sha256(jprompt.encode()).hexdigest():raise ValueError('recovery_judge_prompt_drift')
            if judge.get('model')!=base.MODEL or base.validate_judge(judge['response'],author['response']['propositions']):raise ValueError('recovery_judge_invalid')
            reviews={r['id']:r for r in judge['response']['reviews']}
            for p in author['response']['propositions']:
                pid='prop:'+base.digest({'batch':'recovery-'+str(index),'family':p['family'],'fact':p['fact'],'supports':p['supports']})[:24]
                records.append({'proposition_id':pid,'review':reviews[p['id']],'accepted_silver':base.accepted(reviews[p['id']]),'prior_author':str(author_file),'prior_judge':str(judges[0]),'reviewer_model':base.MODEL})
                if base.accepted(reviews[p['id']]):props.append({**p,'proposition_id':pid,'review_status':'silver','pair_384_visibility_verified':False,'train_admitted':False,'source_group':state['groups'][p['family']],'split':'train','packet_sha256':base.digest(batch),'fact_sha256':base.digest(p['fact'])})
            done.update(p['family'] for p in batch)
        return {**state,'propositions':props,'provenance':records,'completed_families':sorted(done),'unprocessed_families':len(state['packets'])-len(done),'pending_authors':pending}
    packet=base.load(prior/'packets.json');packets=packet['packets']
    split=Path(next(k for k in manifest['inputs'] if k.endswith('manifest.json'))).parent
    base.verify_split(split)
    decisions=base.load(split/'split-decisions.json')
    groups={d['canonical_family']:d['component_id'] for d in decisions if d['split']=='train' and d['canonical_family']}
    pilot=base.select_pilot(packets);remaining=[p for p in packets if p['family'] not in {r['family'] for r in pilot}]
    props=[];provenance=[];done=set()
    for author_file in sorted((prior/'raw').glob('api-*-author-*.json')):
        if author_file.name.endswith('.request.json'):continue
        author=base.load(author_file)
        if author.get('ok') is not True:continue
        label=re.fullmatch(r'api-(.+)-author-[0-9a-f]+\.json',author_file.name).group(1)
        batch=pilot if label.startswith('pilot-') else remaining[int(label.split('-')[-1])*3:int(label.split('-')[-1])*3+3]
        judges=[p for p in (prior/'raw').glob('api-'+label+'-judge-*.json') if not p.name.endswith('.request.json')]
        if len(judges)!=1:continue
        judge=base.load(judges[0])
        if judge.get('ok') is not True:continue
        if author.get('model')!=base.MODEL or judge.get('model')!=base.MODEL:raise ValueError('prior_model_drift')
        revision=1 if label=='pilot-r1' else 0
        stronger='\nRevision: reject fragmented lists and include all needed parent supports; fewer complete propositions are preferable to unsupported fragments.\n' if revision else ''
        prompts=[(author_file,base.AUTHOR+stronger+json.dumps(batch,ensure_ascii=False)),
                 (judges[0],base.JUDGE+json.dumps({'sources':batch,'proposal':author['response']},ensure_ascii=False))]
        for raw,prompt in prompts:
            receipt=base.load(raw.with_name(raw.stem+'.request.json'))
            if receipt['prompt']!=prompt or receipt['prompt_sha256']!=hashlib.sha256(prompt.encode()).hexdigest():raise ValueError('prior_prompt_mismatch')
        if base.validate_author(author['response'],batch) or base.validate_judge(judge['response'],author['response']['propositions']):raise ValueError('prior_labels_invalid')
        if label.startswith('pilot-') and not base.pilot_passes(judge['response']['reviews']):continue
        reviews={r['id']:r for r in judge['response']['reviews']}
        for p in author['response']['propositions']:
            pid='prop:'+base.digest({'batch':label,'family':p['family'],'fact':p['fact'],'supports':p['supports']})[:24]
            provenance.append({'proposition_id':pid,'review':reviews[p['id']],'accepted_silver':base.accepted(reviews[p['id']]),
                               'prior_author':str(author_file),'prior_judge':str(judges[0]),'reviewer_model':base.MODEL})
            if base.accepted(reviews[p['id']]):props.append({**p,'proposition_id':pid,'review_status':'silver',
                'pair_384_visibility_verified':False,'train_admitted':False,'source_group':groups[p['family']],
                'split':'train','packet_sha256':base.digest(batch),'fact_sha256':base.digest(p['fact'])})
        done.update(p['family'] for p in batch)
    return {'packets':packets,'propositions':props,'provenance':provenance,'completed_families':sorted(done),
            'unprocessed_families':len(packets)-len(done),'groups':groups,'split_root':split}


class RecoveryCampaign(base.Campaign):
    def __init__(self,output,prior,token_limit=1000000):
        self.output=Path(output)
        if self.output.exists():raise FileExistsError('immutable_proposition_campaign_exists')
        self.output.mkdir(parents=True);(self.output/'raw').mkdir()
        self.token_limit=token_limit
        self.write('budget.json',{'request_limit':64,'reported_token_limit':token_limit,'timeout_seconds':600,
            'scope':'complete_existing59articles; cumulative prior usage retained'})
        api.ROOT=self.output/'raw';api.MODEL=base.MODEL
        self.prior=Path(prior)
        self.prior_roots=[self.prior]
        cursor=self.prior
        while (cursor/'recovery-contract.json').exists():
            cursor=Path(base.load(cursor/'recovery-contract.json')['prior_root'])
            if cursor.resolve() in {r.resolve() for r in self.prior_roots}:raise ValueError('billing_chain_cycle')
            self.prior_roots.append(cursor)
        self.write('recovery-contract.json',{'prior_manifest_sha256':base.sha(self.prior/'manifest.json'),
            'prior_root':str(self.prior),'timeout_seconds':600,'batch_articles':2,'budget_shared_with_prior':True,
            'request_limit':64,'reported_token_limit':token_limit})

    def usage(self):return combined_usage([*self.prior_roots,self.output])

    def request(self,prompt,stage):
        used=self.usage();reserve=len(prompt.encode())+8024
        if used['reserved_requests']>=64 or used['reported_usage'].get('total_tokens',0)+used['unknown_usage_reservation_proxy']+reserve>self.token_limit:raise RuntimeError('STOP_NOT_MET_PROVIDER_BUDGET')
        if used['consecutive_failures']>=3:raise RuntimeError('STOP_NOT_MET_PROVIDER_FAILURES')
        name='api-'+stage+'-'+hashlib.sha256(prompt.encode()).hexdigest()[:16]
        self.write('raw/'+name+'.request.json',{'prompt':prompt,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
            'model':base.MODEL,'state':'reserved_before_send','token_reservation_proxy':reserve,'timeout_seconds':600})
        return api.call(prompt,name,timeout_seconds=600)


def run(output,prior,execution_id,token_limit=1000000):
    prior=Path(prior);recovered=recover_completed(prior)
    campaign=RecoveryCampaign(output,prior,token_limit);props=recovered['propositions'];records=recovered['provenance'];errors=[]
    todo=[p for p in recovered['packets'] if p['family'] not in recovered['completed_families']]
    campaign.write('recovered-state.json',{'prior_manifest_sha256':base.sha(prior/'manifest.json'),
        'completed_families':recovered['completed_families'],'recovered_propositions':len(props),'remaining_articles':len(todo)})
    gate='STOP_NOT_MET_PROPOSITION_WAVE'
    try:
        for index in range(0,len(todo),2):
            batch=todo[index:index+2];label='recovery-'+str(index//2)
            cached=next((p for p in recovered.get('pending_authors',[]) if p['batch']==batch),None)
            author=cached['author'] if cached else campaign.request(base.AUTHOR+json.dumps(batch,ensure_ascii=False),label+'-author')
            if author.get('ok') is not True:raise RuntimeError('STOP_NOT_MET_PROVIDER_RESPONSE')
            bad=base.validate_author(author['response'],batch)
            if bad:errors.extend(bad);break
            judge=campaign.request(base.JUDGE+json.dumps({'sources':batch,'proposal':author['response']},ensure_ascii=False),label+'-judge')
            if judge.get('ok') is not True:raise RuntimeError('STOP_NOT_MET_PROVIDER_RESPONSE')
            bad=base.validate_judge(judge['response'],author['response']['propositions'])
            if bad:errors.extend(bad);break
            reviews={r['id']:r for r in judge['response']['reviews']}
            for p in author['response']['propositions']:
                pid='prop:'+base.digest({'batch':label,'family':p['family'],'fact':p['fact'],'supports':p['supports']})[:24]
                records.append({'proposition_id':pid,'batch':label,'review':reviews[p['id']],
                    'accepted_silver':base.accepted(reviews[p['id']]),'reviewer_model':base.MODEL,'packet_sha256':base.digest(batch)})
                if base.accepted(reviews[p['id']]):props.append({**p,'proposition_id':pid,'review_status':'silver',
                    'pair_384_visibility_verified':False,'train_admitted':False,'source_group':recovered['groups'][p['family']],
                    'split':'train','packet_sha256':base.digest(batch),'fact_sha256':base.digest(p['fact'])})
        else:
            props=list({base.digest({'fact':p['fact'].casefold(),'supports':p['supports']}):p for p in props}.values())
            gate='STOP_NOT_MET_FEASIBILITY_SEMANTIC' if len(props)<350 else 'STOP_NOT_MET_INDEPENDENT_SEMANTIC_AUDIT'
    except RuntimeError as exc:gate=str(exc);errors.append(str(exc))
    metrics={'silver_propositions':len(props),'reviewed_proposals':len(records),'topic_counts':dict(Counter(p['topic'] for p in props)),
        'usage':campaign.usage(),'train_admitted':0,'training_queries_generated':0}
    for name,rows in [('propositions.jsonl',props),('review-provenance.jsonl',records)]:
        (campaign.output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    campaign.write('taxonomy-v1.json',{'status':'provisional_not_frozen','topics':list(base.TOPICS),'topic_counts':metrics['topic_counts']})
    campaign.write('gate.json',{'gate':gate,'execution_id':execution_id,'metrics':metrics,'errors':errors,
        'limitations':['Silver labels, no pair384/train admission.','Timeout usage unknown remains conservatively reserved.','Independent semantic audit and per-topic pilot remain required.']})
    base.verify_split(recovered['split_root'])
    campaign.write('manifest.json',{'edition':'proposition-recovery-v5','inputs':{str(prior/'manifest.json'):base.sha(prior/'manifest.json')},
        'code_sha256':base.sha(__file__),'outputs':{p.relative_to(campaign.output).as_posix():base.sha(p) for p in sorted(campaign.output.rglob('*')) if p.is_file()}})
    return {'gate':gate,'metrics':metrics}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--prior',type=Path,default=ROOT/'reports/reranker-balanced-v1/P2-propositions-v4')
    parser.add_argument('--token-limit',type=int,default=1000000)
    parser.add_argument('--harness-execution-id',required=True);args=parser.parse_args()
    print(json.dumps(run(args.output,args.prior,args.harness_execution_id,args.token_limit),ensure_ascii=True))
