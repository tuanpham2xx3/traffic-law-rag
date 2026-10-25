"""Immutable-source correction edition; changed facts invalidate prior judgments."""
import copy
import hashlib
import html
import json
from collections import Counter
from tokenizers import Tokenizer
from tools.data.refill_reranker_500 import ROOT
from tools.data.repair_reranker_dataset import TOKENIZER,audit_pair,runtime_text_function,CORPUS
from tools.data.verify_reranker_negatives import accepts_negative,visible_passage

REPAIRS={
 's500_0105': ['Thiết bị, xe máy chuyên dùng kiểm định lại cùng ngày, trong giờ làm việc với lần kiểm định đầu tiên được miễn thu đối với lần kiểm định lại 1 và 2.', 'Từ lần kiểm định lại thứ 3 trở đi trong cùng ngày, mỗi lần thu bằng 50% mức giá quy định tại Biểu 2.'],
 's500_0133': ['Xe cơ giới kiểm định lại sau 01 ngày và trong thời hạn 07 ngày, không kể ngày nghỉ theo chế độ, tính từ ngày kiểm định lần đầu, mỗi lần thu bằng 50% giá quy định tại Biểu 1.'],
 's500_0134': ['Hạng giấy phép lái xe trong Công an nhân dân sau khi đổi tương ứng với hạng giấy phép lái xe được cấp trước đó.', 'Giấy phép lái xe hạng CX do Bộ Quốc phòng cấp được đổi sang giấy phép lái xe trong Công an nhân dân hạng C theo điểm e khoản 1 Điều 31 được dẫn chiếu trong nguồn.'],
 's500_0303': ['Khi vận chuyển hàng rời, vật liệu xây dựng, phế thải bằng ô tô phải che đậy kín, không để rơi vãi xuống đường, gây ra tiếng ồn hoặc bụi bẩn trong suốt quá trình vận chuyển.', 'Chiều cao tối đa của hàng hóa phải thấp hơn mép trên thành thùng xe tối thiểu 10 cm.'],
 's500_0316': ['Quyết định tịch thu phải ghi đầy đủ nhãn hiệu, số loại, loại xe, số máy, số khung, dung tích xi lanh; năm sản xuất đối với xe quy định niên hạn sử dụng.'],
 's500_0318': ['Trường hợp tai nạn giao thông có người chết phải giữ nguyên hiện trường.', 'Trường hợp tai nạn giao thông có người chết phải che đậy thi thể.'],
 's500_0319': ['Khoảng cách lắp đặt giữa hai cột Km liền kề là 1.000 mét; trường hợp đặc biệt có thể lớn hơn hoặc nhỏ hơn 1.000 mét.'],
}
DUPLICATES={'s500_0093':'s500_0022','s500_0490':'s500_0466'}


def corrected_facts(row):
    if row['id'] not in REPAIRS:return copy.deepcopy(row['required_facts'])
    old=row['required_facts']
    result=[{'fact':f,'quote':old[i if row['id']=='s500_0134' else 0]['quote']} for i,f in enumerate(REPAIRS[row['id']])]
    if row['id']=='s500_0134':result[1]['quote']+=' theo quy định tại điểm e khoản 1\nĐiều 31 Thông tư này.'
    return result


def main():
    target=ROOT/'corrected-v1';target.mkdir(exist_ok=True)
    source=ROOT/'positive_candidates.jsonl'
    positives=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines() if l.strip()]
    state=json.loads((ROOT/'negative-state.json').read_text(encoding='utf-8'))
    corpus={r['chunk_id']:r for r in (json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines())}
    token=Tokenizer.from_file(str(TOKENIZER));textfn=runtime_text_function()
    revised=[];negatives=[];changes=[];reviews=[];errors=[];content_dedup=[];duplicate_rows=[]
    for p in positives:
        if p['id'] in DUPLICATES:
            duplicate_rows.append({'removed':p,'keep_query_id':DUPLICATES[p['id']],
                                   'alternate_positive_status':'pending_positive_validation'})
            continue
        row=copy.deepcopy(p);row['required_facts']=corrected_facts(p)
        if p['id'] in REPAIRS:
            if 'judge' in row:row['historical_judge']=row.pop('judge')
            changes.append({'id':p['id'],'old_facts':p['required_facts'],'new_facts':row['required_facts'],
                            'reviewer':'Codex','basis':'Existing source quote; no question or legal source changed.'})
        quotes=[f['quote'] for f in row['required_facts']]
        check=audit_pair(token,row['query'],row['passage'],quotes)
        if not check['all_evidence_visible'] or any(q not in row['passage'] for q in quotes):errors.append(p['id']+':positive_visibility')
        if textfn(corpus[row['positive_chunk_id']])!=row['passage']:errors.append(p['id']+':source_mismatch')
        row['token_audit']=check;row['edition']='corrected-v1';row['train_admitted']=False
        if p['id'] in REPAIRS:
            row['previous_judge_scope']='Old fact revision only; superseded for corrected facts.'
            row['positive_fact_review']={'reviewer':'Codex','status':'source_relative_supported','expert_certified':False}
        accepted=[];seen=set()
        # Only previously accepted pairs are reconsidered. Old unlabeled/full/partial stay historical.
        for old in state['rows'].values():
            if old['query_id']!=p['id'] or not old['verified_negative']:continue
            n=copy.deepcopy(old)
            if p['id'] in REPAIRS:
                n['required_facts']=[f['fact'] for f in row['required_facts']]
                n['supersedes_judge_response']=old['judge_response']
                # A bare reference to the exact requested confiscation decision is unresolved.
                reference_uncertain=p['id']=='s500_0316' and 'Riêng đối với xe thuộc danh mục cấm nhập khẩu' in n['candidate_passage_visible']
                reason={
                    's500_0105':'Đoạn về hợp tác quốc tế hoặc thủ tục tước giấy phép, không quy định miễn lần 1–2 hay thu 50% Biểu 2 khi kiểm định lại cùng ngày.',
                    's500_0133':'Đoạn về hợp tác quốc tế hoặc kiểm định thiết bị chuyên dùng sau 7 ngày, không hỗ trợ mức 50% Biểu 1 cho xe cơ giới sau 01 ngày và trong 07 ngày.',
                    's500_0134':'Đoạn nói đổi mẫu GPLX khi thôi nhiệm vụ an ninh, không trừ điểm khi bị tước, hoặc hóa đơn đăng kiểm; không xác định hạng tương ứng hay CX sang C.',
                    's500_0303':'Đoạn về chở quá người, báo hiệu hàng vượt trước/sau trên mô tô hoặc thẩm quyền xử phạt; không quy định che đậy ô tô và chiều cao thấp hơn thành thùng 10 cm.',
                    's500_0316':'Đoạn chỉ nêu hóa đơn bán xe tịch thu hoặc vị trí biển quảng cáo; không liệt kê đặc điểm xe phải ghi trong quyết định tịch thu.',
                    's500_0318':'Đoạn nói cung cấp danh tính, ở lại hiện trường hoặc biểu phí kiểm định; không hỗ trợ nghĩa vụ giữ nguyên hiện trường hay che đậy thi thể khi có người chết.',
                    's500_0319':'Đoạn nói vị trí/khoảng cách cột quảng cáo hoặc hợp tác quốc tế; không quy định khoảng cách cột Km 1.000 mét và ngoại lệ.',
                }[p['id']]
                verdict=dict(id=n['id'],support='uncertain' if reference_uncertain else 'none',supported_fact_indices=[],
                             uncertain=reference_uncertain,needs_external_context=reference_uncertain,
                             reason='Đoạn dẫn chiếu đúng loại quyết định tịch thu cần đối chiếu nguồn được dẫn; giữ uncertain.' if reference_uncertain else reason)
                n.update(verdict=verdict,reviewer='Codex',judge_response='fact-rejudgments.json',
                         verified_negative=accepts_negative(verdict),label=0 if accepts_negative(verdict) else None,
                         status='silver_negative' if accepts_negative(verdict) else 'unlabeled_review')
                n.pop('prompt_sha256',None)
                n['review_packet_sha256']=hashlib.sha256(json.dumps({'query':n['query'],'facts':n['required_facts'],'visible':n['candidate_passage_visible']},ensure_ascii=False,sort_keys=True).encode()).hexdigest()
                reviews.append(n)
            if not n['verified_negative']:continue
            visible,tokens,end=visible_passage(token,row['query'],n['candidate_passage'])
            if (visible,tokens,end)!=(n['candidate_passage_visible'],n['pair_tokens'],n['visible_char_end']):errors.append(n['id']+':token_mismatch')
            if n['candidate_passage']!=textfn(corpus[n['candidate_chunk_id']]):errors.append(n['id']+':source_mismatch')
            fingerprint=hashlib.sha256(n['candidate_passage'].encode()).hexdigest()
            if fingerprint in seen:
                content_dedup.append({'query_id':p['id'],'dropped_candidate':n['candidate_chunk_id'],'reason':'identical passage content within query'})
                continue
            seen.add(fingerprint);accepted.append(n)
        if len(accepted)<2:errors.append(p['id']+':fewer_than_2_distinct_negatives')
        negatives+=accepted
        row['negative_passages']=[n['candidate_passage'] for n in accepted]
        row['negative_ids']=[n['candidate_chunk_id'] for n in accepted]
        row['negative_count']=len(accepted);revised.append(row)
    def dump(name,data):(target/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    for name,data in [('fact-changes.json',changes),('removed-duplicates.json',duplicate_rows),
                      ('content-dedup.json',content_dedup),('fact-rejudgments.json',{'reviewer':'Codex','expert_certified':False,'pairs':reviews})]:dump(name,data)
    for name,data in [('draft.jsonl',revised),('negatives.jsonl',negatives)]:
        (target/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    report=dict(gate='PASS_TARGETED_REPAIR' if not errors else 'STOP_NOT_MET',errors=errors,
                original_queries=500,corrected_queries=len(revised),fact_rows_repaired=len(changes),
                removed_duplicate_queries=len(duplicate_rows),rejudged_pairs=len(reviews),
                newly_uncertain=sum(not n['verified_negative'] for n in reviews),
                deduped_negative_pairs=len(content_dedup),negative_pairs=len(negatives),
                min_negatives=min(r['negative_count'] for r in revised),
                negative_count_distribution=dict(Counter(r['negative_count'] for r in revised)),
                source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                corpus_sha256=hashlib.sha256(CORPUS.read_bytes()).hexdigest(),
                tokenizer_sha256=hashlib.sha256(TOKENIZER.read_bytes()).hexdigest(),
                train_ready=False,train_admitted=0,
                limitations=['Targeted source-relative Silver repair, not exhaustive expert review.',
                             'Historical full/partial/unlabeled judgments for changed facts are not reusable without rejudgment.',
                             'Independent validation/test deferred. Production query capture pending.'])
    dump('summary.json',report)
    cards=[]
    for r in revised:
        if r['id'] in REPAIRS:
            cards.append('<details open><summary>'+html.escape(r['id']+' | '+r['query'])+'</summary><pre>'+html.escape(json.dumps({'facts':r['required_facts'],'passage':r['passage'],'negatives':[n for n in negatives if n['query_id']==r['id']]},ensure_ascii=False,indent=2))+'</pre></details>')
    (target/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>Sửa 7 fact</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto}pre{white-space:pre-wrap;line-height:1.5}details{border:1px solid #aaa;margin:10px;padding:15px}</style><h1>7 fact đã sửa; 2 câu trùng đã loại khỏi draft</h1><pre>'+html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre>'+''.join(cards),encoding='utf-8')
    dump('manifest.json',{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in target.iterdir() if f.is_file() and f.name not in ('manifest.json','integrity.json','REPORT.md')})
    print(json.dumps(report,ensure_ascii=False))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
