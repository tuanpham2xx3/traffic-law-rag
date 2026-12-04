"""Propose source-bound fixes after actual independent review; no TRAIN admission."""
from __future__ import annotations
import json
import re
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.train432_normalize_metadata import SOURCE,digest
from tools.data.build_train432_positive_review import make_packet,passage

DOCS=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents'
OUT=ROOT/'reports/train432-pretrain-v1/02-semantic-repair-proposal'
QUARANTINE={'next50-026':'Source is Appendix06 survey requirements, not Article10 permit criteria. Correct legal locator/family and relation/split authorization required before re-admission.'}
REPAIRS={
 'wave-b-06':{'query':'Theo Nghị định 156/2024, biển số AAAAA (A>4) hoặc ABCDE (A<B<C<D<E, A>4) đưa ra đấu giá lại sau lần thứ hai có giá khởi điểm bao nhiêu cho ô tô và xe máy?',
     'fact_prefix':'Đối với biển số AAAAA (A>4) hoặc ABCDE (A<B<C<D<E, A>4) đưa ra đấu giá lại sau lần thứ hai: '},
 'wave6-train-015':{'query':'Trong hồ sơ dự sát hạch cấp lại giấy phép lái xe do quá hạn hoặc mất và quá hạn theo khoản 3 Điều 16 Thông tư 12/2025/TT-BCA, khi giấy phép lái xe quân sự bị mất cần giấy tờ xác nhận nào?',
     'context_source':'TT-12-2025-BCA-PART1.md','context_prefix':'3. Hồ sơ đề nghị sát hạch cấp giấy phép lái xe do quá thời hạn sử dụng, do giấy phép lái xe mất và quá thời hạn sử dụng'},
 'wave8b-002':{'query':'Theo điểm d khoản 3 Điều 29 được sửa đổi bởi Thông tư 17/2026/TT-BXD, Sở Xây dựng sử dụng dữ liệu từ những hệ thống nào để phục vụ thanh tra, kiểm tra?',
     'context_source':'TT-14-2025-BXD-PART2.md','context_prefix':'Điều 29. Sở Xây dựng'},
 'wave8b-011':{'query':'Cơ sở đào tạo lái xe tiếp nhận phần mềm ứng dụng quản lý, giám sát đào tạo lái xe do cơ quan nào chuyển giao?',
     'fact':'Cơ sở đào tạo lái xe tiếp nhận, tổ chức thực hiện phần mềm ứng dụng quản lý, giám sát đào tạo lái xe do Cục Đường bộ Việt Nam chuyển giao.',
     'context_source':'TT-14-2025-BXD-PART2.md','context_prefix':'Điều 30. Cơ sở đào tạo lái xe'},
 'wave8b-012':{'query':'Ủy ban An toàn Giao thông Quốc gia phối hợp với Quỹ bảo hiểm xe cơ giới thực hiện những hoạt động nào?',
     'fact':'Ủy ban An toàn Giao thông Quốc gia phối hợp với Quỹ bảo hiểm xe cơ giới trong tuyên truyền, giáo dục; đề phòng, hạn chế tổn thất; chi hỗ trợ nhân đạo theo quy định.',
     'context_source':'ND-67-2023.md','context_prefix':'Điều 70. Trách nhiệm của Ủy ban An toàn Giao thông Quốc gia'},
 'wave8b-021':{'query':'Khi thôi không còn phục vụ trong lực lượng Công an, người có giấy phép lái xe trong Công an nhân dân làm thủ tục đổi giấy phép ở đâu và cần làm gì để đối chiếu?',
     'context_source':'TT-12-2025-BCA-PART1.md','context_prefix':'1. Yêu cầu đối với việc đổi giấy phép lái xe trong Công an nhân dân khi thôi không còn phục vụ trong lực lượng Công an'},
 'wave8b-037':{'fact':'Xe ô tô chở người từ 08 chỗ trở lên (không kể chỗ của người lái xe) kinh doanh vận tải, xe ô tô đầu kéo, xe cứu thương và xe cứu hộ giao thông đường bộ phải lắp thiết bị ghi nhận hình ảnh người lái xe.'},
 'wave8b-045':{'query':'Theo quy trình cấp Giấy phép vận tải loại A, E và loại B, C, F, G lần đầu trong năm được sửa đổi tại khoản 4 Điều 20 Nghị định 218/2026, tổ chức, đơn vị kinh doanh vận tải nộp hồ sơ bằng những hình thức nào?'},
 'wave9-019':{'context_source':'TT-12-2025-BCA-PART1.md','context_prefix':'Điều 36. Trách nhiệm Phòng Cảnh sát giao thông'},
 'wave9-028':{'context_source':'ND-158-2024-PART1.md','context_prefix':'Điều 68. Bộ Thông tin và Truyền thông'},
 'wave9-039':{'context_source':'ND-67-2023.md','context_prefix':'Điều 69. Trách nhiệm của Bộ Tư lệnh Bộ đội Biên phòng'},
 'all33-r26-023':{'fact':'Dịch vụ kiểm định và miễn kiểm định lần đầu cho xe cơ giới (không bao gồm xe mô tô, xe gắn máy); và xe máy chuyên dùng.'},
}


def source_witness(path: Path, quote: str) -> dict:
    raw=path.read_bytes();text=raw.decode('utf-8-sig')
    if not quote or text.count(quote)!=1:raise ValueError('source_quote_not_unique:'+str(path))
    start=text.index(quote)
    return {'path':str(path.resolve()),'source_sha256':sha_bytes(raw),'char_start':start,
            'char_end':start+len(quote),'quote':quote,'quote_sha256':sha_bytes(quote.encode('utf8'))}


def context(spec: dict) -> tuple[str,list[dict]]:
    if 'context_source' not in spec:return '',[]
    path=DOCS/spec['context_source'];text=path.read_text(encoding='utf-8-sig')
    lines=[line for line in text.splitlines() if line.startswith(spec['context_prefix'])]
    if len(lines)!=1:raise ValueError('context_prefix_ambiguous:'+spec['context_prefix'])
    return lines[0],[source_witness(path,lines[0])]


def main():
    originals=load_jsonl(SOURCE/'train.jsonl');packets=[];changes=[];sources=set()
    tok=Tokenizer.from_file(str(ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'));tok.no_truncation();tok.no_padding()
    for old in originals:
        spec=REPAIRS.get(old['id'])
        if not spec:continue
        p=old.get('positive') or old['candidates'][0];original_text=old.get('positive_passage') or passage(p)
        prefix,witnesses=context(spec);text='\n'.join(x for x in (prefix,original_text) if x)
        facts=[dict(f) if isinstance(f,dict) else {'fact':str(f)} for f in old['required_facts']]
        if 'fact' in spec:
            if len(facts)!=1:raise ValueError('expected_single_fact:'+old['id'])
            facts[0]['fact']=spec['fact']
        if 'fact_prefix' in spec:
            for f in facts:f['fact']=spec['fact_prefix']+f['fact']
        query=spec.get('query',old['query']);candidates=[]
        for i,c in enumerate(old['candidates']):
            positive=c.get('label')=='positive' or c==p
            visible=text if positive else passage(c)
            if len(tok.encode(query,visible).ids)>384:raise ValueError('pair384_repair:'+old['id'])
            candidates.append({'label':'positive' if positive else 'negative',
                'passage':visible,'canonical_family':c.get('canonical_family') or c.get('candidate_family') or old['canonical_family'],
                'prior_candidate_sha256':digest(c),'prior_candidate_index':i,
                'source_binding_basis':'unchanged pinned original source receipt plus exact added context' if positive else 'unchanged pinned original negative passage',
                'source_context_witnesses':witnesses if positive else [],
                'source_md':c.get('source_md'),'source_sha256':c.get('source_sha256')})
        q={'id':old['id'],'query':query,'required_facts':facts,
           'expected_answer':' '.join(f['fact'] for f in facts),'canonical_family':old['canonical_family'],
           'positive_passage':text,'candidates':candidates,'prior_record_sha256':digest(old),
           'source_context_witnesses':witnesses,'current_law_certified':False,
           'source_relative_only':True,'train_admitted':False,'semantic_repair_pending_independent_review':True}
        packet=make_packet(q);packet['proposed_record']=q;packet['repair_spec']=spec
        packets.append(packet);sources.update(Path(w['path']) for w in witnesses)
        changes.append({'query_id':old['id'],'old_record_sha256':digest(old),'new_record_sha256':digest(q),
                        'source_witnesses':witnesses,'repair_spec':spec})
    if len(packets)!=12:raise ValueError('expected12_source_bound_repairs')
    write_stage(OUT,{'repair-review-packets.jsonl':packets,'change-ledger.jsonl':changes,
        'quarantine.jsonl':[{'query_id':qid,'reason':reason} for qid,reason in QUARANTINE.items()],
        'summary.json':{'proposed_repairs':12,'quarantined_questions':1,'gate':'PENDING_INDEPENDENT_REPAIR_REVIEW','new_admissions':0}},
        schema='train432-semantic-repair-proposal-v1',inputs=[SOURCE/'manifest.json',SOURCE/'train.jsonl',Path(__file__),*sorted(sources)],passed=False)
    print('12 proposed source-bound fixes; one appendix scope quarantined; no admissions')


if __name__=='__main__':main()
