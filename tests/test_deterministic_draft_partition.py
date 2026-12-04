import hashlib

import pytest

from tools.eval.deterministic_draft_partition import partition, partition_payload
from traffic_rag.runtime.proposition_review import review_prompt, validate_partition, validate_review
from traffic_rag.runtime.semantic_coverage import CoverageContractError


@pytest.mark.parametrize('draft', [
    'Xin chào!',
    'Điều 1. Xe máy có điều kiện riêng. Ô tô có điều kiện khác.',
    '  Khoản 1.\n\nKhoản 2.  \n',
    'Thông tư số 79/2024/TT-BCA [1].\r\n\r\nĐiều 7; điểm a, khoản 1.\r\n',
    'Nồng độ: 0,4 mg/l. Giá: 1.250 đồng; diện tích 1.250 m².',
    'Tiếng Việt: đường bộ, giấy phép lái xe. 中文。 日本語！',
    '🚗 Xe máy 👨‍👩‍👧‍👦. a\u0301 và ký tự tổ hợp.\n\nKhông bỏ.',
    ' \t\r\n\n ',
    'Không được làm! Nhưng trường hợp ngoại lệ? Hãy rà toàn bộ.',
])
def test_exact_whole_text_partition_and_validation(draft):
    payload = partition_payload(draft, max_segment_chars=32)
    checked = partition(draft, max_segment_chars=32)
    assert validate_partition(payload, draft) == checked
    assert ''.join(s['quote'] for s in checked['segments']) == draft
    assert checked['draft_sha256'] == hashlib.sha256(draft.encode('utf-8')).hexdigest()
    cursor = 0
    for index, segment in enumerate(checked['segments'], 1):
        assert segment['start'] == cursor
        cursor = segment['end']
        assert segment['quote'] == draft[segment['start']:segment['end']]
        assert segment['id'] == f'p{index}'
        assert segment['kind'] == 'factual'
        assert segment['subject'] == segment['action'] == segment['conditions'] == ''
        assert segment['quantities'] == []
    assert cursor == len(draft)


def test_paragraph_whitespace_preserved_and_preferred_boundary():
    draft = 'a' * 14 + '\r\n\r\n' + 'b' * 15
    segments = partition(draft, max_segment_chars=24)['segments']
    assert segments[0]['quote'] == 'a' * 14 + '\r\n\r\n'
    assert segments[1]['quote'] == 'b' * 15


def test_sentence_boundary_is_mechanical_not_semantic():
    draft = 'a' * 14 + '.  ' + 'b' * 15
    assert partition(draft, max_segment_chars=24)['segments'][0]['quote'] == 'a' * 14 + '.  '


@pytest.mark.parametrize('draft', ['x' * 16000, ('a. ' * 5333) + 'z', '🚗' * 16000], ids=['max_ascii', 'max_sentences', 'max_unicode'])
def test_maximum_draft_stays_within32_segments_without_truncation(draft):
    segments = partition(draft, max_segment_chars=500)['segments']
    assert len(segments) == 32
    assert max(len(s['quote']) for s in segments) <= 500
    assert ''.join(s['quote'] for s in segments) == draft


def test_remaining_capacity_overrides_preferred_boundary():
    draft = 'a' * 5 + '. ' + 'b' * 13
    segments = partition(draft, max_segment_chars=10, max_segments=2)['segments']
    assert len(segments) == 2
    assert len(segments[0]['quote']) == 10
    assert ''.join(s['quote'] for s in segments) == draft


@pytest.mark.parametrize('draft', ['', None, 3, [], 'x' * 16001], ids=['empty', 'none', 'integer', 'list', 'oversized'])
def test_invalid_or_oversized_draft_rejected(draft):
    with pytest.raises(CoverageContractError, match='draft_budget'):
        partition(draft)


@pytest.mark.parametrize('settings', [
    {'max_segment_chars': 0}, {'max_segment_chars': -1}, {'max_segment_chars': 16001},
    {'max_segment_chars': True}, {'max_segment_chars': 2.0}, {'max_segment_chars': '2'},
    {'max_segments': 0}, {'max_segments': 33}, {'max_segments': True}, {'max_segments': 2.0},
])
def test_invalid_settings_fail_closed(settings):
    with pytest.raises(CoverageContractError, match='deterministic_partition_settings'):
        partition('test', **settings)


@pytest.mark.parametrize('settings', [
    {'max_segment_chars': 1, 'max_segments': 3},
    {'max_segment_chars': 4, 'max_segments': 1},
    {'max_segment_chars': 499, 'max_segments': 32},
])
def test_impossible_budget_not_silently_expanded(settings):
    draft = 'x' * (settings['max_segment_chars'] * settings['max_segments'] + 1)
    with pytest.raises(CoverageContractError, match='deterministic_partition_budget'):
        partition(draft, **settings)


def test_one_code_point_segments_preserve_unicode_no_bytesplit():
    draft = 'ế🚗中\n '
    segments = partition(draft, max_segment_chars=1)['segments']
    assert [s['quote'] for s in segments] == list(draft)
    assert ''.join(s['quote'] for s in segments).encode('utf-8') == draft.encode('utf-8')


def test_output_is_deterministic_and_fresh_not_mutable_shared_state():
    draft = 'Actor?\n\nDo not guess subjects. 25 km/h.'
    first = partition(draft, max_segment_chars=18)
    original = partition(draft, max_segment_chars=18)
    assert first == original
    first['segments'][0]['quantities'].append({'value': 'invented'})
    assert partition(draft, max_segment_chars=18) == original


def test_existing_review_prompt_rechecks_all_text_and_result_remains_advisory():
    draft = 'Fact1. Fact2.'
    chunks = [{'chunk_id': 'c', 'text': draft}]
    checked = partition(draft)
    prompt = review_prompt('Question?', draft, ['c'], chunks, checked)
    assert 'ENTIRE draft' in prompt and draft in prompt
    assert checked['segments'][0]['conditions'] == ''
    review = {'checks': [{'id': 'p1', 'status': 'supported', 'bindings': [{'chunk_id': 'c', 'source_quote': draft}], 'reason': 'Synthetic structural fixture, not proof of semantic entailment.'}]}
    result = validate_review(review, draft, ['c'], chunks, checked)
    assert result['shadow_only'] and result['semantic_votes_advisory']


def test_no_citation_or_disclaimer_text_exempted_from_review():
    draft = '# Heading\nDisclaimer makes a claim. [LAW::article_1]\n<script>untrusted</script>'
    segments = partition(draft, max_segment_chars=24)['segments']
    assert all(s['kind'] == 'factual' for s in segments)
    assert ''.join(s['quote'] for s in segments) == draft
