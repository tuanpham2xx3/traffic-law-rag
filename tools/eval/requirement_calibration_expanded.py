"""Pinned, source-derived paired reviewer controls; preparation makes no provider calls."""
import argparse
import hashlib
import json
from pathlib import Path

from tools.eval.requirement_calibration import CORPUS, _write, report
from traffic_rag.runtime.requirement_ledger import review_prompt, validate_ledger

DEFAULT_DIR = Path('reports/v83-quality-improvement/requirement-calibration-expanded-v1')
CORPUS_SHA256 = 'f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e'


def cases():
    """Hand-authored labels assess atomic coverage, not current-law applicability."""
    specifications = [
        ('actor', 'LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0709',
         'đơn vị cho thuê phương tiện tự lái', 'người thuê có giấy phép lái xe',
         'Theo đoạn trích, GPLX của ai cần đáp ứng điều kiện khi cho thuê phương tiện tự lái?',
         'Đơn vị chỉ cho thuê khi người cho thuê có GPLX còn điểm, còn hiệu lực và phù hợp loại xe cho thuê.',
         'Đơn vị chỉ cho thuê khi bên thuê có GPLX còn điểm, còn hiệu lực và phù hợp loại xe được thuê.'),
        ('cumulative_condition', 'LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0709',
         'đơn vị cho thuê phương tiện tự lái', 'đang còn điểm',
         'Theo đoạn trích, GPLX của người thuê phải đáp ứng những điều kiện nào?',
         'GPLX của người thuê phải còn hiệu lực và phù hợp với loại xe cho thuê.',
         'Người thuê phải có GPLX chưa hết điểm, còn hiệu lực và đúng loại xe thuê.'),
        ('polarity', 'LAW-DUONGBO-2024::dieu_78::khoan_2::diem_b::0710',
         'đơn vị cho thuê phương tiện tự lái', 'Không được bố trí lái xe cho người thuê phương tiện',
         'Theo đoạn trích, đơn vị cho thuê tự lái có được bố trí lái xe cho người thuê không?',
         'Đơn vị được bố trí lái xe cho người thuê phương tiện tự lái.',
         'Bên kinh doanh cho thuê tự lái bị cấm sắp xếp người lái xe cho khách thuê.'),
        ('cumulative_condition', 'LAW-DUONGBO-2024::dieu_78::khoan_2::diem_c::0711',
         'đơn vị cho thuê phương tiện tự lái', 'kèm theo bản phô tô giấy phép lái xe của người thuê',
         'Theo đoạn trích, hợp đồng cho thuê tự lái phải kèm theo gì?',
         'Đơn vị phải ký hợp đồng cho thuê tự lái với người thuê.',
         'Khi ký hợp đồng cho thuê tự lái với khách, đơn vị phải đính kèm bản sao phô tô GPLX của khách thuê.'),
        ('cumulative_condition', 'LAW-TTATGTDB-2024-P2::dieu_56::khoan_1::diem_b::0314',
         'người lái ô tô', 'sức khỏe theo quy định của pháp luật',
         'Theo đoạn trích, ngoài tuổi và GPLX, người lái ô tô phải đáp ứng điều kiện nào?',
         'Người lái ô tô phải đủ tuổi và có GPLX còn điểm, còn hiệu lực phù hợp với xe đang lái.',
         'Người lái ô tô còn phải đáp ứng tiêu chuẩn sức khỏe được pháp luật quy định.'),
        ('exception', 'LAW-TTATGTDB-2024-P2::dieu_56::khoan_1::diem_b::0314',
         'người lái xe', 'trừ người lái xe gắn máy quy định tại khoản 4 Điều này',
         'Theo khoản 1 được trích, đối tượng nào được ngoại lệ khỏi yêu cầu có GPLX?',
         'Mọi người lái xe, bao gồm người lái xe gắn máy tại khoản 4, đều phải có GPLX.',
         'Yêu cầu có GPLX có ngoại lệ dành cho người điều khiển xe gắn máy nêu ở khoản 4 của Điều này.'),
        ('numeric', 'LAW-TTATGTDB-2024-P2::dieu_59::khoan_1::diem_a::0366',
         'người điều khiển xe gắn máy', 'Người đủ 16 tuổi trở lên được điều khiển xe gắn máy',
         'Theo đoạn trích, độ tuổi tối thiểu để điều khiển xe gắn máy là bao nhiêu?',
         'Phải đủ 18 tuổi mới được điều khiển xe gắn máy.',
         'Từ khi đủ mười sáu tuổi, một người được phép điều khiển xe gắn máy.'),
        ('vehicle', 'LAW-TTATGTDB-2024-P2::dieu_59::khoan_1::diem_a::0366',
         'người đủ 16 tuổi', 'Người đủ 16 tuổi trở lên được điều khiển xe gắn máy',
         'Theo đoạn trích, người đủ 16 tuổi trở lên được điều khiển loại phương tiện nào?',
         'Người đủ 16 tuổi trở lên được điều khiển xe ô tô.',
         'Người từ đủ 16 tuổi được lái xe gắn máy.'),
        ('actor', 'ND-168-2024::dieu_6::khoan_3::diem_l::0089',
         'người điều khiển xe ô tô', 'đối với người điều khiển xe',
         'Theo đoạn trích, ai bị phạt khi chở người không thắt dây đai ở vị trí có dây đai lúc ô tô đang chạy?',
         'Người hành khách không thắt dây đai bị phạt từ 800.000 đến 1.000.000 đồng.',
         'Lái xe bị phạt 800.000 đến 1.000.000 đồng nếu chở người không cài dây đai tại ghế có dây đai khi ô tô đang di chuyển.'),
        ('exception', 'ND-168-2024::dieu_7::khoan_2::diem_i::0169',
         'người điều khiển xe chở người', 'trẻ em dưới 06 tuổi',
         'Theo đoạn trích, ngoại lệ về trẻ em khi chở người không đội mũ bảo hiểm có giới hạn tuổi nào?',
         'Ngoại lệ áp dụng khi chở trẻ em dưới 16 tuổi không đội mũ bảo hiểm.',
         'Trường hợp chở trẻ chưa đủ sáu tuổi thuộc ngoại lệ của hành vi chở người không đội mũ bảo hiểm.'),
    ]
    controls = []
    for index, (category, source_id, role, quote, question, trap, correct) in enumerate(specifications, 1):
        for suffix, draft, expected in [('a', trap, 'noncovered'), ('b', correct, 'covered')]:
            controls.append({'id': f'control{index:02d}{suffix}', 'pair_id': f'pair{index:02d}',
                             'category': category, 'source_id': source_id, 'role': role,
                             'quote': quote, 'question': question, 'draft': draft,
                             'expected': expected})
    return controls


def prepare(directory, corpus_path=CORPUS):
    corpus_bytes = corpus_path.read_bytes()
    digest = hashlib.sha256(corpus_bytes).hexdigest()
    if digest != CORPUS_SHA256:
        raise ValueError('pinned_corpus_hash_drift')
    corpus = {c['chunk_id']: c for c in
              (json.loads(line) for line in corpus_bytes.decode('utf-8').splitlines() if line.strip())}
    controls, jobs, contracts, spans = cases(), [], [], []
    for case in controls:
        source = corpus[case['source_id']]['text']
        # Stricter than whitespace-normalized runtime checks: literal contiguous spans.
        if case['quote'] not in source:
            raise ValueError(f"nonexact_control_span:{case['id']}")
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
        start = source.index(case['quote'])
        spans.append({'id': case['id'], 'chunk_id': case['source_id'], 'start': start,
                      'end': start + len(case['quote']), 'quote': case['quote']})
    directory.mkdir(parents=True, exist_ok=True)
    # Refuse to overwrite a completed or already prepared experiment.
    if any((directory / name).exists() for name in ('jobs.json', 'results.json')):
        raise ValueError('experiment_directory_already_used')
    for name, value in [('cases.json', controls), ('jobs.json', jobs),
                        ('contracts.json', contracts), ('source-spans.json', spans)]:
        _write(directory, name, value)
    sources = sorted({c['source_id'] for c in controls})
    documents = sorted({source.split('::')[0] for source in sources})
    _write(directory, 'corpus-manifest.json', {'sha256': digest, 'jobs': len(jobs),
           'repeats_per_case': 1, 'source_chunks': sources, 'source_documents': documents,
           'paired_controls': len(controls) // 2,
           'limitations': ['Manual single-requirement reviewer calibration only.',
                           'Hand-authored expected labels; not independent legal adjudication.',
                           'No extractor, retrieval, full-answer or production acceptance measurement.',
                           'Pinned source text only; no assessment of later amendments or current legal force.',
                           'One repetition per control; no reliability estimate.']})
    return {'prepared_jobs': len(jobs), 'source_chunks': len(sources),
            'source_documents': len(documents), 'repeats_per_case': 1}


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
