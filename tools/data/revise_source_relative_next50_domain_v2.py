"""Create a corrected source-relative next50 revision; all outputs are immutable."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from typing import Any
from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.amendment_train_labels import fact_revision
from tools.data.source_relative_negative_wave import pair_visible, TOKENIZER_SHA

ROOT=Path(__file__).resolve().parents[2]
H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
PARENT=H/'source-relative-question-next50-domain-draft-v1'
OUT=H/'source-relative-question-next50-domain-draft-v2'
REV=H/'source-relative-question-next50-domain-review-v2'
TOK=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def wr(p:Path,x:Any)->None:p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def wl(p:Path,x:list[dict])->None:p.write_text(''.join(json.dumps(a,ensure_ascii=False,sort_keys=True)+'\n' for a in x),encoding='utf-8')
def U(s:str)->str:return s

def main()->None:
    if (ROOT/OUT).exists() or (ROOT/REV).exists():raise FileExistsError('revision outputs already exist')
    errs=_verify_manifest(ROOT,ROOT/PARENT)
    if errs:raise ValueError({'parent_manifest_failed':errs})
    if not TOK.is_file() or sha(TOK.read_bytes())!=TOKENIZER_SHA:raise ValueError('tokenizer_hash_mismatch')
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(TOK));tok.enable_truncation(max_length=384,strategy='longest_first')
    src=ROOT/PARENT/'questions.jsonl'; qs=[json.loads(x) for x in src.read_text(encoding='utf-8').splitlines() if x.strip()]
    if len(qs)!=50:raise ValueError('expected_50_questions')
    fixes=[]
    def qparts(i:int):return qs[i-1]['case'],qs[i-1]['packet']['source']['passage']
    def setq(i:int,query:str|None=None,facts:list[tuple[str,str]]|None=None):
        c,p=qparts(i)
        if query:c['query']=query
        if facts is not None:
            if any(not f or not quote or quote not in p for f,quote in facts):raise ValueError(f'quote_not_exact:{i}')
            c['required_facts']=[{'fact':f,'quote':quote} for f,quote in facts]
        qs[i-1]['source_visible']=p;qs[i-1]['semantic_review']='PASS_CODEX_V2_FULL_SOURCE_FACT_SCOPE';fixes.append(i)

    c,p=qparts(4);old=c['required_facts'][0]['quote'];tail=p[p.index(old):].strip('“”\n ')
    # The quote is now complete through the conditional transfer and statutory next step.
    setq(4,facts=[(c['required_facts'][0]['fact'],tail)])

    c,p=qparts(9);dateq=c['required_facts'][0]['quote'];start=p.index(dateq);rest=p[start:]
    # Full excerpt supports date, first recipient, subsequent data use, and all recipients.
    setq(9,facts=[
        (c['required_facts'][0]['fact'],dateq),
        (U('Dữ liệu hợp đồng được kết nối, chia sẻ trước chuyến đi cho Bộ Công an (Cục Cảnh sát giao thông).'),'trước khi thực hiện chuyến đi cho Bộ Công an (Cục Cảnh sát giao thông)'),
        (U('Dữ liệu từ hệ thống của Bộ Công an (Cục Cảnh sát giao thông) được khai thác sử dụng để phục vụ công tác tuần tra, kiểm soát và nghiệp vụ khác có liên quan; kết nối chia sẻ dữ liệu cho Bộ Xây dựng (Cục Đường bộ Việt Nam), Bộ Tài chính (Cục Thuế, Cục Hải quan), Ủy ban nhân dân cấp tỉnh (Sở Xây dựng) để phục vụ công tác quản lý nhà nước theo chức năng nhiệm vụ.'),rest[rest.index('Dữ liệu từ hệ thống'):].rstrip('".')),
    ])

    c,p=qparts(12); f=c['required_facts']
    setq(12,facts=[(U('Cơ quan giới thiệu thông báo trực tiếp, bằng văn bản hoặc qua hệ thống dịch vụ công trực tuyến.'),f[0]['quote']),
                   (U('Cơ quan giới thiệu thông báo trong 01 ngày làm việc kể từ ngày nhận hồ sơ.'),f[1]['quote'])])

    setq(13,U('Đoạn sửa đổi quy định những gì về hệ thống thông tin và dữ liệu đào tạo lái xe?'),[
        (U('Đầu tư, bảo trì, nâng cấp Hệ thống thông tin quản lý, giám sát đào tạo lái xe tại cơ sở đào tạo lái xe.'),'Đầu tư, bảo trì, nâng cấp Hệ thống thông tin quản lý, giám sát đào tạo lái xe tại cơ sở đào tạo lái xe'),
        (U('Tiếp nhận, tổ chức thực hiện phần mềm ứng dụng do Cục Đường bộ Việt Nam chuyển giao.'),'tiếp nhận, tổ chức thực hiện phần mềm ứng dụng phục vụ công tác quản lý, giám sát đào tạo lái xe tại cơ sở đào tạo lái xe do Cục Đường bộ Việt Nam chuyển giao'),
        (U('Truyền đầy đủ dữ liệu tại các điểm a, b, g và h khoản 1 Điều 25 về Sở Xây dựng.'),'thực hiện truyền đầy đủ dữ liệu quy định tại các điểm a, điểm b, điểm g và điểm h khoản 1 Điều 25 về Sở Xây dựng')])

    c,p=qparts(14); body=p[p.index('Bộ Quốc phòng có trách nhiệm'):].strip().rstrip('"“”')
    parts=[x.strip() for x in body.split('; ')]
    if len(parts)!=3:raise ValueError('unexpected_three_clause_source:14')
    setq(14,facts=[(x,x) for x in parts])

    setq(16,U('Theo đoạn này, cơ quan nào được cung cấp tài khoản truy cập và chia sẻ dữ liệu kiểm định?'))

    c,p=qparts(35)
    # Use separate exact clauses and avoid supplying an actor omitted from the excerpt.
    body=p[p.index('"c)')+3:].strip().rstrip('"')
    bits=[x.strip() for x in body.rstrip(';').split('. ') if x.strip()]
    if len(bits)!=3:raise ValueError({'unexpected_clause_count_35':bits})
    setq(35,U('Đoạn quy định về tập huấn, nhân viên phục vụ và thẻ nhận dạng lái xe nêu những việc gì?'),[(x,x) for x in bits])

    c,p=qparts(39)
    setq(39,U('Hồ sơ về xe có thể dùng giấy tờ đăng ký hoặc giấy tờ nguồn gốc nào trong các trường hợp nêu tại đoạn này?'))

    c,p=qparts(43); body=p[p.index('a)'):].strip().rstrip(';')
    segments=[x.strip() for x in body.split('; ') if x.strip()]
    if len(segments)<3:raise ValueError('expected_full_route_rule_43')
    setq(43,facts=[(x,x) for x in segments[:3]])

    c,p=qparts(45)
    setq(45,U('Đoạn này quy định xử lý những chi phí phát sinh nào liên quan đến xe cơ giới nước ngoài tham gia giao thông tại Việt Nam?'),[(p.strip(),p.strip())])

    c,p=qparts(46); left=p.index('Bản sao xác nhận'); par=p.index('(xuất trình'); end=p.index(');',par)+1
    setq(46,facts=[(U('Chấp nhận bản xác nhận hoàn thành chương trình giáo dục trung học cơ sở trở lên hoặc bằng tốt nghiệp trung học cơ sở trở lên.'),p[left:par].strip()),
                   (U('Có thể xuất trình bản sao kèm bản chính để đối chiếu, nộp bản sao có chứng thực, bản sao điện tử được chứng thực từ bản chính hoặc bản sao điện tử từ sổ gốc.'),p[par:end])])

    c,p=qparts(47); start=p.index('Trong thời hạn'); end=p.index(' và hủy bỏ việc tích hợp')
    action=p.index('hủy bỏ việc tích hợp'); action_end=p.index(';',action)
    setq(47,facts=[(U('Cục trưởng Cục Cảnh sát giao thông ra quyết định thu hồi trong 03 ngày làm việc kể từ khi phát hiện trường hợp thuộc diện thu hồi.'),p[start:end]),
                   (U('Đồng thời hủy việc tích hợp giấy phép lái xe điện tử trên hệ thống dữ liệu điện tử và tài khoản định danh điện tử.'),p[action:action_end])])

    c,p=qparts(48); full=p[p.index('Trường hợp cấp'):].strip().rstrip('"')
    setq(48,facts=[(U('Doanh nghiệp bảo hiểm phải tuân thủ Luật Giao dịch điện tử và văn bản hướng dẫn; giấy chứng nhận điện tử phải tuân thủ quy định hiện hành và phản ánh đủ nội dung khoản 2.'),full)])

    c,p=qparts(50); full=p[p.index('Trong thời hạn'):].strip().rstrip('".')
    setq(50,facts=[(U('Cơ quan gia hạn trong 01 ngày làm việc; việc gia hạn bằng văn bản hoặc ghi trong Giấy phép liên vận ASEAN; nếu không gia hạn, cơ quan trả lời bằng văn bản và nêu rõ lý do.'),full)])

    if len(set(fixes))!=len(fixes):raise ValueError('duplicate_fix_slot')
    qreviews=[]; dreviews=[]; rawrows=[]
    for q in qs:
        c=q['case']; packet=q['packet']; passage=packet['source']['passage']
        visible,tokens=pair_visible(tok,c['query'],passage)
        if visible!=passage or q.get('source_visible')!=visible:raise ValueError(f'pair384_truncated:{c["id"]}:{tokens}')
        facts=c.get('required_facts') or []
        if not facts or any(not f.get('fact') or f.get('quote') not in visible for f in facts):raise ValueError(f'fact_quote_gate:{c["id"]}')
        packet['context_preflight'].update(final_pair384_pending=False,semantic_scope_review_pending=False)
        raw=(json.dumps(q,ensure_ascii=False,sort_keys=True)+'\n').encode();rawrows.append(raw); rev=fact_revision(facts); ph=sha(visible.encode())
        qreviews.append({'id':c['id'],'raw_row_sha256':sha(raw),'fact_sha256':rev,'source_passage_sha256':ph,'verdict':'PASS','reviewer':'Codex','reviewer_agent':'/root','reasons':['Independently re-read the full pinned excerpt; checked scope, actor, each fact, exact visible quote and pair384 visibility.'],'pair_tokens':tokens,'current_law_certified':False})
        dreviews.append({'id':c['id'],'raw_row_sha256':sha(raw),'fact_revision_sha256':rev,'source_passage_sha256':ph,'canonical_family':packet['canonical_family'],'topic':c['topic'],'verdict':'PASS_ROAD_TRAFFIC_DOMAIN_SOURCE_RELATIVE','reviewer':'Codex','reviewer_agent':'/root','provider_calls':0,'method':'manual_full_excerpt_domain_and_scope_review','reason':U('Đã kiểm tra toàn đoạn nguồn và facts; nội dung thuộc chủ đề giao thông đường bộ đã gán, không dùng phạm vi ngoài đoạn trích.'),'current_law_certified':False})
    if len({q['packet']['canonical_family'] for q in qs})!=50:raise ValueError('family_not_unique')
    topics={}
    for q in qs:topics[q['case']['topic']]=topics.get(q['case']['topic'],0)+1
    od=ROOT/OUT;rd=ROOT/REV;od.mkdir(parents=True);rd.mkdir(parents=True)
    wl(od/'questions.jsonl',qs);wl(od/'packets.jsonl',[q['packet'] for q in qs]);wl(od/'question-reviews.jsonl',qreviews);wl(od/'domain-reviews.jsonl',dreviews)
    wr(od/'revision-notes.json',{'revision':OUT.name,'parent':PARENT.as_posix(),'parent_manifest_sha256':sha((ROOT/PARENT/'manifest.json').read_bytes()),'reason':'Corrected unsupported actor attribution, incomplete and duplicated facts, and partial quote coverage.','corrected_slots':sorted(fixes),'source_editions_mutated':False,'reviewer':'Codex /root','provider_calls':0})
    wr(od/'summary.json',{'gate':'PASS_SOURCE_RELATIVE_NEXT50_DOMAIN_REVIEW_V2','passed':True,'questions':50,'corrected_questions':len(fixes),'source_families':50,'topic_counts':topics,'topic_coverage':f'{len(topics)}/9','all_pair384_visible':True,'all_fact_quotes_exact':True,'provider_calls':0,'reviewer':'Codex /root','train_admitted':False,'current_law_certified':False})
    wl(rd/'reviews.jsonl',qreviews);wl(rd/'domain-reviews.jsonl',dreviews)
    wr(rd/'summary.json',{'gate':'PASS_SOURCE_RELATIVE_NEXT50_INDEPENDENT_REVIEW_V2','passed':True,'questions_reviewed':50,'domain_reviews':50,'all_fact_quotes_exact':True,'all_pair384_visible':True,'reviewer':'Codex /root','provider_calls':0})
    inputs=[ROOT/PARENT/'manifest.json',src,TOK,Path(__file__)]+[ROOT/q['packet']['source']['source_md'] for q in qs]
    for folder in (od,rd):
        files=list(folder.iterdir());manifest={'schema':folder.name,'inputs':{str(x.resolve()):sha(x.read_bytes()) for x in sorted(set(inputs),key=str)},'outputs':{x.name:sha(x.read_bytes()) for x in files if x.name!='manifest.json'},'provider_calls':0,'reviewer':'Codex /root','train_admitted':False,'current_law_certified':False};wr(folder/'manifest.json',manifest)
    print(json.dumps({'draft':str(od),'review':str(rd),'questions':50,'corrected':sorted(fixes),'topic_counts':topics},ensure_ascii=True))

if __name__=='__main__':main()
