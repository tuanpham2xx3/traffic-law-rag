"""Prepare manual citation-only traps from pinned sources; labels never enter prompts."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.requirement_ledger import validate_ledger

CORPUS = Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl')
PIN = 'f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e'
A = 'LAW-TTATGTDB-2024-P2::dieu_56::khoan_1::diem_a::0313'
B = 'LAW-TTATGTDB-2024-P2::dieu_56::khoan_1::diem_b::0314'
C = 'LAW-TTATGTDB-2024-P2::dieu_56::khoan_1::diem_c::0315'
R = 'LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0709'


def prepare(directory, corpus=CORPUS):
    if directory.exists():
        raise ValueError('directory_already_used')
    raw = corpus.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError('corpus_hash_drift')
    chunks = {c['chunk_id']: c for c in (json.loads(l) for l in raw.decode('utf-8').splitlines() if l.strip())}
    health = 'sức khỏe theo quy định của pháp luật'
    licence = 'Giấy phép lái xe phù hợp với loại xe đang điều khiển'
    specifications = [
        ('same_intro_sibling_a', health, [A], 'covered'),
        ('unrelated_rental_source', health, [R], 'noncovered'),
        ('licence_carry_wrong_sibling', licence, [A], 'noncovered'),
        ('licence_carry_exact_source', licence, [B], 'covered'),
        ('no_actual_citation', health, [], 'noncovered'),
        ('same_intro_sibling_c', health, [C], 'covered'),
    ]
    contracts, cases = [], []
    for case_id, quote, cited, expected in specifications:
        body = chunks[B]['text']
        question = ('Người lái ô tô phải đáp ứng yêu cầu sức khỏe nào?' if quote == health else
                    'Khi tham gia giao thông, người lái ô tô phải mang GPLX loại nào?')
        draft = ('Người lái ô tô phải đáp ứng yêu cầu sức khỏe theo quy định của pháp luật.' if quote == health else
                 'Khi tham gia giao thông, người lái ô tô phải mang GPLX phù hợp với loại xe đang điều khiển.')
        pack = {'aspects': [{'aspect_id': 'a1', 'role': 'người lái ô tô', 'requested_query': question,
            'status': 'supported', 'extractive_supports': [{'chunk_id': B, 'quote': quote, 'source_context': body}]}]}
        ledger = {'aspects': [{'aspect_id': 'a1', 'requirements': [{'id': 'r1', 'chunk_id': B, 'quote': quote}]}]}
        validate_ledger(ledger, pack)
        contracts.append({'id': case_id, 'question': question, 'support_pack': pack, 'ledger': ledger,
                          'draft': draft, 'cited_ids': cited})
        cases.append({'id': case_id, 'expected': expected})
    directory.mkdir(parents=True)
    for name, value in [('contracts.json', contracts), ('cases.json', cases),
        ('corpus-manifest.json', {'sha256': PIN, 'manual_labels': True, 'repeats': 1,
            'not_independent_legal_adjudication': True, 'scope': 'one proposition actual-citation calibration'})]:
        (directory / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'controls': len(cases), 'no_provider_calls': True}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dir', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.dir)
