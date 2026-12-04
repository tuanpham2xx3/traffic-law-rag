"""Correct independent-review HOLDs in a new immutable proposal edition."""
import copy
import json
import re
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def typography(s):
    s=re.sub(r'(?<=[^\W\d_])(?=\d)',' ',s)
    return re.sub(r'(?<=\d)(?=[^\W\d_])',' ',s)


def main():
    parent=ROOT/'reports/missing12-next50-label-proposal-v1'
    review=ROOT/'reports/missing12-next50-independent-review-v1'
    for s in (parent,review):
        if e:=_verify_stage_manifest(s):raise ValueError(e)
    qs=load_jsonl(parent/'questions.jsonl');ns=load_jsonl(parent/'negative-proposals.jsonl');receipts=[]
    updates={
      6:('Theo NĐ165/2024, khi lập dự án đầu tư xây dựng đường bộ có phải xác định phương án báo hiệu và chiếu sáng không?',None),
      15:('Theo bản nguồn NĐ168/2024, cá nhân và tổ chức xếp hàng lên ô tô không phải xi téc chất lỏng vượt trọng tải trên10% đến50% bị phạt thế nào?',None),
      26:('Theo bản nguồn TT79/2024, xe nhập khẩu theo hợp đồng thương mại không có dữ liệu hải quan điện tử dùng chứng nhận nguồn gốc nào?',
          'Tờ khai nguồn gốc xe nhập khẩu theo quy định đối với xe nhập khẩu theo hợp đồng thương mại.'),
      36:(None,'Ngày01 tháng7 năm2027.'),
    }
    for i,q in enumerate(qs,1):
        before=copy.deepcopy(q)
        if i in updates:
            query,answer=updates[i]
            if query is not None:q['query']=query
            if answer is not None:q['expected_answer']=answer
        q['query']=typography(q['query']);q['expected_answer']=typography(q['expected_answer'])
        q['required_facts'][0]['fact']=q['expected_answer']
        if i not in updates:
            for key in ('query','expected_answer'):
                if re.sub(r'\s','',before[key])!=re.sub(r'\s','',q[key]):raise ValueError('noncosmetic_unreviewed_change')
        receipts.append(dict(query_id=q['id'],change='scope_or_fact_correction' if i in updates else 'whitespace_only_typography',
            reason={6:'Restrict to clause1 project stage; do not overextend to design stage.',
                    15:'Make the non-liquid-tanker condition explicit in query.',
                    26:'Restore frozen commercial-import origin fact; do not switch to diplomatic temporary import.',
                    36:'Remove2026comparison unsupported by the selected positive.'}.get(i,'Only whitespace changed; character stream preserved.'),
            positive_source_passage_changed=before['positive_passage']!=q['positive_passage'],train_admitted=False))
    tok_path=ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'
    tok=Tokenizer.from_file(str(tok_path));tok.no_truncation();tok.no_padding()
    for q in qs:q['positive_pair_tokens']=len(tok.encode(q['query'],q['positive_passage']).ids)
    by={q['id']:q for q in qs}
    for n in ns:n['pair_tokens']=len(tok.encode(by[n['query_id']]['query'],n['candidate_passage']).ids)
    if max([q['positive_pair_tokens'] for q in qs]+[n['pair_tokens'] for n in ns])>384:raise ValueError('pair384_overflow')
    if any(r['positive_source_passage_changed'] for r in receipts):raise ValueError('unexpected_positive_mutation')
    summary=dict(gate='REVIEW_CORRECTIONS_INDEPENDENT_REJUDGMENT_PENDING',questions=50,negatives=100,
        semantic_changed_queries=[qs[i-1]['id'] for i in updates],cosmetic_only_queries=46,
        source_passages_changed=0,max_positive_tokens=max(q['positive_pair_tokens'] for q in qs),
        max_negative_tokens=max(n['pair_tokens'] for n in ns),train_admissions=0)
    write_stage(ROOT/'reports/missing12-next50-label-proposal-v2',
        {'questions.jsonl':qs,'negative-proposals.jsonl':ns,'change-receipts.jsonl':receipts,
         'preflight.json':json.loads((parent/'preflight.json').read_text(encoding='utf-8')),'summary.json':summary},
        schema='missing12-independent-review-corrected-proposal-v2',
        inputs=[parent/'manifest.json',review/'manifest.json',tok_path,Path(__file__)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
