"""Explicit worker corrections proposed for root approval; raw outputs immutable."""
import copy
import json
from pathlib import Path
from tools.data.question_pool_proposition_pilot import PROMPT,ATOM_POLICY,safe_sender,validate
from tools.data.question_pool_semantic_review import BoundedClient,write
from tools.data.question_pool_coverage_inventory import digest


def export():
    root=Path('reports/question-pool-semantic-review-v1')
    first=root/'denominator-pilot-v1';complex=root/'denominator-complex-pilot-v2'
    output=root/'denominator-pilot-corrections-v3';output.mkdir(exist_ok=False)
    initial=json.loads((first/'results.json').read_text(encoding='utf8'))
    full=json.loads((complex/'results.json').read_text(encoding='utf8'))
    packets=json.loads((first/'packets.json').read_text(encoding='utf8'))
    bodies={b['unit_id']:b for p in packets for b in p['bodies']}
    units=[];table=[]
    for batch in full:
        for original in batch['response']['units']:
            unit=copy.deepcopy(original);uid=batch['id']+'::'+unit['id'];unit['id']=uid
            unit.update(canonical_family='ND-151-2024::dieu_11',correction_author='Codex /root/pool_coverage_design',root_review_receipt_pending=True)
            disposition='retained_source_faithful_per_parent_review_message'
            if batch['id'].endswith('batch_1') and original['id']=='p3':
                target=bodies['sourcebody:9900b21c7ee9cc0e5bb7f9ca']
                unit.update(standalone_denominator_unit=False,unit_kind='reference_dependency',dependencies=[dict(source_unit_id=target['unit_id'],quote=target['text'],relation='Điều11 khoản1 điểmb refers Điều11 khoản2 điểma')])
                disposition='reference_dependency_not_new_standalone_coverage'
            elif batch['id'].endswith('batch_2') and original['id']=='p10':
                unit['fact']=unit['fact'].replace('thôngผ่าน','thông qua');disposition='corrected_generated_script'
            elif batch['id'].endswith('batch_3') and original['id']=='p1':
                unit['fact']='Thông tin về hành vi vi phạm trong Cơ sở dữ liệu về xử lý vi phạm hành chính về trật tự, an toàn giao thông đường bộ gồm: (1) hành vi vi phạm; (2) thời gian vi phạm; (3) địa điểm vi phạm; (4) quy định tại văn bản quy phạm pháp luật về xử phạt vi phạm hành chính trong lĩnh vực trật tự, an toàn giao thông đường bộ.'
                disposition='corrected_four_item_list_attachment'
            units.append(unit);table.append(dict(id=uid,disposition=disposition,raw_fact=original['fact'],proposed_fact=unit['fact'],root_review_receipt_pending=True))
    for original in initial[0]['response']['units']:
        unit=copy.deepcopy(original);unit.update(id='ND-176-2024::dieu_9::'+original['id'],canonical_family='ND-176-2024::dieu_9',root_review_receipt_pending=True)
        units.append(unit)
    tt=initial[2]['response']['units'];locator=copy.deepcopy(tt[0]);locator['subject']=None
    write(output/'amendment-locators.json',[dict(locator,unit_kind='heading_locator',standalone_denominator_unit=False,reason='Heading only; generic subject removed')])
    # Split four compound units into eight independent conditional/action branches.
    facts=[
      'Cá nhân nộp 01 bộ hồ sơ đến cơ sở bồi dưỡng kiến thức pháp luật về giao thông đường bộ đã cấp chứng chỉ.',
      'Trường hợp cơ sở bồi dưỡng đã cấp chứng chỉ không còn hoạt động, cá nhân nộp 01 bộ hồ sơ cho Sở Xây dựng nơi quản lý cơ sở đã cấp chứng chỉ tại Trung tâm Phục vụ hành chính công cấp tỉnh hoặc cấp xã bằng hình thức trực tiếp, qua dịch vụ bưu chính hoặc qua cổng dịch vụ công quốc gia.',
      'Trong thời hạn 02 ngày làm việc kể từ ngày nhận đủ hồ sơ hợp lệ, người đứng đầu cơ sở bồi dưỡng kiến thức pháp luật về giao thông đường bộ hoặc Sở Xây dựng cấp lại chứng chỉ.',
      'Trường hợp không cấp lại chứng chỉ, người đứng đầu cơ sở bồi dưỡng kiến thức pháp luật về giao thông đường bộ hoặc Sở Xây dựng phải trả lời bằng văn bản và nêu rõ lý do.',
      'Việc trả chứng chỉ bản giấy được thực hiện tại cơ sở bồi dưỡng kiến thức pháp luật về giao thông đường bộ.',
      'Trường hợp trả bản điện tử tại cơ sở bồi dưỡng kiến thức pháp luật về giao thông đường bộ thì đăng tải trên Hệ thống thông tin chứng chỉ bồi dưỡng kiến thức pháp luật về giao thông đường bộ tại cơ sở bồi dưỡng kiến thức pháp luật về giao thông đường bộ.',
      'Trường hợp do Sở Xây dựng cấp, bản điện tử được trả qua Cổng Dịch vụ công quốc gia hoặc Hệ thống thông tin giải quyết thủ tục hành chính cấp tỉnh hoặc cấp xã.',
      'Trường hợp chứng chỉ do Sở Xây dựng cấp và cá nhân có nhu cầu nhận bản giấy thì được cấp bổ sung.'
    ]
    for i,fact in enumerate(facts):
        parent=tt[1+i//2];unit=dict(id='TT-17-2026-BXD::dieu_8::branch_'+str(i+1),canonical_family='TT-17-2026-BXD::dieu_8',fact=fact,quote=parent['quote'],source_unit_id=parent['source_unit_id'],road_domain=True,classification='normative',source_relative=True,granularity='branch-action-v2',parent_extraction_id=parent['id'],root_review_receipt_pending=True,correction_author='Codex /root/pool_coverage_design')
        assert unit['quote'] in bodies[unit['source_unit_id']]['text']
        units.append(unit);table.append(dict(id=unit['id'],disposition='compound_branch_split_proposed',proposed_fact=fact,root_review_receipt_pending=True))
    (output/'proposed-units.jsonl').write_text(''.join(json.dumps(u,ensure_ascii=False)+'\n' for u in units),encoding='utf8')
    write(output/'root-review-table.json',table)
    write(output/'summary.json',dict(proposed_units=len(units),nd151_rows=35,nd151_reference_only=1,nd176_administrative_units=3,tt17_branch_units=8,root_review_receipt_pending=True,verified_denominator=None))
    write(output/'manifest.json',dict(inputs={str(p):digest(p) for p in [first/'results.json',complex/'results.json',first/'packets.json']},outputs={p.name:digest(p) for p in output.iterdir()}))
    # One remaining complex packet, same source bytes and safe raw wire sender.
    fourth=json.loads((complex/'all-packets.json').read_text(encoding='utf8'))[3]
    completion=root/'denominator-complex-completion-v3';completion.mkdir(exist_ok=False)
    write(completion/'packet.json',fourth);raw=completion/'raw';raw.mkdir()
    client=BoundedClient(raw,'ag/gemini-3-flash',budget_root=root,send=safe_sender(raw),policy=dict(request_limit=180,token_reservation_limit=6000000,authorization='Parent authorized one remaining complex article packet call after corrections'))
    result,name=client.request(PROMPT+ATOM_POLICY+'Extract only bodies; dependency_context is scope only. '+json.dumps(fourth,ensure_ascii=False))
    errors=validate(fourth,result.get('response')) if result.get('ok') else ['provider_failed']
    write(completion/'result.json',dict(raw_receipt=name,response=result.get('response'),validation_errors=errors,root_review_pending=True))
    write(completion/'manifest.json',dict(inputs={str(complex/'all-packets.json'):digest(complex/'all-packets.json')},outputs={str(p.relative_to(completion)):digest(p) for p in completion.rglob('*') if p.is_file()}))
    print(json.dumps(dict(corrections=str(output),completion=str(completion),errors=errors,units=len((result.get('response') or {}).get('units',[])))))


if __name__=='__main__':export()
