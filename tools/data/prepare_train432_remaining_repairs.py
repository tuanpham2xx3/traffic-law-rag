"""Prepare five source-scoped repairs without inheriting stale admission flags."""
from pathlib import Path
import json
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage,sha_bytes
from tools.data.train432_normalize_metadata import digest
from tools.data.build_train432_positive_review import make_packet,passage

OUT=ROOT/'reports/train432-pretrain-v2/remaining-repair-packets'


def build():
    source=ROOT/'reports/train432-pretrain-v1/07-audited-stop-handoff/questions-content-reviewed.jsonl'
    proposals=ROOT/'reports/train432-pretrain-v2/overlap-topic-review/scope-correction-proposals.jsonl'
    appendix=ROOT/'reports/train432-pretrain-v2/appendix-rebinding/revision2/corrected-question.jsonl'
    questions={q['id']:q for q in load_jsonl(source)}
    tok=Tokenizer.from_file(str(ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'));tok.no_truncation();tok.no_padding()
    packets=[];inputs=[source,proposals,appendix,Path(__file__)]
    for spec in load_jsonl(proposals):
        old=questions[spec['query_id']];raw=(ROOT/spec['source_path']).read_bytes();text=raw.decode('utf-8-sig')
        if sha_bytes(raw)!=spec['source_file_sha256'] or text[spec['parent_char_start']:spec['parent_char_end']]!=spec['exact_parent_quote']:
            raise ValueError('source_parent_changed:'+old['id'])
        inputs.append(ROOT/spec['source_path'])
        positive=old.get('positive') or old['candidates'][0]
        body=passage(positive)
        # Short exact parent lead-ins retain procedure scope without exceeding model length.
        parent=spec['exact_parent_quote'];heading=parent.splitlines()[0]
        if old['id'] in {'wave6-train-040','wave6-train-049'}:
            lead=next(line for line in parent.splitlines() if line.startswith('a) Bản chính'))
            added=heading+'\n'+lead
        elif old['id']=='wave6-train-041':
            added=heading+'\n'+next(line for line in parent.splitlines() if line.startswith('"2. Thành phần hồ sơ'))
        else:added=heading
        visible=added+'\n'+body
        facts=[dict(f) for f in old['required_facts']]
        if old['id']=='wave8b-035':facts[0]['fact']='Theo phiên bản nguồn Thông tư 14/2025/TT-BXD được trích, nâng hạng từ B lên C1 yêu cầu thời gian lái xe an toàn từ 02 năm trở lên.'
        candidates=[]
        for i,c in enumerate(old['candidates']):
            ispositive=c.get('label')=='positive' or c==positive
            candidates.append({'label':'positive' if ispositive else 'negative',
                'passage':visible if ispositive else passage(c),
                'canonical_family':c.get('canonical_family') or c.get('candidate_family') or old['canonical_family'],
                'prior_candidate_sha256':digest(c),'prior_candidate_index':i})
        q={'id':old['id'],'query':spec['proposed_query'],'required_facts':facts,
            'expected_answer':' '.join(f['fact'] for f in facts),'positive_passage':visible,
            'canonical_family':old['canonical_family'],'candidates':candidates,
            'prior_record_sha256':digest(old),'source_relative_only':True,'current_law_certified':False,
            'train_admitted':False,'source_parent_witness':spec}
        p=make_packet(q);p['proposed_record']=q;packets.append(p)
    aq=load_jsonl(appendix)[0]
    # Rebuild a clean proposal: old nested positive/negative verdicts are historical only.
    clean={'id':aq['id'],'query':aq['query'],'required_facts':aq['required_facts'],
        'expected_answer':aq['expected_answer'],'positive_passage':aq['positive_passage'],
        'canonical_family':aq['canonical_family'],'source_context_witnesses':aq['source_context_witnesses'],
        'source_locator':aq['source_locator'],'prior_record_sha256':aq['prior_record_sha256'],
        'source_relative_only':True,'current_law_certified':False,'train_admitted':False,
        'candidates':[{'label':c['label'],'passage':passage(c),'canonical_family':c['canonical_family'],
            'prior_candidate_sha256':digest(c)} for c in aq['candidates']]}
    p=make_packet(clean);p['proposed_record']=clean;packets.append(p)
    for p in packets:
        if p['preparation_holds']:raise ValueError(p['preparation_holds'])
        for c in p['candidates']:
            if len(tok.encode(p['query'],c['visible_passage']).ids)>384:raise ValueError('pair384:'+p['query_id'])
    return packets,inputs


def main():
    packets,inputs=build()
    write_stage(OUT,{'review-packets.jsonl':packets,'summary.json':{'proposed_questions':len(packets),
        'new_train_admissions':0,'gate':'PENDING_INDEPENDENT_CONTENT_REVIEW','provider_calls':0}},
        schema='train432-remaining-source-scoped-repairs-v1',inputs=inputs,passed=False)
    print('Five source-bound proposals; all pairs <=384; no admissions')


if __name__=='__main__':main()
