import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

bundle = Path('reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5')
train = [json.loads(l) for l in (bundle / 'S431/train-pairs.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
val = [json.loads(l) for l in (bundle / 'validation.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
corpus = [json.loads(l) for l in Path('data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]

def norm_text(s: str) -> str:
    return re.sub(r'\s+', ' ', s.strip()).lower()

train_passages = {}
for r in train:
    h = hashlib.sha256(norm_text(r['passage']).encode('utf-8')).hexdigest()
    train_passages[h] = r

val_passages = set()
val_docs_and_articles = set()
for r in val:
    for c in r['candidates']:
        val_passages.add(hashlib.sha256(norm_text(c['passage']).encode('utf-8')).hexdigest())

corpus_norm = {}
for c in corpus:
    t = c.get('text') or ''
    h = hashlib.sha256(norm_text(t).encode('utf-8')).hexdigest()
    corpus_norm[c['chunk_id']] = (h, t, c.get('doc_id'))

print('Unique normalized S431 passages:', len(train_passages))
print('Unique normalized Val70 passages:', len(val_passages))
print('S431 vs Val70 exact norm-text overlap:', len(set(train_passages) & val_passages))
print('Corpus chunks:', len(corpus))
print('Corpus vs Val70 exact norm-text overlap:', len({h for h, _, _ in corpus_norm.values()} & val_passages))

# Check same-doc passages in S431 per query
doc_to_passages = defaultdict(set)
for r in train:
    doc = str(r.get('canonical_family', '')).split('::')[0]
    if r['label'] == 1.0:
        doc_to_passages[doc].add(r['visible_passage_sha256'])

queries_with_same_doc_others = 0
for r in train:
    if r['label'] == 1.0:
        doc = str(r.get('canonical_family', '')).split('::')[0]
        if len(doc_to_passages[doc]) > 1:
            queries_with_same_doc_others += 1
print('S431 queries with >1 positive passage in same doc within S431:', queries_with_same_doc_others, '/ 431')
