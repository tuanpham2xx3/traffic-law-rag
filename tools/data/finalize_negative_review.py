"""Apply explicit Codex source-relative reviews; never impersonate API judgments."""
import hashlib
import json
from collections import Counter

from tokenizers import Tokenizer
from tools.data import verify_reranker_negatives as n


def main():
    positives, _, candidates, passages, _ = n.build_jobs()
    state = json.loads((n.ROOT/'negative-state.json').read_text(encoding='utf-8'))
    packets = json.loads((n.ROOT/'codex-review-packets.json').read_text(encoding='utf-8'))
    reasons = {
        's500_0070': 'Đoạn này áp dụng sau 01 ngày và trong 07 ngày, thu 50%; không chứng minh mức thu sau 07 ngày.',
        's500_0084': 'Đoạn chỉ quy định giá kiểm định lại sau 7 ngày; không có tỷ lệ phần di chuyển, phần nâng hay tính năng có giá cao nhất.',
        's500_0091': 'Đoạn quy định miễn và giảm giá kiểm định lại cùng ngày; không quy định giá kiểm định riêng phần nâng.',
        's500_0494': 'Đoạn quy định nội dung điều tra và tạm giữ của cơ quan có thẩm quyền; không quy định nghĩa vụ tại hiện trường và nơi báo tin của người gây tai nạn.',
        's500_0495': 'Đoạn quy định tuần đường, bảo trì và phát hiện xâm phạm; không có thành phần số hiệu đường cao tốc.',
    }
    excluded = {
        's500_0022': ('full', [0]), 's500_0093': ('full', [0]),
        's500_0265': ('partial', [0]), 's500_0466': ('full', [0]),
        's500_0490': ('full', [0]),
        's500_0105': ('uncertain', []), 's500_0119': ('uncertain', []),
    }
    reviews = []
    selected = []
    for job in packets:
        qid = job['query_id']
        if qid in reasons:
            selected.append((job, reasons[qid]))
        else:
            support, facts = excluded[qid]
            verdict = dict(id=job['id'], support=support, supported_fact_indices=facts,
                           uncertain=support=='uncertain', needs_external_context=False,
                           reason=('Đoạn mở đầu đã chứa fact về mục đích tạm giữ hoặc pháp luật hình sự; không được gán negative.'
                                   if support!='uncertain' else
                                   'Quy định cùng ngày tương tự nhưng khác loại phương tiện và biểu giá; giữ unlabeled để tránh false negative.'))
            reviews.append((job, verdict))
    index = next(i for i,s in enumerate(candidates) if s['chunk_id']=='ND-168-2024::dieu_5::khoan_2::0060')
    source = candidates[index]; full = passages[index]
    tokenizer = Tokenizer.from_file(str(n.TOKENIZER))
    for p in positives:
        if p['id'] not in excluded:
            continue
        visible, tokens, end = n.visible_passage(tokenizer, p['query'], full)
        job = dict(id=p['id']+'::neg::'+hashlib.sha256(source['chunk_id'].encode()).hexdigest()[:12],
                   query_id=p['id'], query=p['query'], required_facts=[f['fact'] for f in p['required_facts']],
                   candidate_chunk_id=source['chunk_id'], candidate_group=source['group_id'],
                   candidate_doc_id=source['doc_id'], candidate_passage_visible=visible,
                   candidate_passage=full, visible_char_end=end, pair_tokens=tokens,
                   mining_kind='manual_easy_replacement', lexical_score=None,
                   passage_sha256=hashlib.sha256(full.encode()).hexdigest())
        selected.append((job, 'Đoạn chỉ nói thủ tục tước giấy phép và phối hợp hình thức xử phạt; không nêu mục đích tạm giữ, danh sách Điều 16, giá kiểm định hay thủ tục điều tra tai nạn có dấu hiệu tội phạm.'))
    for job, reason in selected:
        reviews.append((job, dict(id=job['id'], support='none', supported_fact_indices=[],
                                 uncertain=False, needs_external_context=False, reason=reason)))
    name = 'codex-negative-adjudication.json'
    raw = dict(reviewer='Codex', review_type='source_relative_manual_llm_adjudication',
               expert_certified=False, api_requests=0,
               response={'verdicts':[v for _,v in reviews]}, packets=[j for j,_ in reviews])
    n.dump(name, raw)
    digest = hashlib.sha256((n.ROOT/name).read_bytes()).hexdigest()
    for job, verdict in reviews:
        valid = n.accepts_negative(verdict)
        state['rows'][job['id']] = dict(**job, verdict=verdict, verified_negative=valid,
                                       label=0 if valid else None, judge_response=name,
                                       prompt_sha256=digest, reviewer='Codex',
                                       status='silver_negative' if valid else 'unlabeled_review')
    state['manual_reviews'] = [name]
    n.dump('negative-state.json', state)
    print(json.dumps({'manual_pairs':len(reviews), 'accepted':len(selected)}, ensure_ascii=False))


if __name__=='__main__':
    main()
