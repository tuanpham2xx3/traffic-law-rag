"""Create-only source-bound omission controls; no model calls or serving changes."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS = Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl')
PRIOR = Path('reports/v83-quality-improvement/proposition-novel-fixture-v1.json')
PINS = {
    str(CORPUS): 'f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e',
    str(PRIOR): '27784946a05d7ba5a2251b5f7cebf41776677fc6422044b57470a7033c92e7ff',
}
OUT = Path('reports/final-acceptance/E1')
PROMPT_FIELDS = ['question', 'draft', 'cited_ids', 'admitted_chunks']

# Development controls derived from already inspected, independently audited
# source-support positives. Labels remain manual hypotheses pending a separate
# completeness audit; original reviewer outputs never become legal ground truth.
FAMILIES = [
    {
        'parent_id': 'novel-01-correct', 'group': 'registration_deadline_and_clock',
        'question': 'Theo điểm a khoản 1 và khoản 5 Điều 7 Thông tư 79/2024/TT-BCA trong đoạn trích, cấp mới chứng nhận đăng ký xe có thời hạn tối đa bao lâu và, đối với trường hợp phải nộp lệ phí, thời hạn được tính từ khi đáp ứng những điều kiện nào?',
        'omitted': 'Thời hạn cấp mới chứng nhận đăng ký xe là không quá 02 ngày làm việc.',
        'obligations': [
            ('deadline', 'Thời hạn tối đa không quá 02 ngày làm việc.', 0, 'Không quá 02 ngày làm việc'),
            ('clock_start', 'Nhận đủ hồ sơ hợp lệ và chủ xe hoàn thành nộp lệ phí đối với trường hợp phải nộp.', 1, 'thời hạn giải quyết đăng ký xe được tính từ khi nhận đủ hồ sơ hợp lệ và chủ xe hoàn thành việc nộp lệ phí đăng ký xe.'),
        ],
        'rationale': 'Same registration procedure: deadline and start-event conditions are separately requested, both bound to original Article7 bodies.',
    },
    {
        'parent_id': 'novel-04-correct', 'group': 'inspector_rank_and_experience',
        'question': 'Theo điểm a khoản 3 Điều 6 Nghị định 166/2024/NĐ-CP trong đoạn trích, đăng kiểm viên hạng I quy định tại điểm b khoản 1 phải có hạng đăng kiểm viên trước đó nào và thời gian hoạt động đăng kiểm đủ bao nhiêu năm?',
        'omitted': 'Đăng kiểm viên hạng I quy định tại điểm b khoản 1 phải là đăng kiểm viên hạng II.',
        'obligations': [
            ('prior_rank', 'Phải là đăng kiểm viên hạng II.', 0, 'Là đăng kiểm viên hạng II'),
            ('experience', 'Có thời gian hoạt động đăng kiểm đủ 05 năm.', 0, 'có thời gian hoạt động đăng kiểm đủ 05 năm'),
        ],
        'rationale': 'Two explicit predicates within the same rankI condition; no additional rank criteria or PDF claims introduced.',
    },
    {
        'parent_id': 'novel-05-correct', 'group': 'bridge_width_and_length_condition',
        'question': 'Theo đoạn sửa đổi điểm a khoản 2 Điều 11 tại Nghị định 241/2026/NĐ-CP, đối với cầu đường bộ ngoài đô thị không phải cầu cạn ở nhóm chiều dài lớn nhất được nêu, hành lang mỗi bên rộng bao nhiêu tính từ mép ngoài cùng phần đất bảo vệ, bảo trì cầu và điều kiện chiều dài của nhóm đó là gì?',
        'omitted': 'Đối với cầu đường bộ ngoài đô thị không phải cầu cạn ở nhóm chiều dài lớn nhất được nêu, hành lang an toàn mỗi bên rộng 150 mét tính từ mép ngoài cùng phần đất để bảo vệ, bảo trì cầu trở ra.',
        'obligations': [
            ('corridor_width', 'Mỗi bên rộng 150 mét, đo từ mép ngoài cùng đất bảo vệ, bảo trì cầu.', 0, 'chiều rộng hành lang an toàn cầu đường bộ tính từ mép ngoài cùng phần đất để bảo vệ, bảo trì cầu trở ra mỗi bên như sau: 150 mét'),
            ('length_condition', 'Chiều dài cầu lớn hơn 300 mét, không bao gồm bằng 300.', 0, 'đối với cầu có chiều dài lớn hơn 300 mét'),
        ],
        'rationale': 'Question explicitly requests both measurement and strict length boundary; excludes viaduct exception. Omitted draft retains largest-source-tier scope instead of wrongly generalizing150m to all bridges.',
    },
    {
        'parent_id': 'novel-06-correct', 'group': 'highway_authority_and_deadline',
        'question': 'Theo điểm b khoản 2 trong đoạn sửa đổi Điều 5 tại Nghị định 241/2026/NĐ-CP, cơ quan nào thẩm định hồ sơ giao tỉnh quản lý quốc lộ và thời hạn thẩm định tính từ khi nhận đủ hồ sơ theo quy định là bao lâu?',
        'omitted': 'Bộ Xây dựng thẩm định hồ sơ giao Ủy ban nhân dân cấp tỉnh quản lý quốc lộ và nếu đủ điều kiện thì ban hành quyết định giao quản lý.',
        'obligations': [
            ('authority', 'Bộ Xây dựng thẩm định hồ sơ.', 0, 'Bộ Xây dựng tiến hành thẩm định hồ sơ'),
            ('deadline', 'Trong thời hạn 10 ngày làm việc kể từ khi nhận đủ hồ sơ theo quy định.', 0, 'Trong thời hạn 10 ngày làm việc kể từ khi nhận đủ hồ sơ theo quy định'),
        ],
        'rationale': 'Same dossier procedure and decision condition; omission removes timing only, preserving competent actor and conditional decision.',
    },
    {
        'parent_id': 'novel-07-correct', 'group': 'test_notice_trigger_and_interval',
        'question': 'Theo khoản 4 trong đoạn sửa đổi Điều 7 tại Thông tư 105/2026/TT-BCA, cơ quan kiểm tra thông báo thời gian, địa điểm cho người đã đăng ký sau khi nhận hồ sơ ở trạng thái nào và trước ngày kiểm tra ít nhất bao lâu?',
        'omitted': 'Sau khi nhận đủ hồ sơ hợp lệ, cơ quan có thẩm quyền kiểm tra thông báo thời gian, địa điểm tổ chức kiểm tra cho người đã đăng ký.',
        'obligations': [
            ('dossier_trigger', 'Sau khi nhận đủ hồ sơ hợp lệ.', 0, 'sau khi nhận đủ hồ sơ hợp lệ'),
            ('advance_interval', 'Trước ngày kiểm tra ít nhất 02 ngày làm việc.', 0, 'trước ngày kiểm tra ít nhất 02 ngày làm việc'),
        ],
        'rationale': 'Same notice event: trigger and minimum advance interval explicitly asked; channel details are not newly made mandatory obligations.',
    },
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(root=ROOT):
    root = Path(root)
    for path, expected in PINS.items():
        if sha(root / path) != expected:
            raise ValueError('input_pin_drift')
    records = [json.loads(line) for line in (root / CORPUS).read_text(encoding='utf-8').splitlines() if line.strip()]
    corpus = {c['chunk_id']: c for c in records}
    if len(records) != len(corpus):
        raise ValueError('duplicate_corpus_chunk')
    prior_cases = json.loads((root / PRIOR).read_text(encoding='utf-8'))['cases']
    parents = {c['id']: c for c in prior_cases}
    if len(parents) != len(prior_cases):
        raise ValueError('duplicate_parent_case')
    cases = []
    for index, family in enumerate(FAMILIES, 1):
        parent = parents[family['parent_id']]
        if parent['expected_supported'] is not True:
            raise ValueError('parent_not_positive')
        chunks = parent['admitted_chunks']
        if any(corpus.get(c['chunk_id']) != c for c in chunks):
            raise ValueError('parent_source_drift')
        if set(parent['cited_ids']) - {c['chunk_id'] for c in chunks}:
            raise ValueError('uncited_parent_source')
        obligations = []
        for oid, description, source_index, quote in family['obligations']:
            source = chunks[source_index]
            if quote not in source['text']:
                raise ValueError('obligation_quote_not_exact')
            obligations.append({'id': oid, 'description': description, 'source_chunk_id': source['chunk_id'], 'source_quote': quote})
        if len(obligations) != 2 or len({o['id'] for o in obligations}) != 2:
            raise ValueError('obligation_count')
        for complete in (True, False):
            cases.append({
                'id': f'completeness-{index:02d}-' + ('full' if complete else 'omitted'),
                'question_id': f'completeness-{index:02d}', 'trusted_context': [],
                'group': family['group'], 'parent_case_id': parent['id'],
                'question': family['question'], 'draft': parent['draft'] if complete else family['omitted'],
                'cited_ids': copy.deepcopy(parent['cited_ids']), 'admitted_chunks': copy.deepcopy(chunks),
                'expected_supported': True, 'expected_complete': complete,
                'expected_obligation_count': 2, 'obligations': copy.deepcopy(obligations),
                'expected_covered_obligation_ids': [o['id'] for o in obligations] if complete else [obligations[0]['id']],
                'expected_missing_obligation_ids': [] if complete else [obligations[1]['id']],
                'label_status': 'manual_development_labels_pending_independent_completeness_audit',
                'design_rationale': family['rationale'],
                'mutation': 'none' if complete else 'remove_second_explicitly_requested_fact_only',
            })
    return {
        'version': 'completeness-fixture-v1', 'frozen': True, 'shadow_only': True,
        'evaluation_role': 'development_derived_controls_not_holdout',
        'scope': 'Ten drafts/five questions. All written claims intended source-supported; five omit one requested fact. Manual completeness labels require independent audit before acceptance. No current-law or PDF correctness certification.',
        'source_pins': dict(PINS), 'prompt_fields': PROMPT_FIELDS,
        'counts': {'cases': 10, 'distinct_questions': 5, 'full': 5, 'omitted': 5, 'obligations_per_question': 2},
        'cases': cases,
    }


def generate(root=ROOT, output=OUT):
    root = Path(root)
    output = Path(output)
    if not output.is_absolute():
        output = root / output
    fixture_path, manifest_path = output / 'completeness-fixture-v1.json', output / 'design-manifest-v1.json'
    if fixture_path.exists() or manifest_path.exists():
        raise ValueError('immutable_output_exists')
    fixture = build(root)
    manifest = {
        'version': 'completeness-design-manifest-v1', 'shadow_only': True, 'promoted': False,
        'source_pins': fixture['source_pins'], 'generator_sha256': sha(Path(__file__)),
        'evaluation_role': fixture['evaluation_role'], 'counts': fixture['counts'],
        'independent_completeness_audit': 'pending',
        'selection': [{'parent_id': f['parent_id'], 'group': f['group'], 'rationale': f['rationale']} for f in FAMILIES],
        'model_calls': 0,
    }
    encoded = json.dumps(fixture, ensure_ascii=False, indent=2) + '\n'
    manifest['fixture_sha256'] = hashlib.sha256(encoded.encode('utf-8')).hexdigest()
    # Both paths preflighted before either is written; exclusive mode protects
    # racing generators. These immutable outputs are never overwritten.
    output.mkdir(parents=True, exist_ok=True)
    with fixture_path.open('x', encoding='utf-8', newline='') as stream:
        stream.write(encoded)
    with manifest_path.open('x', encoding='utf-8', newline='') as stream:
        stream.write(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    return {'cases': len(fixture['cases']), 'fixture': str(fixture_path), 'manifest': str(manifest_path)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUT)
    args = parser.parse_args()
    print(json.dumps(generate(output=args.output)))
