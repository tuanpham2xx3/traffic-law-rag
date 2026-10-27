"""Offline raw-evidence freeze of a corrected-source Silver DRAFT, never train admission."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
from pathlib import Path

from tools.data.coverage_campaign import digest, write
from tools.data.prepare_source_revision_review import CORRECTION, OLD, BASE, read, lines, jsonl, sha, verify_outputs
from tools.data.revision_review_client import RevisionClient
from tools.data.verify_reranker_negatives import accepts_negative

DEFAULT_ROOT=Path('reports/reranker-rejudge-20261027/scope-v2')


def compose_draft(positives, scope_reviews, semantic_reviews, negatives):
    """Consume already raw-rebuilt reviews, but recheck cross-stage revisions."""
    if len({p['id'] for p in positives})!=len(positives):raise ValueError('duplicate_positive_ids')
    sem={r['id']:r for r in semantic_reviews}
    if len(sem)!=len(semantic_reviews):raise ValueError('duplicate_semantic_ids')
    pos={p['id']:p for p in positives};ns=defaultdict(list)
    for n in negatives:
        p=pos.get(n['query_id'])
        # R2 can retain negatives of a query later excluded by semantic review;
        # it must never silently carry them into another query's output.
        if p is None:raise ValueError('unknown_negative_query')
        if (n.get('query')!=p['query'] or n.get('fact_revision_sha256')!=digest(p['required_facts'])
            or n.get('required_facts')!=[f['fact'] for f in p['required_facts']]):
            raise ValueError('negative_revision_mismatch:'+n['id'])
        if (n.get('verified_negative') is True and type(n.get('label')) is int and n['label']==0
            and accepts_negative(n.get('verdict'))):ns[p['id']].append(n)
    kept=[];kept_ns=[];quarantine=[]
    for p in positives:
        qid=p['id'];reasons=[];sr=scope_reviews.get(qid)
        if not sr or sr.get('positive_sha256')!=digest(p):raise ValueError('scope_positive_revision_mismatch:'+qid)
        if sr.get('admitted') is not True:reasons.append('scope_not_admitted')
        r=sem.get(qid)
        if r and r.get('positive_sha256')!=digest(p):raise ValueError('semantic_positive_revision_mismatch:'+qid)
        if not r:reasons.append('semantic_review_missing')
        else:
            if r.get('semantic_novelty') is not True:reasons.append('semantic_novelty_not_true')
            if r.get('uncertain_pair_ids'):reasons.append('semantic_neighbor_uncertain')
            if r.get('disputed_negative_ids'):reasons.append('negative_support_disputed')
            if r.get('hard_gate') not in ('verified_hard','documented_exemption'):reasons.append('hard_gate_not_passed')
        seen=set();distinct=[]
        for n in sorted(ns[qid],key=lambda n:n['id']):
            body=hashlib.sha256(n['candidate_passage_visible'].encode()).hexdigest()
            if body in seen:continue
            seen.add(body);distinct.append(n)
        ids={n['id'] for n in distinct}
        if len(distinct)<2:reasons.append('minimum2_distinct_verified_none_missing')
        if r and r.get('hard_gate')=='verified_hard':
            if not r.get('hard_negative_ids') or not set(r['hard_negative_ids']).issubset(ids):
                reasons.append('hard_proof_not_in_verified_negative_export')
        if r and r.get('hard_gate')=='documented_exemption':
            reason=r.get('hard_exemption_reason')
            if not isinstance(reason,str) or not reason.strip():reasons.append('exemption_reason_missing')
        if reasons:
            quarantine.append({'id':qid,'positive_sha256':digest(p),'reasons':reasons,'train_admitted':False})
            continue
        row={**p,'negative_ids':[n['id'] for n in distinct],
             'negative_passages':[n['candidate_passage_visible'] for n in distinct],
             'negative_count':len(distinct),'scope_review':sr,'semantic_review':r,
             'reviewer_type':'Gemini_Silver','manual_full_review':False,
             'train_admitted':False,'train_ready':False,'edition':'corrected-source-rejudge-silver-draft-v1'}
        kept.append(row);kept_ns.extend(distinct)
    return kept,kept_ns,quarantine


def verify_source_dependencies(root):
    """Pins are checked transitively, not merely the summary's PASS flag."""
    client=RevisionClient(root);client.check_gate()
    candidate=CORRECTION/'candidate-v5';verify_outputs(candidate)
    relation=CORRECTION/'relations-v2';manifest=read(relation/'manifest.json')
    for field in ('inputs','code'):
        for path,h in manifest[field].items():
            if sha(path)!=h:raise ValueError('relation_dependency_changed:'+path)
    for name,h in manifest['outputs'].items():
        if sha(relation/name)!=h:raise ValueError('relation_output_changed:'+name)
    for r in manifest['gold_inputs']:
        if sha(r['path'])!=r['sha256']:raise ValueError('gold_input_changed:'+r['path'])
    if read(relation/'summary.json')['gate']!='PASS_CONSERVATIVE_RELATIONS_FOR_REJUDGE':
        raise ValueError('relation_gate_not_pass')
    hold=read(OLD/'source-integrity-hold.json')
    if hold.get('active') is not True:raise ValueError('historical_source_hold_unexpectedly_changed')
    return client


def run(root=DEFAULT_ROOT,out=None):
    root=Path(root);out=Path(out) if out else root/'freeze-v1'
    if not out.resolve().is_relative_to(root.resolve()):
        raise ValueError('freeze_output_must_stay_inside_review_root')
    if out.exists():raise FileExistsError('Immutable freeze already exists; explicit new output required')
    client=verify_source_dependencies(root)
    # These functions inspect/rebuild packets and actual raw responses. None
    # sends a provider request; do not replace them with stored gate booleans.
    from tools.data.run_source_revision_review import configure
    from tools.data import coverage_scope_review
    from tools.data.review_source_revision_semantics import verify_negative_stage, audit as semantic_audit
    configure(root)
    scope_errors,scope_reviews=coverage_scope_review.verify_scope(root)
    if scope_errors:raise ValueError('raw_scope_integrity:'+repr(scope_errors))
    negative_audit=verify_negative_stage(root)
    sem_audit=semantic_audit(root)
    if negative_audit['gate']!='PASS_RAW_NEGATIVE_INTEGRITY':raise ValueError('raw_negative_integrity')
    if sem_audit['gate']!='PASS_RAW_SEMANTIC_INTEGRITY':raise ValueError('raw_semantic_incomplete')
    positives=lines(root/'positives-new.jsonl')
    semantic=read(root/'semantic-stage/edition-semantic-review.json')
    negatives=lines(root/'negative-stage/negative-new.jsonl')
    kept,ns,quarantine=compose_draft(positives,scope_reviews,semantic['query_reviews'],negatives)
    initial=read(client.budget_root/'quarantine-input.json')
    original=lines(BASE/'frozen-draft.jsonl')+lines(OLD/'positives-new.jsonl')
    if len({p['id'] for p in original})!=len(original):raise ValueError('original_duplicate_ids')
    original_ids={p['id'] for p in original};queued={p['id'] for p in positives};excluded={p['id'] for p in initial}
    if queued & excluded or queued|excluded!=original_ids:raise ValueError('original_workload_dispositions_incomplete')
    if sha(root/'positives-new.jsonl')!=sha(client.budget_root/'positives-new.jsonl'):
        raise ValueError('child_positive_queue_changed')
    decisions={r['chunk_id']:r for r in read(CORRECTION/'relations-v2/chunk-decisions.json')}
    inventory={r['source_id']:r for r in lines(root/'source-inventory.jsonl')}
    for p in kept:
        d=decisions[p['positive_chunk_id']];source=inventory[p['positive_chunk_id']]
        if d.get('eligible_for_rejudge_only') is not True or source['source_group']!=p['source_group']:
            raise ValueError('positive_outside_corrected_source_pool')
    for n in ns:
        if decisions[n['candidate_chunk_id']].get('eligible_for_rejudge_only') is not True:
            raise ValueError('negative_outside_corrected_source_pool')
    sample=root/'optional-answer-pilot-codex-review.json';sample_info=[]
    if sample.exists():
        packets=read(root/'scope-packets.json')
        for d in read(sample)['decisions']:
            if d['packet_sha256']!=digest(packets[d['id']]):raise ValueError('manual_sample_packet_changed')
            sample_info.append(d['id'])
    all_quarantine=[{'id':q['id'],'reasons':[q['reason']],'source_gate_disposition':q,'train_admitted':False} for q in initial]+quarantine
    if {p['id'] for p in kept}|{q['id'] for q in all_quarantine}!=original_ids:
        raise ValueError('final_workload_dispositions_incomplete')
    used=client.usage()
    if (used['reserved_or_sent_requests']>used['request_limit']
        or used['reported_usage'].get('total_tokens',0)>used['reported_token_limit']):
        raise ValueError('review_budget_bound_exceeded')
    summary={'gate':'PASS_REJUDGE_DRAFT' if kept else 'STOP_NOT_MET_NO_QUALIFIED_DRAFT',
             'target_gate':'PASS_TARGET550' if len(kept)>=550 else 'STOP_NOT_MET_TARGET550',
             'original_workload':len(original),'source_queue':len(positives),'draft_queries':len(kept),
             'draft_negatives':len(ns),'quarantined_queries':len(all_quarantine),
             'quarantine_reason_counts':dict(Counter(r for q in all_quarantine for r in q['reasons'])),
             'scope_admitted':sum(r['admitted'] is True for r in scope_reviews.values()),
             'raw_scope_integrity':'PASS','raw_negative_integrity':negative_audit,'raw_semantic_integrity':sem_audit,
             'reviewer':semantic['reviewer'],'reviewer_type':'Gemini_Silver',
             'Codex_actual_sample_review_ids':sample_info,'Codex_full_review_claimed':False,
             'usage':used,'train_ready':False,'train_admitted':0,'evaluation_ready':False,
             'old_source_hold_retained':True,'production_modified':False,
             'training_blockers':['Independent validation/test and same-protocol baseline remain required.',
                                  'Capture/verify deployed query/passage contract before training.',
                                  'Silver and finite neighbors are not expert certification or complete semantic relation proof.'],
             'limitations':['No present-law validity claim. Prose answer may be absent by the explicit reranker review contract.',
                            'Quarantine is not a wrong-answer count. No inherited verdict is certified only from a PASS flag.',
                            'Provider-reported usage and pending receipts are retained; unknown billing is not claimed zero.']}
    out.mkdir(parents=True)
    jsonl(out/'frozen-draft.jsonl',kept);jsonl(out/'frozen-negatives.jsonl',ns)
    write(out/'quarantine.json',all_quarantine);write(out/'summary.json',summary)
    report=f'''# Bản nháp Silver sau duyệt lại nguồn\n\nGate: **{summary['gate']}**; mục tiêu550: **{summary['target_gate']}**.\n\nTổng workload {len(original)}; giữ {len(kept)} câu với {len(ns)} đoạn không hỗ trợ đáp án đã được kiểm chứng, khác nội dung; cách ly {len(all_quarantine)} câu.\n\nR1/R2/R3 được dựng lại từ packet hiện hành và raw response thật. Nhãn là Gemini Silver. Codex thực tế chỉ lấy mẫu {len(sample_info)} packet ({', '.join(sample_info)}); không tuyên bố đã duyệt thủ công toàn bộ.\n\nChưa được train/deploy: còn validation/test độc lập, baseline cùng giao thức và kiểm query/passage thực tế của deployed runtime. Giữ source hold cũ. Số câu cách ly không phải tỷ lệ trả lời sai; chưa đo Recall/MRR/nDCG tại đây.\n\nBudget/usage: {used}. Đây là usage provider báo về; receipt pending vẫn giữ phần billing chưa rõ, không coi bằng0.\n\nHành động tiếp theo bị khóa: xử lý phần độ phủ/risk nhãn còn thiếu bằng revision có manifest riêng, rồi đánh giá độc lập trước khi train.\n'''
    (out/'REPORT.md').write_text(report,encoding='utf-8')
    # Include all actual parent/child raw and receipts; paths are relative to
    # shared budget root so the superseded protocol's billed work is retained.
    files={str(p.relative_to(client.budget_root)).replace('\\','/'):sha(p)
           for p in sorted(client.budget_root.rglob('*')) if p.is_file() and p!=out/'manifest.json'}
    external={name:h for name,h in read(root/'admission-gate.json')['inputs'].items()
              if not Path(name).resolve().is_relative_to(client.budget_root.resolve())}
    external.update({str(p):sha(p) for p in [Path(__file__),Path('tools/data/review_source_revision_semantics.py'),
        Path('tools/data/coverage_scope_review.py'),Path('tools/data/review_coverage_edition.py'),
        Path('tools/data/coverage_negatives.py'),Path('tools/data/revision_review_client.py'),
        OLD/'source-integrity-hold.json',CORRECTION/'relations-v2/manifest.json',CORRECTION/'candidate-v5/manifest.json']})
    write(out/'manifest.json',{'gate':summary['gate'],'review_root':str(root),'billing_root':str(client.budget_root),
                              'files_relative_to_billing_root':files,'external_inputs':external,
                              'train_ready':False,'train_admitted':0})
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    parser.add_argument('--out',type=Path);args=parser.parse_args()
    import json
    print(json.dumps(run(args.root,args.out),ensure_ascii=False))
