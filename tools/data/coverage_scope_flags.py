"""Offline risk routing supplement; never changes immutable AI packets/verdicts."""
import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from tools.data import coverage_campaign as campaign

POLICY='scope-risk-manual-followup-v1'


def norm(text):
    text=unicodedata.normalize('NFD',str(text).lower().replace('đ','d'))
    return ' '.join(''.join(c for c in text if unicodedata.category(c)!='Mn').split())


def scope_risk_flags(packet):
    """Risk cues route human/Codex review, not automatic legal judgments."""
    query=norm(packet.get('query',''));source=packet.get('full_source','');s=norm(source)
    answer=norm(packet.get('answer',''));flags=[]
    broad_enumeration=bool(re.search(r'loai\b.*\bnao|gom\b.*\bgi|nhung\b.*\bnao|tat ca|toan bo',query))
    broad_condition=bool(re.search(r'khi nao|dieu kien|truong hop nao|duoc phep\b.*\bkhi',query))
    broad_predicate=bool(re.search(r'duoc xac dinh tu dau|xac dinh\b.*\bthe nao|tinh tu dau',query))
    def add(code,reason,detector_text):
        flags.append({'code':code,'reason':reason,'cue_evidence':detector_text,
            'mandatory_manual_review':True,'automatic_rejection':False})
    exceptions=list(re.finditer(r'\btru\b|ngoai tru|khong ap dung|ngoai\b.*\btruong hop',s))
    if exceptions:
        add('source_exception_requires_scope_check',
            'Nguồn có ngoại lệ; đối chiếu riêng ngoại lệ với phạm vi câu hỏi, answer và từng fact, không tin AI PASS đơn lẻ.',
            source)
    qualifiers=len(re.findall(r'\bdoi voi\b|\btruong hop\b',s))
    if (broad_predicate or broad_condition or broad_enumeration) and qualifiers>=2:
        add('broad_predicate_with_multiple_qualifiers',
            'Câu hỏi rộng nhưng cùng passage có nhiều nhánh đối tượng/trường hợp; cần kiểm answer không bỏ nhánh áp dụng.',source)
    requirement_cues=len(re.findall(r'\bphai\b|\bthi\b|\bchi duoc\b|bao dam|cac quy dinh sau',s))
    if broad_condition and requirement_cues>=2:
        add('broad_condition_with_multiple_requirements',
            'Câu hỏi khi nào/điều kiện cần kiểm tất cả mệnh đề phải/thì/chỉ được, không chỉ lấy một điểm thuận tiện.',source)
    sibling_text='\n'.join(str(c.get('runtime_text','')) for c in packet.get('sibling_context',[]) if isinstance(c,dict))
    sibling_items=bool(re.search(r'(?:^|\n|;)\s*[a-zđ]\)',sibling_text,re.I))
    if broad_enumeration and (sibling_items or 'bao gom' in s or 'gom co' in s):
        add('broad_enumeration_with_sibling_items',
            'Câu hỏi liệt kê cần so các mục lân cận; một mục a không chứng minh toàn bộ danh sách.',sibling_text or source)
    omitted=packet.get('omitted_article_sibling_count',0)
    if (broad_enumeration or broad_condition or broad_predicate) and (packet.get('context_truncated') is True or isinstance(omitted,int) and omitted>0):
        add('broad_scope_with_bounded_context',
            'Context phát hiện lỗi có cắt/bỏ sibling; phải kiểm thủ công phần cần cho phạm vi, không suy luận phần bỏ qua không có quy định.',
            {'omitted_article_sibling_count':omitted,'context_truncated':packet.get('context_truncated',False)})
    if (broad_condition or broad_predicate) and len(re.findall(r'\bthi\b|\bphai\b|\bdoi voi\b',s))>len(re.findall(r'\bthi\b|\bphai\b|\bdoi voi\b',answer))+1:
        add('question_predicate_requires_clause_alignment',
            'Nhiều mệnh đề nguồn so với answer ngắn: đối chiếu chủ ngữ–điều kiện–kết quả từng nhánh; đây chỉ là cảnh báo, không kết luận thiếu.',source)
    return flags


def build_report(packets,ai_reviews=None):
    ai_reviews=ai_reviews or {};rows={}
    for qid,packet in packets.items():
        flags=scope_risk_flags(packet)
        rows[qid]={'id':qid,'positive_sha256':packet.get('positive_sha256'),
            'packet_sha256':campaign.digest(packet),'flags':flags,'manual_review_required':bool(flags),
            'ai_scope_admitted':ai_reviews.get(qid,{}).get('admitted')}
    return {'policy':POLICY,'reviewer_type':'deterministic_risk_router','queries':rows,
        'query_count':len(rows),'mandatory_manual_review_ids':[qid for qid,row in rows.items() if row['manual_review_required']],
        'flag_counts':dict(Counter(f['code'] for row in rows.values() for f in row['flags'])),
        'automatic_rejections':0,'unflagged_implies_supported':False,'train_ready':False,
        'limitations':['Cue flags are neither semantic rejection nor acceptance and can overflag ordinary legal phrasing.',
            'Every flag requires recorded manual follow-up; retain the minimum10% stratified review for unflagged wave cases.',
            'AI scope packets/verdicts are unchanged. This supplement cannot erase an earlier Codex veto or replace raw source review.']}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=campaign.ROOT);args=parser.parse_args()
    packetpath=args.root/'scope-packets.json';packets=json.loads(packetpath.read_text(encoding='utf-8'))
    reviewpath=args.root/'scope-review.json';review=json.loads(reviewpath.read_text(encoding='utf-8')) if reviewpath.exists() else {}
    result=build_report(packets,review.get('query_reviews',{}))
    result['input_sha256']={str(packetpath):hashlib.sha256(packetpath.read_bytes()).hexdigest()}
    if reviewpath.exists():result['input_sha256'][str(reviewpath)]=hashlib.sha256(reviewpath.read_bytes()).hexdigest()
    campaign.write(args.root/'scope-risk-flags.json',result)
    print(json.dumps({'query_count':result['query_count'],'manual_review_required':len(result['mandatory_manual_review_ids']),'flag_counts':result['flag_counts']},ensure_ascii=False))


if __name__=='__main__':main()
