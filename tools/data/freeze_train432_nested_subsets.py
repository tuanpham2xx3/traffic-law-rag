"""Create immutable nested S150/S300/S432 subsets from reviewed TRAIN data."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, write_stage

V3 = ROOT / 'reports/train432-pretrain-v3'
TRAIN_DIR = V3 / '03-reviewed-training-data'
OVERLAP = ROOT / 'reports/train432-pretrain-v2/overlap-topic-review/pair-adjudications.jsonl'
OUT = V3 / '06-nested-train-subsets-v3'


def _sha(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _query_equivalence_groups(rows: list[dict]) -> dict[str, str]:
    by_id = {r['id']: r for r in rows}
    parent = {qid: qid for qid in by_id}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for edge in load_jsonl(OVERLAP):
        if edge.get('disposition') != 'full_equivalence':
            continue
        a, b = edge['query_ids']
        if a not in by_id or b not in by_id:
            raise ValueError(f"equivalence edge references absent TRAIN question: {a}/{b}")
        union(a, b)
    roots: dict[str, list[str]] = {}
    for qid in by_id:
        roots.setdefault(find(qid), []).append(qid)
    if any(len(g) > 2 for g in roots.values()):
        raise ValueError('unexpected large full-equivalence component')
    return {qid: 'query-equivalence::' + _sha(sorted(group))[:20]
            for group in roots.values() for qid in group}


def fact_coverage_units(rows: list[dict]) -> dict[str, list[str]]:
    """Atomic fact units; union only exact in-family matches and adjudicated equivalents."""
    nodes: dict[tuple[str, int], dict] = {}
    exact: dict[tuple[str, str], tuple[str, int]] = {}
    for row in rows:
        for index, fact in enumerate(row.get('required_facts', [])):
            node = (row['id'], index)
            nodes[node] = {'row': row, 'fact': fact}
            key = (row.get('canonical_family') or row['id'], normalized(fact.get('fact', '')))
            if key[1]:
                exact.setdefault(key, node)
    parent = {n: n for n in nodes}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for row in rows:
        for index, fact in enumerate(row.get('required_facts', [])):
            key = (row.get('canonical_family') or row['id'], normalized(fact.get('fact', '')))
            if key in exact:
                union((row['id'], index), exact[key])
    by_id = {r['id']: r for r in rows}
    for edge in load_jsonl(OVERLAP):
        if edge.get('disposition') != 'full_equivalence':
            continue
        a, b = edge['query_ids']
        if a not in by_id or b not in by_id:
            raise ValueError(f"fact equivalence edge references absent TRAIN question: {a}/{b}")
        for mapping in edge.get('fact_index_mappings', []):
            if mapping.get('equivalence_scope') != 'required_proposition':
                continue
            pair = ((a, mapping['left_fact_index']), (b, mapping['right_fact_index']))
            if any(node not in nodes for node in pair):
                raise ValueError(f'invalid adjudicated fact mapping: {pair}')
            union(*pair)
    members: dict[tuple[str, int], list[tuple[str, int]]] = {}
    for node in nodes:
        members.setdefault(find(node), []).append(node)
    unit = {root: 'fact-unit::' + _sha(sorted(group))[:20] for root, group in members.items()}
    return {qid: [unit[find((qid, i))] for i in range(len(row.get('required_facts', [])))]
            for qid, row in by_id.items()}


def _order_units(rows: list[dict], query_unit_by_id: dict[str, str], fact_units: dict[str, list[str]]) -> list[str]:
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(query_unit_by_id[row['id']], []).append(row)
    for group in groups.values():
        group.sort(key=lambda r: r['id'])
    counts_topic: Counter[str] = Counter()
    counts_instrument: Counter[str] = Counter()
    counts_family: Counter[str] = Counter()
    counts_risk: Counter[str] = Counter()
    ordered: list[str] = []
    remaining = set(groups)
    covered_facts: set[str] = set()
    while remaining:
        def candidate(unit: str) -> tuple:
            row = groups[unit][0]
            topic = row.get('topic') or 'unknown'
            instrument = row.get('instrument_id') or 'unknown'
            family = row.get('canonical_family') or 'unknown'
            risk = sampling_risk(row)['tier']
            novel_facts = len(set(fact_units[row['id']]) - covered_facts)
            # Prefer queries that add distinct atomic facts, then balance topic/document.
            return (-novel_facts, counts_topic[topic], counts_instrument[instrument], counts_risk[risk], counts_family[family], _sha([unit, row['id']]))
        unit = min(remaining, key=candidate)
        row = groups[unit][0]
        ordered.append(unit)
        counts_topic[row.get('topic') or 'unknown'] += 1
        counts_instrument[row.get('instrument_id') or 'unknown'] += 1
        counts_family[row.get('canonical_family') or 'unknown'] += 1
        counts_risk[sampling_risk(row)['tier']] += 1
        covered_facts.update(fact_units[row['id']])
        remaining.remove(unit)
    return ordered


def sampling_risk(row: dict) -> dict:
    """Observable evaluation/training complexity flags, not a legal-risk judgment."""
    query = row.get('query', '')
    facts = ' '.join(f.get('fact', '') for f in row.get('required_facts', []))
    text = (query + ' ' + facts).casefold()
    tags = []
    if len(row.get('required_facts', [])) > 1:
        tags.append('multi_fact')
    if re.search(r'\b(trừ|ngoại trừ|trường hợp|nếu|trừ trường hợp)\b', text):
        tags.append('conditional_or_exception')
    if re.search(r'\d|%|đồng|ngày|tháng|năm|điểm', text):
        tags.append('numeric_or_temporal')
    if row.get('topic') == 'legal_effect_amendment' or re.search(r'hiệu lực|sửa đổi|bãi bỏ|thay thế', text):
        tags.append('legal_effect_or_timeline')
    tier = 'high_complexity' if any(t in tags for t in ('multi_fact','conditional_or_exception','legal_effect_or_timeline')) else ('numeric' if 'numeric_or_temporal' in tags else 'standard')
    return {'tags': tags or ['none_detected'], 'tier': tier}


def build() -> dict[str, dict]:
    rows = load_jsonl(TRAIN_DIR / 'train.jsonl')
    pairs = load_jsonl(TRAIN_DIR / 'train-pairs.jsonl')
    if len(rows) != 432 or len({r['id'] for r in rows}) != 432:
        raise ValueError('expected 432 unique reviewed TRAIN questions')
    ids = {r['id'] for r in rows}
    if any(p['query_id'] not in ids for p in pairs):
        raise ValueError('pair refers to absent TRAIN question')
    query_unit_by_id = _query_equivalence_groups(rows)
    fact_units = fact_coverage_units(rows)
    ordered_units = _order_units(rows, query_unit_by_id, fact_units)
    row_by_id = {r['id']: r for r in rows}
    rows_by_unit: dict[str, list[dict]] = {}
    for r in rows:
        rows_by_unit.setdefault(query_unit_by_id[r['id']], []).append(r)
    # One representative per semantic-equivalence group for the learning curve.
    reps = {u: sorted(group, key=lambda r: r['id'])[0]['id'] for u, group in rows_by_unit.items()}
    selected = {
        'S150': {reps[u] for u in ordered_units[:150]},
        'S300': {reps[u] for u in ordered_units[:300]},
        'S432': set(ids),
    }
    if not selected['S150'] < selected['S300'] < selected['S432']:
        raise ValueError('nested subsets are not strictly nested')
    result = {}
    for name, chosen in selected.items():
        subset_rows = [r for r in rows if r['id'] in chosen]
        subset_pairs = [p for p in pairs if p['query_id'] in chosen]
        result[name] = {
            'questions.jsonl': subset_rows,
            'train-pairs.jsonl': subset_pairs,
            'selection.jsonl': [{'query_id': r['id'], 'query_equivalence_id': query_unit_by_id[r['id']],
                                 'fact_coverage_unit_ids': fact_units[r['id']],
                                 'sampling_complexity': sampling_risk(r),
                                 'selection_role': 'all_rows' if name == 'S432' else ('unit_representative' if reps[query_unit_by_id[r['id']]] == r['id'] else 'equivalent_example_held_out')}
                                for r in subset_rows],
            'summary.json': {
                'subset': name, 'questions': len(subset_rows), 'pairs': len(subset_pairs),
                'positive_pairs': sum(p['label'] == 1.0 for p in subset_pairs),
                'negative_pairs': sum(p['label'] == 0.0 for p in subset_pairs),
                'coverage_units': len({u for r in subset_rows for u in fact_units[r['id']]}),
                'topic_counts': dict(sorted(Counter(r.get('topic') or 'unknown' for r in subset_rows).items())),
                'instrument_counts': dict(sorted(Counter(r.get('instrument_id') or 'unknown' for r in subset_rows).items())),
                'sampling_complexity_tier_counts': dict(sorted(Counter(sampling_risk(r)['tier'] for r in subset_rows).items())),
                'sampling_complexity_tag_counts': dict(sorted(Counter(tag for r in subset_rows for tag in sampling_risk(r)['tags']).items())),
                'current_law_certified': False,
                'model_training_authorized': False,
            }
        }
    # Confirm nesting at the row level and exact source-record preservation.
    assert selected['S150'] <= selected['S300'] <= selected['S432']
    for name in ('S150', 'S300', 'S432'):
        assert all(row_by_id[r['id']] == r for r in result[name]['questions.jsonl'])
    return result


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f'immutable output already exists: {OUT}')
    stages = build()
    for name, files in stages.items():
        write_stage(OUT / name, files, schema=f'train432-nested-{name.lower()}-v1',
                    inputs=[TRAIN_DIR / 'manifest.json', OVERLAP, Path(__file__)], passed=False)
    summary = {name: data['summary.json'] for name, data in stages.items()}
    (OUT / 'nested-summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUT / 'nested-manifest.json').write_text(json.dumps({
        'schema': 'train432-nested-subsets-v1', 'passed': False,
        'inputs': [str(TRAIN_DIR / 'manifest.json'), str(OVERLAP)],
        'subsets': {name: _sha(data['selection.jsonl']) for name, data in stages.items()},
        'reason_pending': 'Evaluation answer-source and full 50-candidate relevance review gates are still being completed.'
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
