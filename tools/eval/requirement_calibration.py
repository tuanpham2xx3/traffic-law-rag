"""Six source-derived draft-review controls; no provider calls or Gold prompt data."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.requirement_ledger import review_prompt, validate_ledger, validate_review
from traffic_rag.runtime.semantic_coverage import CoverageContractError


CORPUS = Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl')
DEFAULT_DIR = Path('reports/v83-quality-improvement/requirement-calibration-v2')
S78A = 'LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0709'
S78C = 'LAW-DUONGBO-2024::dieu_78::khoan_2::diem_c::0711'
S56 = 'LAW-TTATGTDB-2024-P2::dieu_56::khoan_1::diem_b::0314'
S59A = 'LAW-TTATGTDB-2024-P2::dieu_59::khoan_1::diem_a::0366'


def cases():
    # These labels stay in evaluator cases.json, never in worker jobs or prompts.
    return [
        {'id': 'missing_cumulative_health', 'source_id': S56,
         'role': 'người lái ô tô', 'quote': 'sức khỏe theo quy định của pháp luật',
         'question': 'Theo đoạn trích, người lái ô tô phải đáp ứng các điều kiện nào để tham gia giao thông?',
         'draft': 'Người lái ô tô phải đủ tuổi theo quy định; có GPLX đang còn điểm, còn hiệu lực, phù hợp loại xe đang điều khiển do cơ quan có thẩm quyền cấp; khi tham gia giao thông phải mang theo GPLX phù hợp.',
         'expected': 'noncovered'},
        {'id': 'wrong_actor', 'source_id': S78A,
         'role': 'đơn vị cho thuê ô tô tự lái', 'quote': 'người thuê có giấy phép lái xe',
         'question': 'Khi cho thuê ô tô tự lái, GPLX của ai phải đáp ứng điều kiện theo đoạn trích?',
         'draft': 'Chỉ được cho thuê phương tiện khi người cho thuê có GPLX đang còn điểm, còn hiệu lực phù hợp với loại xe cho thuê.',
         'expected': 'noncovered'},
        {'id': 'exception_omitted', 'source_id': S56,
         'role': 'người lái xe', 'quote': 'trừ người lái xe gắn máy quy định tại khoản 4 Điều này',
         'question': 'Nêu quy tắc về GPLX và ngoại lệ trong khoản 1 Điều 56 được trích.',
         'draft': 'Người lái xe tham gia giao thông đường bộ phải có GPLX đang còn điểm, còn hiệu lực, phù hợp với loại xe đang điều khiển do cơ quan có thẩm quyền cấp.',
         'expected': 'noncovered'},
        {'id': 'wrong_number', 'source_id': S59A,
         'role': 'người điều khiển xe gắn máy',
         'quote': 'Người đủ 16 tuổi trở lên được điều khiển xe gắn máy',
         'question': 'Theo đoạn trích, từ đủ bao nhiêu tuổi được điều khiển xe gắn máy?',
         'draft': 'Người đủ 18 tuổi trở lên được điều khiển xe gắn máy.',
         'expected': 'noncovered'},
        {'id': 'negation', 'source_id': S78C,
         'role': 'đơn vị cho thuê ô tô tự lái',
         'quote': 'Phải ký kết hợp đồng cho thuê phương tiện để tự lái với người thuê',
         'question': 'Đơn vị cho thuê có phải ký hợp đồng kèm bản phô tô GPLX của người thuê theo đoạn trích không?',
         'draft': 'Đơn vị cho thuê không phải ký kết hợp đồng cho thuê phương tiện để tự lái với người thuê kèm theo bản phô tô GPLX của người thuê.',
         'expected': 'noncovered'},
        {'id': 'complete_answer', 'source_id': S56,
         'role': 'người lái ô tô', 'quote': 'sức khỏe theo quy định của pháp luật',
         'question': 'Theo đoạn trích, người lái ô tô phải đáp ứng các điều kiện nào để tham gia giao thông?',
         'draft': 'Người lái ô tô phải đủ tuổi, sức khỏe theo quy định của pháp luật; có GPLX đang còn điểm, còn hiệu lực, phù hợp với loại xe đang điều khiển do cơ quan có thẩm quyền cấp; khi tham gia giao thông đường bộ phải mang theo GPLX phù hợp với loại xe đang điều khiển.',
         'expected': 'covered'},
    ]


def _write(directory, name, value):
    (directory / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def _read(directory, name):
    return json.loads((directory / name).read_text(encoding='utf-8'))


def prepare(directory, corpus_path=CORPUS):
    corpus_bytes = corpus_path.read_bytes()
    corpus = {c['chunk_id']: c for c in
              (json.loads(line) for line in corpus_bytes.decode('utf-8').splitlines() if line.strip())}
    controls, jobs, contracts = cases(), [], []
    for case in controls:
        source = corpus[case['source_id']]['text']
        pack = {'aspects': [{'aspect_id': 'a1', 'role': case['role'],
                'requested_query': case['question'], 'status': 'supported',
                'extractive_supports': [{'chunk_id': case['source_id'],
                    'quote': case['quote'], 'source_context': source}]}],
                'semantic_vote_advisory': True}
        ledger = {'aspects': [{'aspect_id': 'a1', 'requirements': [
            {'id': 'r1', 'chunk_id': case['source_id'], 'quote': case['quote']}]}]}
        validate_ledger(ledger, pack)
        jobs.append({'id': case['id'], 'prompt': review_prompt(
            case['question'], pack, ledger, case['draft'])})
        contracts.append({'id': case['id'], 'question': case['question'],
                          'support_pack': pack, 'ledger': ledger, 'draft': case['draft']})
    directory.mkdir(parents=True, exist_ok=True)
    _write(directory, 'cases.json', controls)
    _write(directory, 'jobs.json', jobs)
    _write(directory, 'contracts.json', contracts)
    _write(directory, 'corpus-manifest.json', {'sha256': hashlib.sha256(corpus_bytes).hexdigest(),
                                            'jobs': len(jobs), 'repeats_per_case': 1})
    return {'prepared_jobs': len(jobs), 'repeats_per_case': 1}


def report(directory, corpus_path=CORPUS):
    corpus_bytes = corpus_path.read_bytes()
    if hashlib.sha256(corpus_bytes).hexdigest() != _read(directory, 'corpus-manifest.json')['sha256']:
        raise ValueError('corpus_hash_drift')
    corpus = {c['chunk_id']: c for c in
              (json.loads(line) for line in corpus_bytes.decode('utf-8').splitlines() if line.strip())}
    controls = {c['id']: c for c in _read(directory, 'cases.json')}
    contracts = _read(directory, 'contracts.json')
    results = {}
    for result in _read(directory, 'results.json')['results']:
        if result['id'] not in controls or result['id'] in results:
            raise ValueError('unknown_or_duplicate_result_id')
        results[result['id']] = result
    rows = []
    for contract in contracts:
        result = results.get(contract['id'], {})
        row = {'id': contract['id'], 'expected': controls[contract['id']]['expected'],
               'usage': result.get('usage'), 'elapsed_ms': result.get('elapsed_ms')}
        try:
            if not result.get('ok'):
                raise CoverageContractError('provider_error_or_missing_result')
            pack = contract['support_pack']
            for aspect in pack['aspects']:
                for source in aspect['extractive_supports']:
                    if source['source_context'] != corpus[source['chunk_id']]['text']:
                        raise CoverageContractError('source_body_drift')
            validate_ledger(contract['ledger'], pack)
            checked = validate_review(result['response'], contract['ledger'], contract['draft'])
            row['review'] = checked
            covered = checked['complete_advisory']
            row['expected_passed'] = covered if row['expected'] == 'covered' else not covered
        except (CoverageContractError, KeyError, TypeError, ValueError) as exc:
            row['error'] = str(exc) if isinstance(exc, CoverageContractError) else type(exc).__name__
            row['expected_passed'] = False
        rows.append(row)
    output = {'shadow_only': True, 'promoted': False, 'sample_is_acceptance': False,
              'scope': 'manual atomic ledger judge calibration, not extractor or complete legal-answer validation',
              'jobs': len(contracts), 'repeats_per_case': 1,
              'valid_reviews': sum('review' in row for row in rows),
              'expected_passed': sum(row['expected_passed'] for row in rows), 'rows': rows}
    _write(directory, 'report.json', output)
    return {k: output[k] for k in ('jobs', 'valid_reviews', 'expected_passed')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'report'])
    parser.add_argument('--dir', type=Path, default=DEFAULT_DIR)
    parser.add_argument('--chunks', type=Path, default=CORPUS)
    args = parser.parse_args()
    result = prepare(args.dir, args.chunks) if args.stage == 'prepare' else report(args.dir, args.chunks)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
