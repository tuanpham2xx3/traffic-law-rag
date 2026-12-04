"""Prepare a corrected question/label proposal, preserving all historical data."""
from __future__ import annotations
import json
import shutil
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, sha_bytes, write_stage
from tools.data.all33_wave_authoring_preflight import check_authoring_preflight

PARENT = ROOT / 'reports/all33-coverage-v2-r25-carried-aliases'
BASE = ROOT / 'reports/all33-coverage-v2-r26-reviewed-extra-facts'
OUT = ROOT / 'reports/all33-r26-next50-label-proposal-v1'
TOKENIZER = ROOT / 'reports/train332-colab-v2/tokenizer/tokenizer.json'
SOURCE = ROOT / 'data/laws/unified37/v1'

EXTRA = [
    ('au::8c8e65fa85de149021cbe6be', 'Theo khoản 5 Điều 2 Luật Đường bộ 2024, hành lang an toàn đường bộ được tính từ vị trí nào và có mục đích gì?',
     'Là dải đất dọc hai bên đất của đường bộ, tính từ mép ngoài phần đất để bảo vệ, bảo trì đường bộ ra hai bên, nhằm bảo đảm an toàn giao thông, tầm nhìn xe chạy và hạn chế ảnh hưởng đến môi trường xung quanh.'),
    ('au::b9fadb25655e00c7259edb77', 'Theo khoản 2 Điều 3 Thông tư 12/2025/TT-BXD, tải trọng trục xe được hiểu như thế nào?',
     'Là khối lượng toàn bộ của xe phân bố trên mỗi trục xe hoặc cụm trục xe.'),
]


def main():
    units = {u['unit_id']:u for u in load_jsonl(PARENT / '02-answer-units/answer-units.jsonl')}
    membership = {m['unit_id']:m['component_id'] for m in load_jsonl(PARENT / '03-components/unit-membership.jsonl')}
    split = {s['component_id']:s['split'] for s in load_jsonl(PARENT / '04-split/component-split.jsonl')}
    slots = load_jsonl(PARENT / '05-allocation/question-slots.jsonl')
    receipts = []
    for uid, question, answer in EXTRA:
        u = units[uid]; cid = membership[uid]
        if not u.get('semantic_reviewed') or u['disposition'] != 'eligible' or split[cid] != 'train':
            raise ValueError('extra_fact_not_reviewed_frozen_train:' + uid)
        slot = {'slot_id':'extra-fact::' + uid, 'unit_id':uid, 'component_id':cid,
                'instrument_id':u['instrument_id'], 'source_id':u['source_id'], 'source_sha256':u['source_sha256'],
                'family':u['family'], 'split':'train', 'topic':u['topic'], 'priority':u['priority'],
                'status':'authorized', 'authoring_authorized':True, 'train_admitted':False,
                'allocation_basis':'separately_read_distinct_atomic_fact_within_existing_train_component'}
        slots.append(slot)
        receipts.append({'unit_id':uid, 'quote_sha256':u['quote_sha256'], 'source_sha256':u['source_sha256'],
                         'question':question, 'expected_answer':answer, 'reviewer':'Codex /root', 'independent':False,
                         'scope':'Read exact definition; corridor boundary and axle-load definition are distinct from previously selected actor/vehicle-mass facts.'})
    if BASE.exists() or OUT.exists():
        raise ValueError('immutable_output_exists')
    for stage in ('02-answer-units','03-components','04-split'):
        shutil.copytree(PARENT / stage, BASE / stage)
    targets = json.loads((PARENT / '05-allocation/coverage-targets.json').read_text(encoding='utf-8'))
    targets.update(authorized_train_slots=len(slots), additional_reviewed_distinct_facts=2,
                   quota_derivation='51 first-per-component slots plus two separately reviewed definitions; no paraphrase duplicates')
    write_stage(BASE / '05-allocation', {'question-slots.jsonl':slots, 'coverage-targets.json':targets,
                'additional-fact-receipts.jsonl':receipts, 'blockers.jsonl':[]}, schema='all33-extra-reviewed-fact-allocation-v1',
                inputs=[PARENT / '05-allocation/manifest.json', BASE / '04-split/manifest.json', Path(__file__)], passed=True)
    preflight = check_authoring_preflight(reports_root=BASE, requested_count=50)
    if not preflight['passed']: raise ValueError(preflight)

    old = load_jsonl(ROOT / 'reports/all33-r24-next50-question-draft-v1/questions.jsonl')
    excluded = {1,10,17,23,37}
    chosen = []
    by_uid = {s['unit_id']:s for s in slots}
    for index,q in enumerate(old,1):
        if index in excluded: continue
        if q['unit_id'] not in by_uid: raise ValueError('old_unit_not_authorized:' + q['id'])
        chosen.append((q['unit_id'], q['question'], q['expected_answer']))
    # Preserve the source, change the claim from already-trained cargo securing
    # to the explicit criteria governing which height rule is referenced.
    chosen = [(uid,
        'Theo khoản 6 bổ sung bởi Điều 2 Thông tư 19/2026/TT-BXD, chiều cao xếp hàng trên rơ moóc không chở công te nơ căn cứ vào những đặc điểm nào?',
        'Căn cứ vào kiểu loại có mui hoặc không có mui và khối lượng hàng hóa chuyên chở theo thiết kế được ghi trong giấy chứng nhận kiểm định; chiều cao tương ứng theo khoản 1, khoản 2 Điều 16.') if uid == old[7]['unit_id'] else (uid,q,a)
        for uid,q,a in chosen]
    units51 = load_jsonl(ROOT / 'reports/all33-coverage-v2-r24-semantic-closed/05-allocation/question-slots.jsonl')[50:]
    replacement_text = [
        ('Theo Điều 1 Luật Đường bộ 2024, luật điều chỉnh những hoạt động nào?', 'Luật quy định về hoạt động đường bộ và quản lý nhà nước về hoạt động đường bộ.'),
        ('Theo khoản 10 Điều 28 Luật Đường bộ 2024, công trình đang khai thác không đáp ứng lưu lượng vận tải phải được xử lý theo hướng nào?', 'Phải từng bước đầu tư, xây dựng, nâng cấp, cải tạo để bảo đảm yêu cầu kỹ thuật theo tiêu chuẩn đường bộ.'),
        ('Theo khoản 3 Điều 12 Luật Đường bộ 2024, tỷ lệ đất dành cho giao thông trên đất xây dựng đô thị nằm trong khoảng bao nhiêu?', 'Từ 11% đến 26%, phù hợp với tiêu chuẩn về trình độ phát triển cơ sở hạ tầng và kiến trúc cảnh quan khu vực nội thành, nội thị của từng loại đô thị theo quy định liên quan.'),
    ]
    for s,(q,a) in zip(units51,replacement_text):
        u=units[s['unit_id']]
        if a is None:
            # Require a manually authored answer before constructing the proposal.
            raise ValueError('manual_answer_needed:' + u['unit_id'] + ':' + u['quote'])
        chosen.append((s['unit_id'],q,a))
    chosen += EXTRA
    if len(chosen)!=50: raise ValueError('expected50')
    build_proposal(chosen, units, by_uid, preflight)


def build_proposal(chosen, units, by_uid, preflight):
    tok=Tokenizer.from_file(str(TOKENIZER)); tok.no_truncation(); tok.no_padding()
    questions=[]
    for i,(uid,q,a) in enumerate(chosen,1):
        u=units[uid]; s=by_uid[uid]
        raw=(SOURCE/u['source_md']).read_bytes(); txt=raw.decode('utf-8-sig')
        if sha_bytes(raw)!=u['source_sha256'] or txt[u['char_start']:u['char_end']]!=u['raw_quote']:
            raise ValueError('source_changed:' + uid)
        passage='\n'.join(dict.fromkeys(x for x in [u['heading_context'],u['inherited_clause_context'],u['quote']] if x))
        count=len(tok.encode(q,passage).ids)
        if count>384 or len(tok.encode(q,add_special_tokens=False).ids)>64: raise ValueError('token_overflow:' + uid)
        questions.append({'id':f'all33-r26-{i:03d}', 'slot_id':s['slot_id'], 'unit_id':uid,
            'query':q,'expected_answer':a,'required_facts':[{'fact':a,'quote':u['quote']}],
            'source_id':u['source_id'],'instrument_id':u['instrument_id'],'canonical_family':u['family'],
            'component_id':s['component_id'],'source_md':u['source_md'],'source_sha256':u['source_sha256'],
            'source_quote_sha256':u['quote_sha256'],'source_char_start':u['char_start'],'source_char_end':u['char_end'],
            'physical_pages':u['physical_pages'],'pdf_bindings':u['pdf_bindings'],
            'positive_passage':passage,'positive_pair_tokens':count,'train_admitted':False})
    # Cross-topic proposals are source-bound, but semantic labels remain proposals
    # until a second reviewer reads every query/answer and candidate passage.
    negatives=[]
    for q in questions:
        candidates=[n for n in questions if n['component_id']!=q['component_id'] and n['instrument_id']!=q['instrument_id']]
        # Prefer fixed distinct domains; no retriever-hardness claim.
        preferred=sorted(candidates,key=lambda n:(not ('phần đường xe chạy' in n['query']),not ('625' in n['expected_answer']),n['id']))
        selected=[]
        for n in preferred:
            if any(p['component_id']==n['component_id'] for p in selected):continue
            if len(tok.encode(q['query'],n['positive_passage']).ids)>384:continue
            selected.append(n)
            if len(selected)==2:break
        if len(selected)!=2:raise ValueError('negative_pool_insufficient')
        for n in selected:
            negatives.append({'query_id':q['id'],'candidate_unit_id':n['unit_id'],'candidate_component_id':n['component_id'],
                              'candidate_source_id':n['source_id'],'candidate_source_sha256':n['source_sha256'],
                              'candidate_family':n['canonical_family'],'candidate_passage':n['positive_passage'],
                              'proposed_label':'negative','mining_kind':'cross_topic_easy_proposal',
                              'reviewed':False,'train_admitted':False})
    write_stage(OUT,{'questions.jsonl':questions,'negative-proposals.jsonl':negatives,'preflight.json':preflight,
                    'summary.json':{'questions':50,'negative_proposals':100,'train_admissions':0,
                                    'gate':'HOLD_INDEPENDENT_LABEL_AND_PROTECTED_SCOPE_REVIEW'}},
                schema='all33-r26-next50-label-proposal-v1',inputs=[BASE/'05-allocation/manifest.json',Path(__file__),TOKENIZER],passed=False)
    print(json.dumps({'questions':50,'negative_proposals':100,'out':str(OUT),'train_admissions':0}))


if __name__=='__main__':main()
