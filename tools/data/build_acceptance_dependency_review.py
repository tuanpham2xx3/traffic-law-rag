"""Bind missing conditional/previous-amendment dependencies to official sources."""
import hashlib
import json
import re
from pathlib import Path

from tools.data.capture_amendment_gap_sources import BASE


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def main():
    root = BASE / 'acceptance-official-sources-v1'
    out = BASE / 'acceptance-dependencies-v1'
    out.mkdir(exist_ok=False)
    packets = []
    for doc, start, end in [('NQ-66.22-2026', r'Điều 5\.', r'Điều 6\.'),
                             ('ND-38-2024', r'Điều 60\.', r'Điều 61\.')]:
        text = (root / doc / 'text.txt').read_text(encoding='utf8')
        binding = json.loads((root / doc / 'binding.json').read_text(encoding='utf8'))
        if digest(text) != binding['text_utf8_sha256']:
            raise ValueError('dependency_text_drift')
        if hashlib.sha256(Path(binding['snapshot']).read_bytes()).hexdigest() != binding['snapshot_sha256']:
            raise ValueError('dependency_snapshot_drift')
        first = re.search(start, text)
        last = re.search(end, text[first.end():])
        quote = text[first.start():first.end() + last.start() if last else len(text)]
        packets.append({'doc_id': doc, 'quote': quote, 'quote_sha256': digest(quote),
            'start': first.start(), 'end': first.start() + len(quote), 'source_binding': binding})
    nq = packets[0]['quote']
    condition = re.search(r'(?m)^1\..*?(?=\n2\.)', nq, re.S).group()
    review = {'conditional_source': {'doc_id': 'NQ-66.22-2026', 'provision': 'Điều5/khoản1',
        'exact_quote': condition, 'quote_sha256': digest(condition),
        'required_checks': ['Five information/document categories integrated in VNeID per AppendixI',
            'The particular administrative procedure satisfies AppendixII AND AppendixIII conditions'],
        'not_automatic_from_level2_account_alone': True,
        'user_eligibility_verified': False,
        'disposition': 'source_condition_bound_runtime_must_preserve_predicate'},
        'previous_amendment': {'source_doc': 'ND-38-2024', 'source_provision': 'Điều60',
            'target_doc': 'ND-135-2021', 'source_title_topic': 'fisheries',
            'relation_verified_from_operative_clause_not_title': True,
            'targets': ['khoản1 Điều1', 'khoản1 Điều2', 'điểm k khoản1 Điều6',
                'điểm m khoản2 Điều9', 'điểm i khoản2 Điều12', 'khoản9 Điều18', 'Danh mục X Phụ lục'],
            'canonical_materialization_admitted': False},
        'packets': packets, 'admitted': False, 'full_closure': False}
    (out / 'review.json').write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({'official_dependency_packets': 2, 'conditional_quote_verified': True,
        'nd38_to_nd135_operative_article': 60, 'admitted': False}))


if __name__ == '__main__':
    main()
