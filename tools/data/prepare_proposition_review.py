"""Read-only structural capacity preflight before any proposition LLM call.

This can prove a default-cap contradiction, never sufficient semantic breadth.
Table groups and cap exceptions require semantic feasibility review.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf8'))


def _positive_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError('invalid_positive_integer:' + label)
    return value


def inspect_preflight(split_root: Path | str, *, max_queries_per_article: int = 6,
                      minimum_coverage_units: int = 350,
                      cap_exceptions: tuple[dict[str, Any], ...] | None = (),
                      structural_gate: bool = False) -> dict[str, Any]:
    """Verify manifest outputs before parsing decisions, then inspect train scope.

    ``cap_exceptions=()`` applies the approved default cap without exceptions;
    ``None`` explicitly means the cap-exception inventory is unknown. Nonempty
    exceptions are never auto-validated by this structural diagnostic.
    """
    cap = _positive_int(max_queries_per_article, 'max_queries_per_article')
    minimum = _positive_int(minimum_coverage_units, 'minimum_coverage_units')
    root = Path(split_root).resolve()
    manifest_path = root / 'manifest.json'
    manifest_hash = _sha(manifest_path)
    manifest = _json(manifest_path)
    if not isinstance(manifest, dict) or not isinstance(manifest.get('outputs'), dict):
        raise ValueError('invalid_split_manifest')
    if 'split-decisions.json' not in manifest['outputs']:
        raise ValueError('split_decisions_not_pinned_in_manifest')
    inputs = {str(manifest_path): manifest_hash}
    for filename, expected in manifest['outputs'].items():
        if not isinstance(filename, str) or not isinstance(expected, str):
            raise ValueError('invalid_split_output_pin')
        path = (root / filename).resolve()
        if not path.is_relative_to(root):
            raise ValueError('split_output_outside_edition:' + filename)
        if not path.is_file() or _sha(path) != expected:
            raise ValueError('split_output_hash_mismatch:' + filename)
        inputs[str(path)] = expected
    # Every output hash is checked before any split decision is deserialized.
    decisions = _json(root / 'split-decisions.json')
    if not isinstance(decisions, list) or not all(isinstance(row, dict) for row in decisions):
        raise ValueError('invalid_split_decisions')
    families: dict[str, list[str]] = defaultdict(list)
    tables: dict[str, list[str]] = defaultdict(list)
    unknown_train_nodes: list[str] = []
    seen: set[str] = set()
    excluded_nonroad = 0
    for row in decisions:
        cid = row.get('chunk_id')
        if not isinstance(cid, str) or not cid:
            raise ValueError('invalid_split_chunk_id')
        if cid in seen:
            raise ValueError('duplicate_split_chunk_id:' + cid)
        seen.add(cid)
        if row.get('split') != 'train':
            continue
        family = row.get('canonical_family')
        kind = row.get('node_kind')
        if family is not None:
            if not isinstance(family, str) or not family:
                raise ValueError('invalid_canonical_family:' + cid)
            if row.get('road_domain_allowed') is False:
                excluded_nonroad += 1
                continue
            if row.get('road_domain_allowed') is not True:
                unknown_train_nodes.append(cid)
                continue
            families[family].append(cid)
        elif kind == 'table_group':
            node = row.get('source_node_id')
            if not isinstance(node, str) or not node:
                unknown_train_nodes.append(cid)
            else:
                tables[node].append(cid)
        else:
            unknown_train_nodes.append(cid)
    upper = len(families) * cap
    reasons: list[str] = []
    if tables:
        reasons.append('train_table_group_semantic_units_unknown')
    if unknown_train_nodes:
        reasons.append('train_source_node_or_domain_inventory_incomplete')
    if cap_exceptions is None:
        reasons.append('cap_exception_inventory_unknown')
    elif cap_exceptions:
        reasons.append('cap_exceptions_require_independent_proposition_review')
    if not reasons and upper < minimum:
        gate = 'STOP_NOT_MET_FEASIBILITY_DEFAULT_CAP'
        reasons.append('article_default_query_cap_below_minimum_distinct_units')
    else:
        gate = 'REQUIRE_SEMANTIC_FEASIBILITY'
        if not reasons:
            if structural_gate:
                gate = 'PASS_STRUCTURAL_FEASIBILITY'
            reasons.append('structural_query_upper_bound_does_not_verify_semantic_coverage')
    return {
        'gate': gate,
        'edition': 'balanced-proposition-preflight-v1',
        'source_split_edition': manifest.get('edition'),
        'source_manifest_sha256': manifest_hash,
        'inputs': inputs,
        'metrics': {
            'all_split_rows': len(decisions),
            'eligible_train_canonical_families': len(families),
            'eligible_train_article_chunks': sum(map(len, families.values())),
            'train_table_groups': len(tables),
            'train_table_chunks': sum(map(len, tables.values())),
            'unknown_train_node_chunks': len(unknown_train_nodes),
            'excluded_nonroad_train_chunks': excluded_nonroad,
            'default_max_queries_per_article': cap,
            'default_cap_query_slots_upper_bound': upper,
            'minimum_distinct_coverage_units': minimum,
            'minimum_training_queries_implied_by_coverage_units': minimum,
        },
        'reasons': reasons,
        'cap_policy': {'mode': 'default_without_exceptions' if cap_exceptions == () else 'review_required',
                       'supplied_exceptions': None if cap_exceptions is None else list(cap_exceptions)},
        'training_articles': [{'canonical_family': family, 'chunk_ids': sorted(ids)}
                              for family, ids in sorted(families.items())],
        'training_table_groups': [{'source_node_id': node, 'chunk_ids': sorted(ids)}
                                  for node, ids in sorted(tables.items())],
        'unknown_train_node_chunk_ids': sorted(unknown_train_nodes),
        'semantic_capacity_verified': False, 'corpus_exhausted': False,
        'train_admitted': 0, 'api_requests': 0,
        'limitations': [
            'This is a structural upper bound under the approved default article cap, not a semantic unit count.',
            'Table groups and cap exceptions require independent semantic review before a capacity conclusion.',
            'A bounded default-cap STOP does not prove that the corpus has no additional legal content.',
            'No proposition extraction, query authoring, API call, training or source modification is performed.',
        ],
    }


def export_preflight(result: dict[str, Any], output: Path | str, *, execution_id: str) -> dict[str, Any]:
    destination = Path(output)
    if destination.exists():
        raise FileExistsError('immutable_preflight_output_exists:' + str(destination))
    if not isinstance(execution_id, str) or not execution_id.strip():
        raise ValueError('missing_harness_execution_id')
    for filename, expected in result['inputs'].items():
        if _sha(Path(filename)) != expected:
            raise ValueError('preflight_input_changed_before_export:' + filename)
    payload = {**result, 'execution_id': execution_id}
    destination.mkdir(parents=True)
    def write(name: str, data: Any) -> None:
        (destination / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf8')
    write('preflight.json', payload)
    write('gate.json', {'gate': payload['gate'], 'execution_id': execution_id,
                        'metrics': payload['metrics'], 'reasons': payload['reasons']})
    for name, rows in (('training-articles.jsonl', payload['training_articles']),
                       ('training-table-groups.jsonl', payload['training_table_groups'])):
        (destination / name).write_text(''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n'
                                              for row in rows), encoding='utf8')
    write('manifest.json', {'edition': result['edition'], 'execution_id': execution_id,
                            'gate': result['gate'], 'inputs': result['inputs'],
                            'code': {str(Path(__file__).resolve()): _sha(Path(__file__))},
                            'outputs': {path.name: _sha(path) for path in sorted(destination.iterdir()) if path.is_file()}})
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split-root', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--harness-execution-id')
    parser.add_argument('--structural-gate', action='store_true')
    args = parser.parse_args(argv)
    result = inspect_preflight(args.split_root, structural_gate=args.structural_gate)
    if args.output is not None:
        if not args.harness_execution_id:
            parser.error('--output requires --harness-execution-id')
        result = export_preflight(result, args.output, execution_id=args.harness_execution_id)
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
