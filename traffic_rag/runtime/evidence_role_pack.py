"""Build bounded, shadow-only evidence packs with explicit relation roles.

The records in this module establish source and binding provenance only.  They
do not establish semantic entailment, legal effect, or current validity.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import re

from traffic_rag.runtime.semantic_coverage import CoverageContractError


VERSION = 'evidence-role-pack-shadow-v1'
_KINDS = {'references', 'repeals', 'amends', 'scope'}
_LOCATOR_FIELDS = {'article', 'clause', 'point', 'appendix', 'table'}


def _fail(code: str) -> None:
    raise CoverageContractError(code)


def _sha(value: object) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def _locator(value: object, code: str) -> dict[str, object]:
    if (not isinstance(value, dict) or not value
            or not set(value) <= _LOCATOR_FIELDS
            or not isinstance(value.get('article'), str)
            or not value['article'].strip()
            or any(v is not None and not isinstance(v, str) for v in value.values())):
        _fail(code)
    return {key: value.get(key) for key in ('article', 'clause', 'point', 'appendix', 'table')}


def _native_locator(value: object) -> dict[str, object]:
    """Validate native hierarchy metadata, then project only relation role fields.

    Chapter and section remain in the untouched native source and its digest;
    accepting them here does not expand the curated relation locator schema.
    """
    if (not isinstance(value, dict)
            or not set(value) <= _LOCATOR_FIELDS | {'chapter', 'section'}
            or any(item is not None and not isinstance(item, str) for item in value.values())):
        _fail('source_identity_or_body')
    return _locator({key: item for key, item in value.items() if key in _LOCATOR_FIELDS},
                    'source_identity_or_body')


def _source_record(source: object) -> dict[str, object] | None:
    if not isinstance(source, dict):
        return None
    chunk_id = source.get('chunk_id')
    body = source.get('text')
    doc_id = source.get('doc_id')
    symbol = source.get('official_symbol')
    headings = source.get('heading_chain')
    try:
        locator = _native_locator(source.get('article_path'))
    except CoverageContractError:
        return None
    if (not all(isinstance(value, str) and value.strip()
                for value in (chunk_id, body, doc_id, symbol))
            or len(body) > 100_000
            or not isinstance(headings, list)
            or not headings
            or any(not isinstance(item, str) or not item.strip() for item in headings)):
        return None
    return {
        'source_id': chunk_id,
        'chunk_id': chunk_id,
        'doc_id': doc_id,
        'official_symbol': symbol,
        'source_locator': locator,
        'source_quote': body,
        'source_start': 0,
        'source_end': len(body),
        'body_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest(),
        'heading_sha256': _sha(headings),
        'source_sha256': _sha(source),
        'native_source': deepcopy(source),
        'structural_provenance_verified': True,
        'semantic_entailment_verified': False,
        'current_validity_verified': False,
    }


def _verified_source(value: object) -> dict[str, object] | None:
    if not isinstance(value, dict) or 'source_quote' not in value:
        return _source_record(value)
    recomputed = _source_record(value.get('native_source'))
    if recomputed is None or any(value.get(key) != expected
                                 for key, expected in recomputed.items()):
        return None
    return recomputed


def _unknown(relation: dict[str, object], reason: str,
             *, unresolved_target: str | None = None) -> dict[str, object]:
    result = deepcopy(relation)
    result.update({
        'structural_status': 'unknown',
        'reason': reason,
        'identity_verified': False,
        'semantic_authority': 'advisory',
        'semantic_entailment_verified': False,
        'current_validity_verified': False,
        'shadow_only': True,
        'may_override_guard': False,
    })
    if unresolved_target is not None:
        result['unresolved_target'] = unresolved_target
    return result


def validate_relation(relation: dict[str, object],
                      sources_by_id: dict[str, object]) -> dict[str, object]:
    """Validate one curated relation without converting metadata into truth."""
    required = {
        'relation_id', 'kind', 'direction', 'governing_source',
        'governing_locator', 'target', 'operative', 'provenance_status', 'hop',
    }
    if (not isinstance(relation, dict) or set(relation) != required
            or not isinstance(sources_by_id, dict)):
        _fail('relation_schema')
    if (not isinstance(relation['relation_id'], str) or not relation['relation_id']
            or relation['kind'] not in _KINDS
            or relation['provenance_status'] not in {'adjudicated', 'candidate'}
            or not isinstance(relation['hop'], int) or isinstance(relation['hop'], bool)
            or relation['hop'] < 0):
        _fail('relation_schema')
    governing_locator = _locator(relation['governing_locator'], 'relation_schema')
    target = relation['target']
    operative = relation['operative']
    if (not isinstance(target, dict) or set(target) != {'source_id', 'locator'}
            or not isinstance(target.get('source_id'), str) or not target['source_id']
            or not isinstance(operative, dict) or set(operative) != {'source_id', 'quote'}
            or not isinstance(operative.get('source_id'), str)
            or not isinstance(operative.get('quote'), str) or not operative['quote']):
        _fail('relation_schema')
    target_locator = _locator(target['locator'], 'relation_schema')
    normalized = deepcopy(relation)
    normalized['governing_locator'] = governing_locator
    normalized['target']['locator'] = target_locator
    governing_id = relation['governing_source']
    target_id = target['source_id']
    if not isinstance(governing_id, str) or not governing_id:
        _fail('relation_schema')
    if relation['direction'] != 'governing_to_target':
        return _unknown(normalized, 'reverse_relation_direction')
    if relation['hop'] > 1:
        return _unknown(normalized, 'relation_hop_budget')
    governing_value = sources_by_id.get(governing_id)
    target_value = sources_by_id.get(target_id)
    if governing_value is None:
        return _unknown(normalized, 'unresolved_governing_source')
    if target_value is None:
        return _unknown(normalized, 'unresolved_target', unresolved_target=target_id)
    governing = _verified_source(governing_value)
    target_source = _verified_source(target_value)
    if (governing is None or governing.get('source_id') != governing_id
            or target_source is None or target_source.get('source_id') != target_id):
        return _unknown(normalized, 'source_identity_mismatch')
    if operative['source_id'] != governing_id:
        return _unknown(normalized, 'operative_binding_mismatch')
    if (governing.get('source_locator') != governing_locator
            or target_source.get('source_locator') != target_locator):
        return _unknown(normalized, 'locator_binding_mismatch')
    if operative['quote'] not in governing.get('source_quote', ''):
        return _unknown(normalized, 'operative_quote_mismatch')
    operative_start = governing['source_quote'].find(operative['quote'])
    normalized.update({
        'structural_status': 'pass',
        'reason': None,
        'identity_verified': True,
        'operative_source_sha256': governing['source_sha256'],
        'target_source_sha256': target_source['source_sha256'],
        'operative_binding': {
            'source_id': governing_id,
            'source_sha256': governing['source_sha256'],
            'body_sha256': governing['body_sha256'],
            'source_start': operative_start,
            'source_end': operative_start + len(operative['quote']),
            'source_quote': operative['quote'],
        },
        'semantic_authority': ('adjudicated' if relation['provenance_status'] == 'adjudicated'
                               else 'advisory'),
        'semantic_entailment_verified': False,
        'current_validity_verified': False,
        'shadow_only': True,
        'may_override_guard': False,
    })
    return normalized


def build_role_pack(original: list[dict[str, object]],
                    additions: list[dict[str, object]],
                    relations: list[dict[str, object]],
                    corpus_sha256: str) -> dict[str, object]:
    """Preserve originals and admit at most four one-hop additions."""
    if (not isinstance(corpus_sha256, str)
            or not re.fullmatch(r'[a-f0-9]{64}', corpus_sha256)):
        _fail('corpus_sha256')
    if (not isinstance(original, list) or not isinstance(additions, list)
            or not isinstance(relations, list) or len(original) > 20):
        _fail('source_budget')
    records: list[dict[str, object]] = []
    seen: set[str] = set()
    body_chars = 0
    for source in original:
        record = _source_record(source)
        if record is None:
            _fail('source_identity_or_body')
        source_id = record['source_id']
        if source_id in seen:
            _fail('source_identity')
        seen.add(source_id)
        body_chars += len(record['source_quote'])
        if body_chars > 100_000:
            _fail('source_budget')
        record['role'] = 'original'
        records.append(record)

    # Only the original frontier confers reachability: accepted additions never
    # become a new frontier, even when every edge declares hop=1.
    original_frontier = frozenset(seen)
    reachable: set[str] = set()
    for relation in relations:
        # Validate schema independently of whether its endpoints are admitted.
        validate_relation(relation, {})
        if relation['direction'] != 'governing_to_target' or relation['hop'] > 1:
            continue
        governing_id = relation['governing_source']
        target_id = relation['target']['source_id']
        if governing_id in original_frontier:
            reachable.add(target_id)
        if target_id in original_frontier:
            reachable.add(governing_id)

    accepted: list[str] = []
    rejected: list[dict[str, str]] = []
    for index, source in enumerate(additions):
        raw_id = source.get('chunk_id') if isinstance(source, dict) else None
        source_id = raw_id if isinstance(raw_id, str) and raw_id else f'addition-{index}'
        if source_id in seen:
            _fail('source_identity')
        if len(accepted) >= 4:
            rejected.append({'source_id': source_id, 'reason': 'addition_budget'})
            continue
        if len(records) >= 20:
            rejected.append({'source_id': source_id, 'reason': 'source_budget_full'})
            continue
        record = _source_record(source)
        if record is None:
            rejected.append({'source_id': source_id, 'reason': 'source_identity_or_body'})
            continue
        if source_id not in reachable:
            rejected.append({'source_id': source_id, 'reason': 'addition_not_one_hop'})
            continue
        if body_chars + len(record['source_quote']) > 100_000:
            rejected.append({'source_id': source_id, 'reason': 'source_character_budget'})
            continue
        seen.add(source_id)
        body_chars += len(record['source_quote'])
        record['role'] = 'added_scope_or_relation'
        records.append(record)
        accepted.append(source_id)

    sources_by_id = {record['source_id']: record for record in records}
    checked_relations = []
    relation_ids: set[str] = set()
    for relation in relations:
        checked = validate_relation(relation, sources_by_id)
        relation_id = checked['relation_id']
        if relation_id in relation_ids:
            _fail('relation_identity')
        relation_ids.add(relation_id)
        checked_relations.append(checked)

    original_ids = [record['source_id'] for record in records if record['role'] == 'original']
    structural_status = ('pass' if not rejected
                         and all(r['structural_status'] == 'pass' for r in checked_relations)
                         else 'unknown')
    return {
        'version': VERSION,
        'corpus_sha256': corpus_sha256,
        'original_ids': original_ids,
        'sources': records,
        'accepted_additions': accepted,
        'rejected_additions': rejected,
        'relations': checked_relations,
        'structural_status': structural_status,
        'missing_context': bool(rejected),
        'input_sha256': _sha({'original': original, 'additions': additions,
                              'relations': relations, 'corpus_sha256': corpus_sha256}),
        'semantic_entailment_verified': False,
        'current_validity_verified': False,
        'shadow_only': True,
        'may_override_guard': False,
    }
