"""Pure AI-only Q/A intake, with no label authoring or provider dispatch.

``adapt_ai_candidates(calibration_jsonl, heldout_jsonl, corpus_jsonl)`` takes
UTF-8 bytes and returns validated cases, sidecars, a projected corpus as bytes,
and an explicit blocker report. Persist ``corpus_jsonl`` from the result if
freezing these cases: its SHA differs from the input corpus SHA. The projection
first follows trial_v2's page/UTF-8 body normalization, then removes fields not
accepted by validate_case; sidecars bind to those exact projected rows.

Expected facts become an AI draft only. Citation containment does not prove
entailment, coverage, or legal correctness. No supported or negative labels are
inferred, and 24/48 bound drafts alone never make a balanced campaign ready.
Blockers concern these new Q/A candidates, not other archived campaigns.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json

from tools.eval.calibrated_evidence_protocol import STATUSES, validate_case
from traffic_rag.runtime.evidence_augmentation import canonical_digest, canonical_json
from traffic_rag.runtime.evidence_role_pack import build_role_pack
from traffic_rag.runtime.semantic_coverage import CoverageContractError


SOURCE_FIELDS = ('chunk_id', 'doc_id', 'official_symbol', 'text', 'heading_chain',
                 'article_path', 'source_pages', 'source_pdf', 'sha256')
AI_STATUSES = ('draft_ai_generated', 'secondary_ai_not_independent')
CANDIDATE_FIELDS = {'case_id', 'query', 'required_intents', 'expected_facts', 'citations',
                    'source_chunk_id', 'source_doc_id', 'source_hash', 'case_type',
                    'status', 'provenance', 'independent_adjudication',
                    'review_decision', 'review_issues', 'review_reason'}


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('duplicate JSON key')
        value[key] = item
    return value


def _rows(raw: bytes, where: str):
    if not isinstance(raw, bytes):
        raise ValueError(f'{where}: expected UTF-8 bytes')
    try:
        lines = raw.decode('utf-8').splitlines()
    except UnicodeError as exc:
        raise ValueError(f'{where}: invalid UTF-8') from exc
    result = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line, object_pairs_hook=_pairs,
                               parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
        except ValueError as exc:
            raise ValueError(f'{where} line {number}: {exc}') from exc
        if not isinstance(value, dict):
            raise ValueError(f'{where} line {number}: expected object')
        result.append((number, value))
    return result


def _corpus(raw: bytes):
    sources = {}
    for number, row in _rows(raw, 'corpus'):
        cid = row.get('chunk_id')
        if not isinstance(cid, str) or not cid.strip() or cid in sources:
            raise ValueError(f'corpus line {number}: invalid or duplicate source identity')
        if not isinstance(row.get('text'), str) or not row['text'].strip():
            raise ValueError(f'corpus line {number}: invalid source text')
        # This is the current trial_v2 loader projection before schema narrowing.
        if 'source_pages' not in row:
            start, end = row.get('page_start'), row.get('page_end')
            if type(start) is not int or type(end) is not int or not 1 <= start <= end or end - start > 10000:
                raise ValueError(f'corpus line {number}: invalid source locator')
            row = {key: value for key, value in row.items() if key not in ('page_start', 'page_end')}
            row.update(source_pages=list(range(start, end + 1)), source_pdf=None,
                       sha256=_sha(row['text'].encode('utf-8')))
        if row.get('sha256') != _sha(row['text'].encode('utf-8')):
            raise ValueError(f'corpus line {number}: source SHA256 mismatch')
        if not set(SOURCE_FIELDS) <= row.keys():
            raise ValueError(f'corpus line {number}: missing native source fields')
        source = {key: deepcopy(row[key]) for key in SOURCE_FIELDS}
        try:
            # Validate every row, including unused sources, before freezing the
            # projected corpus. This wrapper adds no labels or semantic claims.
            validate_case(dict(id='source-schema-check', split='calibration',
                family='corpus', template_group='corpus', raw_question='Source schema check',
                context=[], draft='Source schema check', actual_citations=[cid],
                original_sources=[source]))
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(f'corpus line {number}: invalid projected source: {exc}') from exc
        sources[cid] = source
    if not sources:
        raise ValueError('corpus: empty source inventory')
    projected = ''.join(canonical_json(sources[cid]) + '\n' for cid in sorted(sources)).encode('utf-8')
    return sources, projected


def _nonempty_texts(value, maximum):
    return (isinstance(value, list) and 1 <= len(value) <= maximum
            and all(isinstance(item, str) and item.strip() for item in value))


def _case_identifier(value):
    """Return a bounded protocol identifier or None; never echo arbitrary JSON."""
    if (isinstance(value, str) and 0 < len(value) <= 256 and value == value.strip()
            and all(ord(character) >= 32 for character in value)):
        return value
    return None


def _adapt(row, split, sources):
    def reject(reason):
        raise ValueError(reason)

    if (row.get('status') == 'generation_failed' or row.get('case_type') == 'generation_failed'
            or 'generation_error' in row or ('error' in row and 'query' not in row)):
        reject('generation_failed')
    if row.keys() - CANDIDATE_FIELDS:
        reject('unsupported_candidate_fields')
    if (row.get('status') not in AI_STATUSES or not isinstance(row.get('provenance'), str)
            or not row['provenance'].strip()):
        reject('ai_provenance_required')
    if row.get('independent_adjudication', False) is not False:
        reject('independent_claim_forbidden')
    if not _nonempty_texts(row.get('expected_facts'), 32):
        reject('invalid_expected_facts')
    if not _nonempty_texts(row.get('required_intents'), 16):
        reject('invalid_required_intents')
    cid = row.get('source_chunk_id')
    if not isinstance(cid, str) or cid not in sources:
        reject('unknown_source')
    source = sources[cid]
    if row.get('source_doc_id') != source['doc_id']:
        reject('source_doc_mismatch')
    if row.get('source_hash') != source['sha256']:
        reject('source_hash_mismatch')
    citations = row.get('citations')
    if not isinstance(citations, list) or not 1 <= len(citations) <= 20:
        reject('invalid_citations')
    bindings = []
    for citation in citations:
        if not isinstance(citation, dict) or set(citation) != {'chunk_id', 'quote'}:
            reject('invalid_citations')
        if citation['chunk_id'] != cid:
            reject('unbound_citation_source')
        quote = citation['quote']
        if not isinstance(quote, str) or not quote.strip() or quote not in source['text']:
            reject('citation_quote_mismatch')
        start = source['text'].index(quote)
        bindings.append(dict(chunk_id=cid, start=start, end=start + len(quote), text=quote,
                             sha256=_sha(quote.encode('utf-8'))))
    case = dict(id=row.get('case_id'), split=split, family=source['doc_id'],
                template_group=row.get('case_type'), raw_question=row.get('query'), context=[],
                draft='\n'.join(row['expected_facts']), actual_citations=[cid],
                original_sources=[deepcopy(source)])
    try:
        case = validate_case(case)
    except (ValueError, TypeError, KeyError):
        reject('invalid_case')
    try:
        build_role_pack(case['original_sources'], [], [], '0' * 64)
    except CoverageContractError:
        reject('source_pack_unusable')
    provenance = dict(ai_only=True, formal=False, shadow_only=True,
                      independent_adjudication=False, entailment_verified=False,
                      source_provenance=row['provenance'], source_status=row['status'],
                      candidate_sha256=canonical_digest(row),
                      requested_intents=deepcopy(row['required_intents']),
                      citation_bindings=bindings)
    return case, provenance


def adapt_ai_candidates(calibration_jsonl: bytes, heldout_jsonl: bytes,
                        corpus_jsonl: bytes) -> dict:
    """Adapt strictly bound AI drafts; return blockers without manufacturing labels.

    Malformed JSON/corpus is fatal. Unsafe candidate rows are rejected with their
    original split, line, and identity, so provider failures stay in denominators.
    Inputs are never changed. No files, ledgers, network, or credentials are read.
    """
    sources, projected = _corpus(corpus_jsonl)
    corpus_pin = _sha(projected)
    cases = {'calibration': [], 'heldout': []}
    sidecars = {'calibration': {}, 'heldout': {}}
    provenance, rejections, seen, input_counts = {}, [], set(), {}
    for split, raw in (('calibration', calibration_jsonl), ('heldout', heldout_jsonl)):
        rows = _rows(raw, split)
        input_counts[split] = len(rows)
        for line, row in rows:
            case_id = _case_identifier(row.get('case_id'))
            try:
                if case_id is None:
                    raise ValueError('invalid_case_id')
                if case_id in seen:
                    raise ValueError('duplicate_case_id')
                seen.add(case_id)
                case, evidence = _adapt(row, split, sources)
            except ValueError as exc:
                rejections.append(dict(split=split, line=line, case_id=case_id, reason=str(exc)))
                continue
            cases[split].append(case)
            provenance[case_id] = evidence
            sidecars[split][case_id] = dict(version='evidence-augmentation-sidecar-v2',
                case_id=case_id, corpus_sha256=corpus_pin,
                original_sources_sha256=canonical_digest(case['original_sources']),
                addition_ids=[], relations=[])
    def values(split, field):
        return {source[field] for case in cases[split] for source in case['original_sources']}
    overlap = dict(cross_split_document_ids=sorted(values('calibration', 'doc_id') & values('heldout', 'doc_id')),
                   cross_split_chunk_ids=sorted(values('calibration', 'chunk_id') & values('heldout', 'chunk_id')),
                   cross_split_source_sha256=sorted(values('calibration', 'sha256') & values('heldout', 'sha256')))
    for field in ('family', 'template_group', 'raw_question', 'draft'):
        overlap['cross_split_' + field + '_pairs'] = [[left['id'], right['id']]
            for left in cases['calibration'] for right in cases['heldout'] if left[field] == right[field]]
    actual = dict(calibration=len(cases['calibration']), heldout=len(cases['heldout']), labels=0)
    blockers = ['evidence_policy_labels_missing', 'negative_strata_not_authored']
    if actual['calibration'] != 24 or actual['heldout'] != 48:
        blockers.append('case_count_mismatch')
    if rejections:
        blockers.append('candidate_rows_rejected')
    if any(overlap.values()):
        blockers.append('cross_split_overlap')
    return dict(version='calibrated-ai-campaign-intake-v2', ai_only=True, formal=False,
                shadow_only=True, may_override_guard=False, promoted=False,
                eligible_for_independent_pilot=False, human_expert_certified=False,
                dispatch_eligible=False, balanced_campaign_ready=False,
                blocker_scope='new_qa_candidates_only', cases=cases, labels=[], sidecars=sidecars,
                corpus_jsonl=projected, corpus_sha256=corpus_pin,
                input_corpus_sha256=_sha(corpus_jsonl),
                input_sha256={'calibration': _sha(calibration_jsonl), 'heldout': _sha(heldout_jsonl)},
                provenance=provenance, input_counts=input_counts, actual_counts=actual,
                expected_counts=dict(calibration=24, heldout=48, labels=72),
                strata={split: {status: 0 for status in STATUSES} for split in cases},
                required_strata={split: {status: count for status in STATUSES}
                                 for split, count in (('calibration', 8), ('heldout', 16))},
                overlap=overlap, rejections=rejections, blockers=blockers)
