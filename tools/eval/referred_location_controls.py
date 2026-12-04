"""60 deterministic locator controls, NOT answer accuracy or independent gold."""
from pathlib import Path
import copy

from tools.eval.proposition_shadow import read, write, sha
from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from traffic_rag.runtime.referred_location_probe import probe_referred_location

ROOT = Path('reports/claim-citation-next-v1/reference-controls60')


def fixtures():
    examples = [
        ('external28', 'Điều 2 Thông tư 28/2024/TT-BCA',
         'Bãi bỏ Điều 2 Thông tư số 28/2024/TT-BCA.', '79/2024/TT-BCA', 'Thông tư đăng ký xe'),
        ('external42', 'Điều 2 Thông tư 42/2018/TT-BGTVT',
         'Thay thế Điều 2 của Thông tư số 42/2018/TT-BGTVT.', '47/2024/TT-BGTVT', 'Thông tư kiểm định xe'),
        ('same10', 'Khoản 3 Điều 10 Luật Trật tự an toàn giao thông đường bộ',
         'Khoản 3 Điều 10 của Luật này có hiệu lực từ ngày 01 tháng 01 năm 2026.',
         '36/2024/QH15', 'Luật Trật tự an toàn giao thông đường bộ'),
        ('same45', 'Khoản 1 Điều 45 Luật Đường bộ',
         'Quy định tại khoản 1 Điều 45, khoản 2 Điều 47 của Luật này áp dụng theo lộ trình.',
         '35/2024/QH15', 'Luật Đường bộ'),
        ('same47', 'Khoản 2 Điều 47 Luật Đường bộ',
         'Quy định tại khoản 1 Điều 45, khoản 2 Điều 47 của Luật này áp dụng theo lộ trình.',
         '35/2024/QH15', 'Luật Đường bộ'),
    ]
    import re
    rows = []
    for label, target, body, symbol, title in examples:
        for n, wrapper in enumerate(('Quy định tại {} được dẫn chiếu ra sao?',
                                     'Văn bản nói gì về {}?',
                                     'Giải thích dẫn chiếu tới {} giúp tôi?')):
            q = wrapper.format(target)
            article = re.search(r'Điều (\d+)', target).group(1)
            wrong_article = body.replace('Điều '+article, 'Điều 999')
            if 'Thông tư' in target:
                target_symbol = re.search(r'\d+/\d{4}/TT-[A-Z]+', target).group()
                wrong_doc = body.replace(target_symbol, '999/1999/TT-BCA')
            else:
                wrong_doc = body.replace('của Luật này', 'của Luật Khác')
            for variant, source, expected in (
                ('exact', body, True), ('wrong_article', wrong_article, False),
                ('wrong_document', wrong_doc, False), ('metadata_only', 'Không có nội dung dẫn chiếu.', False)):
                rows.append({'id': f'{label}-{n}-{variant}', 'question': q,
                             'chunk': {'text': source, 'official_symbol': symbol, 'title': title},
                             'expected_target_resolved': expected})
    return rows


def evaluate(case):
    plan = build_evidence_claim_plan(case['question'])
    if len(plan.required_claims) != 1:
        raise ValueError('control_claim_shape')
    before = copy.deepcopy(case)
    result = probe_referred_location(plan.required_claims[0], case['chunk'], case['question'])
    if before != case or result['may_override_guard'] or result['semantic_support_verified']:
        raise ValueError('non_authorizing_contract_broken')
    return {'id': case['id'], 'expected_target_resolved': case['expected_target_resolved'],
            'result': result, 'matched': result['target_resolved'] == case['expected_target_resolved']}


def main():
    if ROOT.exists():
        raise ValueError('immutable_run_exists')
    cases = fixtures()
    ROOT.mkdir(parents=True)
    write(ROOT, 'controls.json', cases)  # frozen before evaluation, no tuning after results
    rows = [evaluate(c) for c in cases]
    summary = {'population_legal_accuracy': False, 'holdout': False,
               'development_locator_controls': True, 'provider_calls': 0,
               'total': len(rows), 'matched': sum(r['matched'] for r in rows),
               'false_resolutions': sum(not r['expected_target_resolved'] and r['result']['target_resolved'] for r in rows),
               'positive_count': sum(r['expected_target_resolved'] for r in rows),
               'negative_count': sum(not r['expected_target_resolved'] for r in rows)}
    write(ROOT, 'report.json', {**summary, 'rows': rows})
    pins = [Path(__file__), Path('traffic_rag/runtime/referred_location_probe.py'), ROOT/'controls.json']
    write(ROOT, 'manifest.json', {'pins': {str(p): sha(p) for p in pins}})
    print(summary)


if __name__ == '__main__':
    main()
