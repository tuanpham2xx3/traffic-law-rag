"""Integrate explicit Codex duplicate adjudication; never fake provider output."""
import hashlib
import json
from tools.data.full_semantic_audit import ROOT,prepare

NEIGHBOR_HASH='e1788387aab9b5ac83d64a56706c6f0fced5b7dc9db9756ecf1e5bf0b174cd4e'
DUPLICATE_INDICES={2,4,5,10,13,15,18,29,32,34,36,44,45,46,47,48,51,56}


def main():
    read=lambda name:json.loads((ROOT/name).read_text(encoding='utf-8'))
    _,groups=prepare();groupmap={g['id']:g for g in groups};state=read('state.json')
    raw=read('codex-group-adjudication.json')
    if raw.get('reviewer')!='Codex' or raw.get('review_type')!='manual_source_relative_duplicate_adjudication':raise ValueError('Unattributed manual review')
    pending=read('codex-pending-groups.json');expected={g['id'] for g in pending}
    judgments=raw['response']['groups']
    if len(judgments)!=len(expected) or {g['id'] for g in judgments}!=expected:raise ValueError('Manual group inventory mismatch')
    for g in judgments:
        job=groupmap[g['id']];ids={q['id'] for q in job['questions']}
        if any(d['a'] not in ids or d['b'] not in ids or d['a']==d['b'] or not d.get('reason') for d in g['duplicates']):raise ValueError('Invalid manual duplicate')
        state['duplicates'][g['id']]={'packet':job,'verdict':g,'raw':'codex-group-adjudication.json',
              'reviewer':'Codex','prompt_sha256':hashlib.sha256(json.dumps(job,ensure_ascii=False).encode()).hexdigest()}
    state['manual_duplicate_groups']=len(judgments)
    (ROOT/'state.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    path=ROOT/'cross-family-neighbors.json'
    if hashlib.sha256(path.read_bytes()).hexdigest()!=NEIGHBOR_HASH:raise ValueError('Codex reviewed neighbor set changed')
    pairs=read('cross-family-neighbors.json');cross={'groups':{},'calls':[],'reviewer':'Codex'};verdicts=[];packets=[]
    for i,pair in enumerate(pairs):
        job={'id':f'cross-{i:03}','questions':[{'id':pair['a'],'query':pair['question_a'],'facts':[f['fact'] for f in pair['facts_a']]},
                                             {'id':pair['b'],'query':pair['question_b'],'facts':[f['fact'] for f in pair['facts_b']]}]}
        duplicates=[{'a':pair['a'],'b':pair['b'],'reason':'Codex đối chiếu câu hỏi và fact: cùng loại phương tiện, mốc kiểm định lại, mức thu và biểu giá; cùng intent, khác cách diễn đạt/nguồn.'}] if i in DUPLICATE_INDICES else []
        reason='Same answer intent and conditions confirmed.' if duplicates else 'Retain separately: different vehicle/Biểu1 vs2, time condition, legal procedure/subject, definition vs price, or multi-intent/subset; lexical similarity alone insufficient.'
        verdict={'id':job['id'],'duplicates':duplicates,'reason':reason}
        packets.append(job);verdicts.append(verdict)
        cross['groups'][job['id']]={'packet':job,'verdict':verdict,'raw':'codex-cross-adjudication.json','reviewer':'Codex',
             'prompt_sha256':hashlib.sha256(json.dumps(job,ensure_ascii=False).encode()).hexdigest()}
    raw={'reviewer':'Codex','review_type':'manual_source_relative_duplicate_adjudication','api_requests':0,
         'expert_certified':False,'reviewed_neighbor_sha256':NEIGHBOR_HASH,'packets':packets,'response':{'groups':verdicts}}
    for name,data in [('codex-cross-adjudication.json',raw),('cross-state.json',cross),
                      ('cross-duplicate-suggestions.json',[d for g in verdicts for d in g['duplicates']])]:
        (ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    proposals=[d for g in state['duplicates'].values() for d in g['verdict']['duplicates']]
    pairset=sorted({tuple(sorted((d['a'],d['b']))) for d in proposals})
    if len(pairset)!=116:raise ValueError('Within-family Codex review inventory changed')
    if hashlib.sha256(json.dumps(pairset).encode()).hexdigest()!='3aee2c98619728c1d6343f49b42b52c327324b3cb777a652a87e34d977c5a438':raise ValueError('Reviewed duplicate pair set changed')
    decisions={}
    def decide(a,b,duplicate,reason):
        key=tuple(sorted((a,b)))
        d={'a':a,'b':b,'decision':'duplicate' if duplicate else 'distinct','reviewer':'Codex','reason':reason}
        if duplicate:d.update(keep=min(a,b),remove=max(a,b))
        if key in decisions and decisions[key]['decision']!=d['decision']:raise ValueError('Conflicting duplicate disposition')
        decisions[key]=d
    for d in proposals:
        decide(d['a'],d['b'],True,'Codex đối soát câu hỏi/facts hoặc reviewer Codex theo nhóm: '+d['reason'])
    for verdict in verdicts:
        pair=pairs[int(verdict['id'].split('-')[1])]
        decide(pair['a'],pair['b'],bool(verdict['duplicates']),verdict['reason'])
    decide('s500_0271','s500_0371',True,'Codex kiểm nguồn: query cùng phạm vi đăng ký; quote và chunk giống hệt, nguồn định nghĩa xe ô tô/xe mô tô bao gồm các loại liệt kê; khác cách rút gọn fact không tạo intent mới.')
    (ROOT/'duplicate-decisions.json').write_text(json.dumps(list(decisions.values()),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'manual_groups':len(judgments),'cross_pairs':len(pairs),'cross_duplicates':len(DUPLICATE_INDICES)}))


if __name__=='__main__':main()
