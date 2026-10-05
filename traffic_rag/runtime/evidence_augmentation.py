"""Pure, corpus-bound reconstruction of label-free augmentation sidecars."""
from copy import deepcopy
import hashlib
import json
import re
from traffic_rag.runtime.evidence_role_pack import build_role_pack, validate_relation
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def canonical_json(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        raise CoverageContractError('augmentation_json') from None


def canonical_digest(value):
    return hashlib.sha256(canonical_json(value).encode('utf-8')).hexdigest()


def _fail(code):
    raise CoverageContractError(code)


def validate_augmentation_sidecar(payload, *, case_id, original_sources, corpus_by_id, corpus_sha256):
    canonical_json(payload)
    fields = {'version', 'case_id', 'corpus_sha256', 'original_sources_sha256', 'addition_ids', 'relations'}
    if not isinstance(payload, dict) or set(payload) != fields:
        _fail('augmentation_schema')
    if (not isinstance(case_id, str) or not case_id.strip()
            or payload['version'] != 'evidence-augmentation-sidecar-v2'
            or payload['case_id'] != case_id
            or not isinstance(corpus_sha256, str) or not re.fullmatch('[a-f0-9]{64}', corpus_sha256)
            or payload['corpus_sha256'] != corpus_sha256
            or not isinstance(original_sources, list) or not isinstance(corpus_by_id, dict)
            or payload['original_sources_sha256'] != canonical_digest(original_sources)):
        _fail('augmentation_pin')
    ids, relations = payload['addition_ids'], payload['relations']
    if (not isinstance(ids, list) or len(ids) > 4
            or any(not isinstance(cid, str) or not cid.strip() for cid in ids)
            or len(set(ids)) != len(ids) or not isinstance(relations, list) or len(relations) > 32
            or len(original_sources) + len(ids) > 20):
        _fail('augmentation_budget_or_identity')
    originals = []
    for source in original_sources:
        if not isinstance(source, dict) or not isinstance(source.get('chunk_id'), str):
            _fail('augmentation_native_source')
        cid = source['chunk_id']
        if cid in originals or canonical_json(source) != canonical_json(corpus_by_id.get(cid)):
            _fail('augmentation_corpus_binding')
        originals.append(cid)
    if set(ids) & set(originals):
        _fail('augmentation_identity')
    additions = []
    for cid in ids:
        source = corpus_by_id.get(cid)
        if not isinstance(source, dict) or source.get('chunk_id') != cid:
            _fail('augmentation_corpus_binding')
        canonical_json(source)
        additions.append(deepcopy(source))
    source_map = {s['chunk_id']: s for s in original_sources + additions}
    seen, joined, normalized_relations = set(), set(), []
    for row in relations:
        # Guard enum containers before the legacy validator's membership tests.
        if (not isinstance(row, dict) or any(not isinstance(row.get(k), str)
                for k in ('relation_id', 'kind', 'direction', 'governing_source', 'provenance_status'))):
            _fail('augmentation_relation_schema')
        checked = validate_relation(row, source_map)
        if checked['structural_status'] != 'pass' or row['relation_id'] in seen:
            _fail('augmentation_relation_binding')
        seen.add(row['relation_id'])
        governing, target = row['governing_source'], row['target']['source_id']
        if not ({governing, target} & set(originals)):
            _fail('augmentation_frontier')
        joined.update({governing, target} & set(ids))
        normalized_relations.append({k: deepcopy(checked[k]) for k in row})
    if joined != set(ids):
        _fail('augmentation_unjoined_addition')
    original = build_role_pack(original_sources, [], [], corpus_sha256)
    # Normalize raw locator schemas so the legacy adapter can rebuild exactly,
    # including its argument hash, from the complete returned relation records.
    augmented = build_role_pack(original_sources, additions, normalized_relations, corpus_sha256)
    if (augmented['structural_status'] != 'pass' or augmented['rejected_additions']
            or augmented['accepted_additions'] != ids
            or augmented['sources'][:len(original_sources)] != original['sources']):
        _fail('augmentation_pack_reconstruction')
    return deepcopy(dict(version='validated-evidence-augmentation-v2', case_id=case_id,
        corpus_sha256=corpus_sha256, original_sources_sha256=canonical_digest(original_sources),
        sidecar_sha256=canonical_digest(payload), original_pack_sha256=canonical_digest(original),
        augmented_pack_sha256=canonical_digest(augmented), original_pack=original,
        augmented_pack=augmented, shadow_only=True, may_override_guard=False))
