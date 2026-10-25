"""Constrained fact expansion from existing visible quotes, never new questions."""
import json
import re
from tools.data.full_semantic_audit import ROOT


def main():
    state=json.loads((ROOT/'state.json').read_text(encoding='utf-8'))
    patches=[]
    for qid,entry in state['reviews'].items():
        verdict=entry['verdict'];packet=entry['packet']
        if qid=='s500_0497' and not verdict['complete']:
            quote=packet['positive_visible']
            patches.append({'id':qid,'required_facts':[{'fact':re.sub(r'^1\.\s*','',re.sub(r'\s+',' ',quote).strip()),'quote':quote}],
                            'reviewer':'Codex','reason':'Restore omitted legal bases from the complete visible source paragraph: khoản4 Điều20, Điều35,36,37 Luật Đường bộ and Nghị định này; fresh review required.',
                            'old_facts':packet['facts']})
            continue
        if verdict['no_external_context'] is not True or all(verdict['facts_supported']):continue
        facts=[]
        for fact,supported in zip(packet['facts'],verdict['facts_supported']):
            if fact['quote'] not in packet['positive_visible']:raise ValueError('Quote outside visible packet')
            updated=dict(fact)
            if not supported:
                updated['fact']=fact['fact'].rstrip('.;:')+': '+re.sub(r'\s+',' ',fact['quote']).strip()
            facts.append(updated)
        patches.append({'id':qid,'required_facts':facts,'reviewer':'Codex-constrained-rule',
                        'reason':'Append only existing exact visible quote to unsupported fact; no query/source changes. Must pass fresh independent API review before use.',
                        'old_facts':packet['facts']})
    path=ROOT/'approved-fact-repairs.json'
    if path.exists():
        old=json.loads(path.read_text(encoding='utf-8'))
        if old!=patches:raise ValueError('Repair approvals already locked; cannot overwrite')
    path.write_text(json.dumps(patches,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'constrained_fact_repairs':len(patches),'new_questions':0}))


if __name__=='__main__':main()
