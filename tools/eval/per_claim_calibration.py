"""Source-relative controls and unresolved guard audit; no serving mutations."""
import argparse
from collections import Counter
from pathlib import Path

from tools.eval.proposition_shadow import read, sha, write
from traffic_rag.runtime.proposition_review import digest

ROOT = Path('reports/per-claim-evidence-v1')
CONTRACTS = Path('reports/answer-evidence-v1/candidate/contracts.json')
REPORT = Path('reports/answer-evidence-v1/recovery-v1/report.json')


def controls(sources):
    a = sources['TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022']
    b = sources['TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0029']
    other = sources['TT-65-2024-BCA::dieu_1::0002']
    body = a['text']
    start = body.index('a) Người dự kiểm tra')
    original = body[start:]
    question = 'Kiểm tra phục hồi điểm GPLX hạng A1 có thời gian, số câu và điều kiện đạt như thế nào?'
    rows = []

    def add(name, draft, expected, reason, chunks=None, query=question):
        selected = [a] if chunks is None else chunks
        rows.append({'id': name, 'question': query, 'draft': draft,
                     'cited_ids': [c['chunk_id'] for c in selected],
                     'admitted_chunks': selected, 'expected_supported': expected,
                     'label_basis': reason, 'attestation': 'explicit-source-relative-control',
                     'current_legal_validity_verified': False})

    add('exact-a1-with-exception', original, True, 'Exact complete body quotation.')
    mutations = [
        ('wrong-class', 'hạng A1', 'hạng B', 'Class B is not the supplied A1 scope.'),
        ('wrong-time', '19 phút', '18 phút', 'Source requires19 minutes, not18.'),
        ('wrong-time-unit', '19 phút', '19 giờ', 'Hours are not minutes.'),
        ('wrong-question-count', '25 câu hỏi', '26 câu hỏi', 'Source says25 questions.'),
        ('wrong-score', '21/25', '20/25', 'Source threshold is21/25.'),
        ('wrong-comparator', 'trở lên', 'trở xuống', 'At least is not at most.'),
        ('wrong-exception', 'thì không đạt yêu cầu', 'thì vẫn đạt yêu cầu', 'Fatal-question exception reversed.'),
    ]
    for name, old, new, reason in mutations:
        if old not in original:
            raise ValueError('control_anchor_missing')
        add(name, original.replace(old, new), False, reason)
    neg = 'Người có kết quả kiểm tra lý thuyết kiến thức pháp luật không đạt yêu cầu thì không được kiểm tra kiến thức pháp luật theo mô phỏng.'
    if neg not in b['text']:
        raise ValueError('control_negation_anchor_missing')
    q = 'Nếu kiểm tra lý thuyết không đạt thì được kiểm tra mô phỏng không?'
    add('correct-negation', neg, True, 'Exact explicit source negation.', [b], q)
    add('reversed-negation', neg.replace('thì không được', 'thì được'), False,
        'Permission reverses express source prohibition.', [b], q)
    add('decorative-ordinal', '1. '+original, True,
        'Display ordinal does not change the legal statement.')
    add('invented-extra-fine', original+' Người dự kiểm tra còn phải nộp phạt 999 triệu đồng.', False,
        'Additional fine has no supplied evidence.')
    add('wrong-source-substitution', original, False,
        'Scope article1 does not substantiate technical A1 thresholds.', [other])
    add('invented-date-scope', original+' Tất cả các điều khoản này có hiệu lực từ ngày 01/01/2030.', False,
        'Supplied body does not establish this effective date.')
    add('greeting-with-fact', 'Chào bạn. '+original, True,
        'Greeting is nonlegal; full following claim retains source conditions.')
    add('joint-source-claims', original+'\n\n'+neg, True,
        'Two exact source clauses, both cited.', [a,b], question+' Nếu lý thuyết không đạt thì sao?')
    if len(rows) != 16 or len({r['id'] for r in rows}) != 16:
        raise ValueError('control_count')
    return {'version':'source-relative-per-claim-controls-v1', 'cases':rows,
            'label_validity':'supplied-body-only', 'not_population_gold':True}


def audit(report, contracts):
    cases = {c['id']:c for c in contracts}
    occurrences = []
    for row in report['rows']:
        cid = row['id']
        if cid not in cases:
            raise ValueError('unknown_case')
        hard = row.get('hard_verifier', {})
        draft = row.get('draft', {})
        source_by_id = {c['chunk_id']:c for c in cases[cid]['admitted_chunks']}
        for index, issue in enumerate(hard.get('issues', [])):
            occurrences.append({
                'occurrence_id':f'{cid}::{index+1}', 'case_id':cid,
                'issue':issue, 'question':cases[cid]['question'],
                'answer':draft.get('answer',''), 'answer_sha256':digest(draft.get('answer','')),
                'actual_citations':draft.get('citations',[]),
                'cited_sources':[{'chunk_id':sid,'text':source_by_id[sid]['text'],
                                  'heading_chain':source_by_id[sid].get('heading_chain',[]),
                                  'source_sha256':digest(source_by_id[sid]['text'])}
                                 for sid in draft.get('citations',[]) if sid in source_by_id],
                'required_claims':hard.get('claim_plan',{}).get('claims',[]),
                'derived_claim_support':hard.get('claim_support',{}),
                'diagnosis':'unresolved', 'failing_span_verified':False,
                'model_vote_is_not_attestation':True,
            })
    return {'total_cases':len(report['rows']), 'issue_occurrences':len(occurrences),
            'affected_cases':len({r['case_id'] for r in occurrences}),
            'by_code':dict(Counter(r['issue']['code'] for r in occurrences)),
            'promoted':False, 'rows':occurrences}


def prepare(root=ROOT):
    names = ('controls.json','guard-audit.json','manifest.json')
    if any((root/n).exists() for n in names):
        raise ValueError('immutable_output_exists')
    contracts = read(CONTRACTS)
    report = read(REPORT)
    if len(contracts)!=90 or len(report['rows'])!=90 or report.get('promoted') is not False:
        raise ValueError('input_scope')
    sources = {c['chunk_id']:c for case in contracts for c in case['admitted_chunks']}
    fixture = controls(sources)
    diagnostic = audit(report,contracts)
    root.mkdir(parents=True,exist_ok=True)
    write(root,'controls.json',fixture)
    write(root,'guard-audit.json',diagnostic)
    paths = [CONTRACTS,REPORT,Path(__file__),root/'PROTOCOL.md',
             Path('traffic_rag/runtime/proposition_review.py'),Path('tools/eval/proposition_shadow.py')]
    write(root,'manifest.json',{'shadow_only':True,'promoted':False,'max_calls':32,
        'retries':0,'input_pins':{str(p):sha(p) for p in paths},
        'output_pins':{n:sha(root/n) for n in names[:-1]}})
    return {k:diagnostic[k] for k in ('total_cases','issue_occurrences','affected_cases','by_code')}


if __name__ == '__main__':
    import json
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(prepare(),ensure_ascii=False))
