"""Integrate real reviewer artifacts without inventing or overriding verdicts."""
import hashlib
import json
from collections import Counter
from tools.data import coverage_campaign as campaign


def compose_review(positives,negatives,packet,scope,semantic,manuals,references):
    if packet['scope']['positives_sha256']!=campaign.digest(positives) or packet['scope']['negatives_sha256']!=campaign.digest(negatives):
        raise ValueError('Stale final-review packet')
    if semantic.get('gate') not in ('PASS_SEMANTIC_REVIEW_SCOPE','REVIEW_DISPOSITIONS_COMPLETE'):
        raise ValueError('Semantic review incomplete')
    if semantic['scope']['positive_hashes']!={p['id']:campaign.digest(p) for p in positives}:
        raise ValueError('Semantic positive revision changed')
    if any(m.get('reviewer_type')!='Codex_manual' for m in manuals.values()):raise ValueError('Not a real Codex review artifact')
    rows=[r for m in manuals.values() for r in m['decisions']]
    sem={r['id']:r for r in semantic['query_reviews']};counts=Counter(n['query_id'] for n in negatives)
    judgments=[];sample=[]
    for p in positives:
        qid=p['id'];h=campaign.digest(p)
        matches=[r for r in rows if r.get('id')==qid and r.get('positive_sha256')==h]
        if not matches:raise ValueError('Missing actual same-revision Codex review: '+qid)
        s=sem[qid]
        supported=all(r.get('positive_supported') is True and r.get('verdict')=='PASS_SOURCE_RELATIVE' for r in matches)
        supported=supported and scope[qid]['admitted'] is True
        eligible=s['hard_gate'] in ('verified_hard','documented_exemption') and not s['disputed_negative_ids'] and counts[qid]>=2
        reason='Integration of actual Codex reviews and Silver scope/semantic/negative evidence. '+' '.join(r['reason'] for r in matches)
        if not scope[qid]['admitted']:reason+=' Scope gate rejects this revision.'
        if s['semantic_novelty'] is not True:reason+=' Novelty remains unresolved or duplicated; not admitted.'
        judgments.append({'id':qid,'positive_sha256':h,'positive_supported':bool(supported and eligible),
            'semantic_novelty':s['semantic_novelty'] is True,'reason':reason,
            'hard_negative_ids':s['hard_negative_ids'] if eligible else [],
            'hard_exemption_reason':s['hard_exemption_reason'] if eligible else None})
        sample.append(qid)
    return {'reviewer':'Codex','reviewer_type':'Codex_manual',
        'integration_mode':'Mechanical integration of actual per-query reviews; no fabricated manual or API verdict.',
        'scope_sha256':packet['scope_sha256'],'sample_review_ids':sample,'judgments':judgments,
        'global_dedup':{'completed':True,'method':'Verified same-group/cross-neighbor/Gold pair judgments and exact prior query screens, reconciled with actual Codex source reviews.',
            'limitations':'Finite neighbor scope and same-model Silver evidence; uncertain historical Gold comparisons stay excluded. Not expert/current-law certification.'},
        'references':references}


def run(root=campaign.ROOT):
    from tools.data.coverage_scope_review import verify_scope
    read=lambda n:json.loads((root/n).read_text(encoding='utf-8'))
    lines=lambda n:[json.loads(l) for l in (root/n).read_text(encoding='utf-8').splitlines() if l.strip()]
    errors,scope=verify_scope(root)
    if errors:raise ValueError('Scope integrity: '+repr(errors))
    files=sorted(root.glob('*-codex-review.json'))
    manuals={p.name:json.loads(p.read_text(encoding='utf-8')) for p in files}
    refs=[*manuals,'scope-review.json','scope-risk-flags.json','edition-semantic-review.json','negative-new-summary.json']
    if (root/'baseline-hard-review.json').exists():refs.append('baseline-hard-review.json')
    hashes={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in refs}
    result=compose_review(lines('positives-new.jsonl'),lines('negative-new.jsonl'),read('final-review-packet.json'),scope,read('edition-semantic-review.json'),manuals,hashes)
    campaign.write(root/'final-review.json',result)
    print(json.dumps({'reviewed':len(result['judgments']),'proposed_retained':sum(r['positive_supported'] and r['semantic_novelty'] for r in result['judgments'])}),flush=True)
    return result


if __name__=='__main__':run()
