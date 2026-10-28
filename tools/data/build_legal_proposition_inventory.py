"""Create an immutable structural inventory; no semantic labels or train admission.

The entire corrected corpus is represented, including source-relative tables and
non-article context. Previous relation decisions are evidence only: their old
eligibility booleans never filter this edition.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_CORPUS = ROOT / 'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
DEFAULT_RELATIONS = ROOT / 'reports/reranker-source-correction-20261027/relations-v2/chunk-decisions.json'
DEFAULT_OUTPUT = ROOT / 'reports/reranker-balanced-v1/P0-inventory'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf8')).hexdigest()


def _rows(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, (str, Path)):
        path = Path(value)
        if path.suffix == '.jsonl':
            data = [json.loads(line) for line in path.read_text(encoding='utf8').splitlines() if line.strip()]
        else:
            data = json.loads(path.read_text(encoding='utf8'))
    else:
        data = value
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise ValueError('inventory_input_must_be_list_of_objects')
    return data


def canonical_family(row: dict[str, Any]) -> str | None:
    article = (row.get('article_path') or {}).get('article')
    if not isinstance(article, str) or not re.fullmatch(r'Điều\s+\d+', article):
        return None
    doc = re.sub(r'-P[12]$', '', row['doc_id'])
    number = re.search(r'\d+', article).group()
    expected = f'{doc}::dieu_{number}'
    parts = row['chunk_id'].split('::')
    actual = re.sub(r'-P[12]$', '', parts[0]) + '::' + parts[1] if len(parts) > 1 else None
    if actual != expected:
        raise ValueError('candidate_id_article_path_disagree:' + row['chunk_id'])
    return expected


@dataclass(frozen=True)
class InventoryResult:
    articles: list[dict[str, Any]]
    legal_unit_candidates: list[dict[str, Any]]
    row_dispositions: list[dict[str, Any]]
    summary: dict[str, Any]


def build_inventory(corpus: Any, relations: Any, tokenizer: Any = None) -> InventoryResult:
    """Build structural candidates without invoking a model or inferring topics.

    ``tokenizer`` is optional diagnostic input. No query exists at this stage,
    therefore no token count here certifies pair-384 evidence visibility.
    """
    rows = _rows(corpus)
    relation_rows = _rows(relations)
    relation_by_id: dict[str, dict[str, Any]] = {}
    for relation in relation_rows:
        cid = relation.get('chunk_id')
        if not isinstance(cid, str) or not cid:
            raise ValueError('invalid_relation_chunk_id')
        if cid in relation_by_id:
            raise ValueError('duplicate_relation_chunk_id:' + cid)
        relation_by_id[cid] = relation

    seen: set[str] = set()
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    dispositions: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    for row in rows:
        cid = row.get('chunk_id')
        if not isinstance(cid, str) or not cid:
            raise ValueError('invalid_candidate_id')
        if cid in seen:
            raise ValueError('duplicate_candidate_id:' + cid)
        seen.add(cid)
        if not isinstance(row.get('doc_id'), str) or not row['doc_id']:
            raise ValueError('invalid_doc_id:' + cid)
        body = row.get('text')
        if not isinstance(body, str):
            raise ValueError('invalid_candidate_text:' + cid)
        path = row.get('article_path') or {}
        if not isinstance(path, dict):
            raise ValueError('invalid_article_path:' + cid)
        family = canonical_family(row)
        relation = relation_by_id.get(cid)
        if relation and relation.get('canonical_family') != family:
            raise ValueError('relation_family_disagree:' + cid)
        if family:
            grouped[family].append(row)
        role = str(row.get('doc_role') or '').casefold()
        if role in {'blank_form', 'form', 'form_template', 'appendix_form'}:
            disposition = 'form_excluded_pending_review'
        elif path.get('appendix'):
            disposition = 'appendix_pending_review'
        elif row.get('level') == 'table_fact':
            disposition = 'table_fact_pending_review'
        elif family:
            disposition = 'canonical_article_candidate'
        elif path.get('article'):
            disposition = 'quarantine_noncanonical_article_path'
        else:
            disposition = 'context_without_canonical_article'
        warnings: list[str] = []
        start, end = row.get('page_start'), row.get('page_end')
        valid_page = (isinstance(start, int) and not isinstance(start, bool) and start > 0
                      and isinstance(end, int) and not isinstance(end, bool) and end >= start)
        if not valid_page:
            warnings.append('pdf_page_locator_missing_or_invalid')
        body_hash = hashlib.sha256(body.encode('utf8')).hexdigest()
        record_hash = digest(row)
        disposition_row = {
            'chunk_id': cid, 'doc_id': row['doc_id'], 'canonical_family': family,
            'disposition': disposition, 'body_sha256': body_hash,
            'source_record_sha256': record_hash, 'source_content_hash': row.get('content_hash'),
            'warnings': warnings, 'train_admitted': False,
        }
        dispositions.append(disposition_row)
        if disposition in {'canonical_article_candidate', 'table_fact_pending_review', 'appendix_pending_review'}:
            candidates.append({
                **disposition_row,
                'legal_unit_id': 'legal-unit:' + hashlib.sha256(cid.encode()).hexdigest()[:24],
                'source_record': row,
                'source_locator': {key: row.get(key) for key in (
                    'source_md', 'source_pdf', 'page_start', 'page_end', 'pages')},
                'text': body,
                'quote': body,
                'article_path': path,
                'heading_chain': row.get('heading_chain'),
                'prior_relation_reference': relation,
                'source_group': None, 'split': None, 'topic': None,
                'semantic_status': 'pending_proposition_review',
                'passage_token_count_diagnostic': len(tokenizer.encode(body).ids) if tokenizer is not None else None,
                'pair_384_visibility_verified': False,
            })

    unknown_relations = set(relation_by_id) - seen
    if unknown_relations:
        raise ValueError('relation_chunk_not_in_corpus:' + sorted(unknown_relations)[0])
    articles = []
    for family, matches in sorted(grouped.items()):
        pages = [page for row in matches for page in (row.get('page_start'), row.get('page_end'))
                 if isinstance(page, int) and not isinstance(page, bool) and page > 0]
        articles.append({
            'canonical_family': family,
            'article': matches[0]['article_path']['article'],
            'document_parts': sorted({row['doc_id'] for row in matches}),
            'chunk_ids': [row['chunk_id'] for row in matches],
            'chunk_count': len(matches),
            'page_start': min(pages) if pages else None,
            'page_end': max(pages) if pages else None,
            'status': 'structural_inventory_pending_semantic_review',
            'source_group': None, 'split': None, 'train_admitted': False,
        })
    summary = {
        'edition': 'balanced-legal-unit-inventory-v1',
        'all_candidate_rows': len(rows),
        'disposition_rows': len(dispositions),
        'canonical_article_rows': sum(len(matches) for matches in grouped.values()),
        'canonical_families': len(articles),
        'table_fact_rows': sum(row.get('level') == 'table_fact' for row in rows),
        'legal_unit_candidates': len(candidates),
        'dispositions': dict(sorted(Counter(row['disposition'] for row in dispositions).items())),
        'documents': dict(sorted(Counter(row['doc_id'] for row in rows).items())),
        'relations_references': len(relation_rows),
        'train_admitted': 0, 'api_requests': 0,
        'semantic_propositions_counted': False,
        'token_visibility_gate': 'deferred_until_query_passage_pairs_exist',
        'limitations': [
            'Structural inventory does not certify semantic source scope, validity, topic or train eligibility.',
            'Prior relation decisions are references only; split is rebuilt in Task 2.',
            'Source records and text are preserved verbatim; no missing PDF locator is invented.',
            'Table facts and non-article context are accounted separately from canonical articles.',
        ],
    }
    return InventoryResult(articles, candidates, dispositions, summary)


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf8')


def export_inventory(result: InventoryResult, output: Path, *, execution_id: str,
                     inputs: dict[str, str], expected_counts: dict[str, int] | None = None) -> dict[str, Any]:
    """Create one edition exactly once, failing before mutation on existing paths."""
    if not isinstance(execution_id, str) or not execution_id.strip():
        raise ValueError('missing_harness_execution_id')
    output = Path(output)
    if output.exists():
        raise FileExistsError('immutable_inventory_output_exists:' + str(output))
    for path, expected in inputs.items():
        if sha(Path(path)) != expected:
            raise ValueError('inventory_input_hash_changed:' + path)
    errors = [f'{key}:expected={expected}:actual={result.summary.get(key)}'
              for key, expected in (expected_counts or {}).items() if result.summary.get(key) != expected]
    if result.summary['all_candidate_rows'] != result.summary['disposition_rows']:
        errors.append('incomplete_row_dispositions')
    gate_name = 'STOP_NOT_MET_INVENTORY' if errors else 'PASS_INVENTORY'
    gate = {'gate': gate_name, 'execution_id': execution_id, 'metrics': result.summary,
            'errors': errors, 'train_admitted': 0}
    output.mkdir(parents=True)
    for name, rows in [('articles.jsonl', result.articles),
                       ('legal-unit-candidates.jsonl', result.legal_unit_candidates),
                       ('row-dispositions.jsonl', result.row_dispositions)]:
        (output / name).write_text(''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n'
                                         for row in rows), encoding='utf8')
    _write_json(output / 'summary.json', result.summary)
    _write_json(output / 'gate.json', gate)
    _write_json(output / 'manifest.json', {
        'edition': result.summary['edition'], 'gate': gate_name, 'execution_id': execution_id,
        'inputs': inputs, 'code': {str(Path(__file__).resolve()): sha(Path(__file__))},
        'outputs': {path.name: sha(path) for path in sorted(output.iterdir()) if path.is_file()},
        'train_admitted': 0,
    })
    return gate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corpus', type=Path, default=DEFAULT_CORPUS)
    parser.add_argument('--relations', type=Path, default=DEFAULT_RELATIONS)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--harness-execution-id', required=True)
    args = parser.parse_args(argv)
    inputs = {str(path): sha(path) for path in (args.corpus, args.relations)}
    # Read-only verification: both edition manifests bind their actual bytes.
    for source, label in ((args.corpus, 'candidate'), (args.relations, 'relation')):
        source_manifest = source.parent / 'manifest.json'
        manifest = json.loads(source_manifest.read_text(encoding='utf8'))
        if not isinstance(manifest.get('outputs'), dict) or source.name not in manifest['outputs']:
            raise ValueError(label + '_manifest_missing_source_output')
        for name, expected in manifest.get('outputs', {}).items():
            if sha(source_manifest.parent / name) != expected:
                raise ValueError(label + '_output_hash_changed:' + name)
        inputs[str(source_manifest)] = sha(source_manifest)
    result = build_inventory(args.corpus, args.relations)
    gate = export_inventory(result, args.output, execution_id=args.harness_execution_id,
                            inputs=inputs, expected_counts={
                                'all_candidate_rows': 5616, 'canonical_article_rows': 5015,
                                'canonical_families': 507, 'disposition_rows': 5616,
                            })
    print(json.dumps({'gate': gate['gate'], 'metrics': result.summary}, ensure_ascii=True))
    # A controlled STOP is successful evidence production; the harness reads
    # gate.json to decide whether it may advance. Exceptions remain nonzero.
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
