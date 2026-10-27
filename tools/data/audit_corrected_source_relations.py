"""Offline, conservative source-family relation audit for a corrected edition.

This emits a new rejudge eligibility report, never a train admission or relabel.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

from tools.data.improve_synthetic_pilot import BOILERPLATE, family, gold_inventory, source_packet
from tools.data.synthetic_500 import tt13_roots

ROOT = Path('reports/reranker-source-correction-20261027')
CANDIDATE = ROOT / 'candidate-v5'
SPLIT = Path('reports/synthetic-500-20261025/split-manifest.json')
OLD = Path('reports/production-candidate-20261010/P4/source-corpus.jsonl')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def read_rows(path):
    return [json.loads(s) for s in Path(path).read_text(encoding='utf-8').splitlines() if s.strip()]


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def verify_pinned_gold_inputs(inputs):
    for row in inputs:
        if sha(row['path']) != row['sha256']:
            raise ValueError('gold_input_hash_mismatch:' + row['path'])


def canonical_family(row):
    article = (row.get('article_path') or {}).get('article')
    if not isinstance(article, str) or not re.fullmatch(r'Điều\s+\d+', article):
        return None
    expected = re.sub(r'-P[12]$', '', row['doc_id']) + '::dieu_' + re.search(r'\d+', article).group()
    actual = family(row['chunk_id'])
    if actual != expected:
        raise ValueError('candidate_id_article_path_disagree:' + row['chunk_id'])
    return expected


def normalized_body(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def domain_allowed(row, root_articles, inherited_excluded):
    if row['chunk_id'] in inherited_excluded:
        return False
    return row['doc_id'] != 'TT-13-2025-BCA-P1' or root_articles.get(row['chunk_id']) in {6,7,9,10,11,12}


def exact_body_edges(rows):
    buckets = defaultdict(list)
    for row in rows:
        text = normalized_body(row['text'])
        if text:
            buckets[hashlib.sha256(text.encode()).hexdigest()].append(row)
    edges = []
    for digest, matches in sorted(buckets.items()):
        # A star preserves the entire connected component without O(n^2) output.
        representatives = {r['family']: r for r in matches}
        keys = sorted(representatives)
        for other in keys[1:]:
            a, b = representatives[keys[0]], representatives[other]
            edges.append({'a':keys[0], 'b':other, 'kind':'exact_normalized_body',
                          'normalized_body_sha256':digest,
                          'witness_chunk_ids':[a['chunk_id'], b['chunk_id']]})
    return edges


def lexical_edges(rows):
    if len(rows) < 2:
        return [], {'eligible_rows':len(rows), 'vocabulary_features':0}
    vec = TfidfVectorizer(analyzer='char', ngram_range=(3,5), min_df=2, max_features=100000)
    try:
        matrix = vec.fit_transform(r['text'] for r in rows)
    except ValueError as exc:
        if 'empty vocabulary' not in str(exc) and 'no terms remain' not in str(exc).lower():
            raise
        return [], {'eligible_rows':len(rows), 'vocabulary_features':0}
    model = NearestNeighbors(metric='cosine', algorithm='brute').fit(matrix)
    distances, indices = model.radius_neighbors(matrix, radius=.15)
    edges = []
    for i, (ds, js) in enumerate(zip(distances, indices)):
        for distance, j in zip(ds, js):
            if j <= i or rows[i]['family'] == rows[j]['family']:
                continue
            edges.append({'a':rows[i]['family'], 'b':rows[j]['family'],
                          'kind':'tfidf_char_3_5_cosine_ge_0.85', 'cosine_similarity':float(1-distance),
                          'witness_chunk_ids':[rows[i]['chunk_id'], rows[j]['chunk_id']]})
    return edges, {'eligible_rows':len(rows), 'vocabulary_features':len(vec.vocabulary_)}


def classify_families(current_families, groups, edges, gold_families, foreign_origins):
    parent = {f:f for f in current_families | gold_families}
    for g in groups:
        for f in g['families']:
            parent.setdefault(f, f)

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[max(a,b)] = min(a,b)

    old_splits = defaultdict(set)
    old_groups = defaultdict(set)
    for g in groups:
        if g['split'] not in {'train','validation','test'}:
            raise ValueError('unknown_prior_split:' + str(g['split']))
        for f in g['families']:
            union(g['families'][0], f)
            old_splits[f].add(g['split'])
            old_groups[f].add(g['id'])
    for a, b in edges:
        union(a, b)
    components = defaultdict(set)
    for f in parent:
        components[find(f)].add(f)
    results = {}
    for cid, members in sorted(components.items()):
        splits = set().union(*(old_splits[f] for f in members))
        active = members & current_families
        unassigned = sorted(f for f in active if not old_splits[f])
        gold = sorted(members & gold_families)
        foreign = sorted(members & foreign_origins)
        if gold:
            status = 'excluded_gold_component'
        elif len(splits) > 1:
            status = 'quarantine_split_conflict'
        elif foreign:
            status = 'quarantine_corrected_origin_component'
        elif unassigned:
            status = 'quarantine_unassigned_family_component'
        elif splits == {'test'}:
            status = 'excluded_frozen_test_component'
        elif splits == {'validation'}:
            status = 'excluded_frozen_validation_component'
        elif splits == {'train'}:
            status = 'retain_train_group_pending_semantic_reaudit'
        else:
            status = 'quarantine_no_prior_assignment'
        info = {'component_id':cid, 'members':sorted(members), 'prior_splits':sorted(splits),
                'prior_group_ids':sorted(set().union(*(old_groups[f] for f in members))),
                'explicit_gold_members':gold, 'corrected_origin_members':foreign,
                'unassigned_current_members':unassigned, 'status':status, 'train_admitted':False}
        for f in active:
            results[f] = info
    return results


def run(candidate=CANDIDATE, out=ROOT/'relations-v2'):
    candidate, out = Path(candidate), Path(out)
    if out.exists():
        raise FileExistsError('New immutable relation report output required')
    split = read_json(SPLIT)
    if sha(OLD) != split['corpus_sha256']:
        raise ValueError('frozen_source_hash_mismatch')
    verify_pinned_gold_inputs(split['gold_inputs'])
    # Only after every pinned input passes do we ask the existing inventory
    # helper to parse Gold. Extra/unpinned files are also a hard gate failure.
    _, gold, inputs = gold_inventory()
    normalize_path = lambda p: str(Path(p)).replace('\\','/')
    expected = {normalize_path(r['path']):r['sha256'] for r in split['gold_inputs']}
    actual = {normalize_path(r['path']):r['sha256'] for r in inputs}
    if actual != expected:
        raise ValueError('gold_inventory_input_set_or_hash_changed')
    manifest = read_json(candidate/'manifest.json')
    for name, digest in manifest['outputs'].items():
        if sha(candidate/name) != digest:
            raise ValueError('candidate_output_hash_mismatch:' + name)
    if read_json(candidate/'content-mapping-audit.json')['gate'] != 'PASS_CONTENT_CONSERVATION_DIAGNOSTIC':
        raise ValueError('candidate_content_mapping_gate_not_pass')
    rows = read_rows(candidate/'source-corpus.candidate.jsonl')
    old = {r['chunk_id']:r for r in read_rows(OLD)}
    by_id = {r['chunk_id']:r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError('duplicate_candidate_ids')
    current = []
    for row in rows:
        f = canonical_family(row)
        if f:
            current.append({**row, 'family':f})
    mapping = read_json(candidate/'chunk-mapping.json')
    old_domain_excluded = {r['chunk_id'] for r in split['domain_excluded']}
    inherited_domain_excluded = {cid for m in mapping if m['old_id'] in old_domain_excluded for cid in m['new_ids']}
    root_articles = tt13_roots(rows)
    foreign = set()
    origin_findings = []
    for m in mapping:
        prior = family(m['old_id'])
        for cid in m['new_ids']:
            new_family = canonical_family(by_id[cid])
            if new_family and prior != new_family:
                foreign.add(new_family)
                origin_findings.append({'old_id':m['old_id'], 'old_family':prior,
                                        'new_id':cid, 'new_family':new_family, 'mapping_status':m['status']})
    exact = exact_body_edges(current)
    eligible = [r for r in current if r.get('page_start') and
                not isinstance(r.get('page_start'), bool) and
                not (r.get('article_path') or {}).get('appendix') and
                not (r.get('article_path') or {}).get('table') and
                350 <= len(r.get('text','')) <= 2200 and
                not BOILERPLATE.search(source_packet(r)['text'])]
    lexical, stats = lexical_edges(eligible)
    decisions = classify_families({r['family'] for r in current}, split['groups'],
                                 [(e['a'],e['b']) for e in exact+lexical], gold, foreign)
    eligible_ids = {r['chunk_id'] for r in eligible}
    chunk_decisions = []
    for row in rows:
        f = canonical_family(row)
        decision = decisions.get(f)
        status = decision['status'] if decision else 'excluded_not_canonical_normative_article'
        allowed_domain = domain_allowed(row, root_articles, inherited_domain_excluded)
        if decision and not allowed_domain:
            status = 'excluded_frozen_road_domain_or_unknown_root'
        # Passing family checks does not make a short/boilerplate source eligible.
        rejudge = status == 'retain_train_group_pending_semantic_reaudit' and row['chunk_id'] in eligible_ids
        chunk_decisions.append({'chunk_id':row['chunk_id'], 'canonical_family':f,
                                'component_id':decision['component_id'] if decision else None,
                                'status':status, 'structural_source_eligible':row['chunk_id'] in eligible_ids,
                                'road_domain_allowed':allowed_domain,
                                'tt13_root_article':root_articles.get(row['chunk_id']) if row['doc_id']=='TT-13-2025-BCA-P1' else None,
                                'eligible_for_rejudge_only':rejudge, 'train_admitted':False,
                                'body_sha256':hashlib.sha256(row['text'].encode()).hexdigest()})
    admitted = [r for r in chunk_decisions if r['eligible_for_rejudge_only']]
    assert all(not decisions[r['canonical_family']]['explicit_gold_members'] and
               decisions[r['canonical_family']]['prior_splits'] == ['train'] and
               not decisions[r['canonical_family']]['unassigned_current_members'] and
               not decisions[r['canonical_family']]['corrected_origin_members'] for r in admitted)
    summary = {'gate':'PASS_CONSERVATIVE_RELATIONS_FOR_REJUDGE', 'train_admitted':0,
               'source_hold_retained':True, 'old_split_modified':False, 'api_requests':0,
               'all_candidate_rows':len(rows), 'canonical_article_rows':len(current),
               'canonical_current_families':len(decisions), 'verified_gold_inputs':len(inputs),
               'explicit_gold_families':len(gold), 'exact_body_family_edges':len(exact),
               'lexical_chunk_edges':len(lexical), 'lexical_statistics':stats,
               'corrected_origin_families':sorted(foreign),
               'chunk_dispositions':dict(Counter(r['status'] for r in chunk_decisions)),
               'family_dispositions':dict(Counter(d['status'] for d in decisions.values())),
               'eligible_for_rejudge_only':len(admitted),
               'inherited_domain_excluded_chunks':len(inherited_domain_excluded),
               'algorithm':{'exact':'NFKC/casefold/whitespace body hash, all nonempty lengths for canonical article rows',
                            'near':'Char TF-IDF3-5,min_df2,max_features100000,cosine>=.85; frozen eligible350..2200body chars, valid page, no table/appendix, no boilerplate',
                            'old_group_edges':'All locked prior-group family unions retained; no reassignment',
                            'domain':'Frozen per-chunk road-only exclusions mapped conservatively; current TT13 roots must be in6/7/9/10/11/12, unknown roots excluded',
                            'conflicts':'Gold dominates; mixed split, corrected foreign origin, any unassigned current member quarantines component'},
               'limitations':['Lexical near-identical and exact-normalized text checks do not establish complete semantic duplicate or amendment relation coverage.',
                              'Family ambiguity may over-quarantine; corrected_origin count is review workload, not verified parser defect count.',
                              'Tables/non-article rows remain excluded from train/rejudge here; no missing legal context is supplied from external metadata.',
                              'This permits a bounded source rejudge queue only, not generation, training, validity certification or production release.']}
    out.mkdir(parents=True)
    write(out/'summary.json', summary)
    write(out/'family-decisions.json', decisions)
    write(out/'chunk-decisions.json', chunk_decisions)
    write(out/'relation-edges.json', exact+lexical)
    write(out/'foreign-origin-witnesses.json', origin_findings)
    paths = [SPLIT, OLD, candidate/'manifest.json', candidate/'source-corpus.candidate.jsonl',
             candidate/'chunk-mapping.json', candidate/'content-mapping-audit.json']
    write(out/'manifest.json', {'gate':summary['gate'], 'train_admitted':0,
          'inputs':{str(p):sha(p) for p in paths}, 'gold_inputs':inputs,
          'code':{str(Path(__file__)):sha(__file__),
                  'tools/data/improve_synthetic_pilot.py':sha('tools/data/improve_synthetic_pilot.py')},
          'outputs':{p.name:sha(p) for p in out.iterdir() if p.is_file()}})
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidate', type=Path, default=CANDIDATE)
    parser.add_argument('--out', type=Path, default=ROOT/'relations-v2')
    args = parser.parse_args()
    print(json.dumps(run(args.candidate, args.out), ensure_ascii=False))
