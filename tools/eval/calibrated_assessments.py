"""Six offline shadow adapters. Exact provenance and semantic votes are advisory."""
from copy import deepcopy
import json

from traffic_rag.runtime import answer_completeness as coverage
from traffic_rag.runtime import proposition_review as proposition
from traffic_rag.runtime import query_intent_audit as audit
from traffic_rag.runtime.evidence_role_pack import build_role_pack
from traffic_rag.runtime.semantic_coverage import CoverageContractError
from tools.eval.calibrated_evidence_protocol import validate_case
from traffic_rag.runtime.intent_origin_correspondence import compare_native_ledgers, validate_intent_handling, LIMITATIONS

JsonObject = dict[str, object]
VERSION = 'calibrated-assessments-shadow-v1'
STAGES = ('obligations', 'independent_intents', 'partition', 'support', 'coverage', 'assembled_review')


def _json(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    except (TypeError, ValueError):
        raise CoverageContractError('assessment_json') from None


def _hash(value):
    return proposition.digest(_json(value))


def _keys(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise CoverageContractError('assessment_schema')


def _text(value, maximum=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise CoverageContractError('assessment_text')


def _partition(value, draft):
    try:
        raw = {'segments': [{k: s[k] for k in ('quote', 'kind', 'subject', 'action', 'conditions', 'quantities')} for s in value['segments']]}
    except (KeyError, TypeError):
        raise CoverageContractError('partition_schema') from None
    checked = proposition.validate_partition(raw, draft)
    if checked != value:
        raise CoverageContractError('partition_drift')
    return checked


def validate_dependencies(payload: JsonObject, partition: JsonObject, sources: JsonObject) -> JsonObject:
    """Missing assessments remain unknown; verified bindings never prove closure."""
    _keys(payload, ('groups',))
    if not isinstance(sources, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in sources.items()):
        raise CoverageContractError('dependency_sources')
    try:
        draft = ''.join(s['quote'] for s in partition['segments'])
    except (KeyError, TypeError):
        raise CoverageContractError('partition_schema') from None
    partition = _partition(partition, draft)
    ids = {s['id'] for s in partition['segments']}
    groups = payload['groups']
    if not isinstance(groups, list) or len(groups) > 32:
        raise CoverageContractError('dependency_budget')
    seen, checked = set(), []
    for row in groups:
        _keys(row, ('id', 'segment_id', 'depends_on', 'status', 'scope', 'bindings'))
        if row['id'] != f'g{len(checked)+1}' or not isinstance(row['segment_id'], str) or row['segment_id'] not in ids or row['segment_id'] in seen:
            raise CoverageContractError('dependency_identity')
        seen.add(row['segment_id'])
        deps = row['depends_on']
        if not isinstance(deps, list) or len(deps) > 32 or any(not isinstance(d, str) or d not in ids for d in deps) or len(set(deps)) != len(deps):
            raise CoverageContractError('dependency_edges')
        if not isinstance(row['status'], str) or row['status'] not in ('closed', 'unknown', 'contradicted'):
            raise CoverageContractError('dependency_status')
        _keys(row['scope'], ('actor', 'condition', 'exception', 'antecedent'))
        if any(v is not None and (not isinstance(v, str) or len(v) > 2000) for v in row['scope'].values()):
            raise CoverageContractError('dependency_scope')
        bindings = row['bindings']
        if not isinstance(bindings, list) or len(bindings) > 8:
            raise CoverageContractError('dependency_bindings')
        for b in bindings:
            _keys(b, ('chunk_id', 'source_quote'))
            if not isinstance(b['chunk_id'], str) or b['chunk_id'] not in sources or not isinstance(b['source_quote'], str) or not b['source_quote'] or b['source_quote'] not in sources[b['chunk_id']]:
                raise CoverageContractError('dependency_binding')
        normalized = deepcopy(row)
        normalized['scope'] = {k: None if v is None or not v.strip() else v
                               for k, v in row['scope'].items()}
        if row['status'] == 'closed' and (not bindings or any(v is None for v in normalized['scope'].values())):
            normalized['status'] = 'unknown'
        checked.append(normalized)
    unknown = sorted(ids - seen | {r['segment_id'] for r in checked if r['status'] != 'closed'})
    return {'version': VERSION, 'shadow_only': True, 'may_override_guard': False,
            'closure_verified': False, 'groups': checked, 'unknown_segment_ids': unknown,
            'complete_advisory': bool(checked) and not unknown}


def make_stage_input(stage: str, case: JsonObject, prior: JsonObject, role_pack: JsonObject, *, candidate_citations=None) -> JsonObject:
    if stage not in STAGES or not isinstance(prior, dict):
        raise CoverageContractError('assessment_stage')
    try:
        case = validate_case(case)
    except ValueError:
        raise CoverageContractError('assessment_case') from None
    if not isinstance(role_pack, dict):
        raise CoverageContractError('assessment_role_pack')
    # Rebuild from native data; supplied structural flags/hashes are not trusted.
    try:
        original = case['original_sources']
        original_ids = {s['chunk_id'] for s in original}
        additions = [s['native_source'] for s in role_pack['sources'] if s['chunk_id'] not in original_ids]
        relations = [{k: r[k] for k in ('relation_id', 'kind', 'direction', 'governing_source', 'governing_locator', 'target', 'operative', 'provenance_status', 'hop')} for r in role_pack['relations']]
        rebuilt = build_role_pack(original, additions, relations, role_pack['corpus_sha256'])
    except (KeyError, TypeError):
        raise CoverageContractError('assessment_role_pack') from None
    if rebuilt != role_pack:
        raise CoverageContractError('assessment_role_pack_drift')
    chunks = [s['native_source'] for s in rebuilt['sources']]
    if len(chunks) > 20:
        raise CoverageContractError('source_budget')
    question, context = case['raw_question'], case['context']
    trusted = [{'id': t['id'], 'text': t['text']} for t in context if t['role'] == 'user']
    draft, citations = case['draft'], case['actual_citations']
    if candidate_citations is not None:
        expected_candidates = citations + [cid for cid in rebuilt['accepted_additions'] if cid not in citations]
        if (stage not in ('support', 'coverage') or not isinstance(candidate_citations, list)
                or any(not isinstance(cid, str) or not cid.strip() for cid in candidate_citations)
                or candidate_citations != expected_candidates
                or len(set(candidate_citations)) != len(candidate_citations)
                or rebuilt['structural_status'] != 'pass' or rebuilt['rejected_additions']):
            raise CoverageContractError('candidate_citation_admission')
        citations = deepcopy(candidate_citations)
    if stage == 'assembled_review':
        proposal = prior.get('assembled')
        _keys(proposal, ('draft', 'actual_citations'))
        draft, citations = proposal['draft'], proposal['actual_citations']
    sources = proposition.inputs(draft, citations, chunks)
    if any(cid not in sources for cid in citations):
        raise CoverageContractError('unknown_actual_citation')
    ledger, partition, discrepancies = prior.get('obligations'), prior.get('partition'), []
    if ledger is not None:
        if coverage.validate_obligations({'obligations': ledger.get('obligations')}, question, trusted) != ledger:
            raise CoverageContractError('obligation_drift')
    if partition is not None and stage != 'assembled_review':
        partition = _partition(partition, draft)
    # No arbitrary prior metadata or judge reasons enter prompts.
    if prior.get('independent_intents') is not None:
        independent = prior['independent_intents']
        if audit.validate_intents({'intents': independent.get('intents')}, question, context) != independent:
            raise CoverageContractError('intent_ledger_drift')
        primary = prior.get('primary_intents')
        if primary is not None:
            discrepancies = audit.compare_intents(primary, independent)['discrepancies']
    unknown = []
    if stage == 'obligations':
        prompt = coverage.extraction_prompt(question, trusted)
    elif stage == 'independent_intents':
        prompt = audit.intent_prompt(question, context)
    elif stage == 'partition':
        prompt = proposition.extraction_prompt(question, draft, citations, chunks)
    else:
        if ledger is None and stage in ('coverage', 'assembled_review'):
            unknown.append('obligations')
        if partition is None and stage == 'support':
            unknown.append('partition')
        dependency_schema = {'groups': [{'id': 'g1', 'segment_id': 'p1', 'depends_on': ['p2'], 'status': 'closed|unknown|contradicted', 'scope': {'actor': 'exact scope or null', 'condition': 'all necessary conditions or null', 'exception': 'all applicable exceptions or null', 'antecedent': 'antecedent or null'}, 'bindings': [{'chunk_id': 'cited ID', 'source_quote': 'exact source substring'}]}]}
        instructions = 'Review ENTIRE draft, every actor/condition/exception/antecedent. Missing identity or scope stays unknown. Source metadata equality is provenance only. Return JSON only. '
        data = {'question': question, 'trusted_context': trusted, 'draft': draft, 'actual_citations': citations, 'sources': proposition.evidence_context(chunks, sources), 'obligations': ledger, 'discrepancies': discrepancies}
        if stage == 'support' and partition is not None:
            prompt = proposition.review_prompt(question, draft, citations, chunks, partition) + '\nWrap result as proposition_review; include dependencies in the SAME response: ' + _json(dependency_schema)
        elif stage == 'coverage' and ledger is not None:
            prompt = coverage.review_prompt(question, trusted, draft, citations, chunks, ledger)
        elif stage == 'assembled_review':
            prompt = proposition.extraction_prompt(question, draft, citations, chunks) + '\nIn SAME response review the newly partitioned ENTIRE assembled draft using proposition_review checks (id,status,bindings,reason) with supported|unsupported|contradicted|nonlegal|unmapped. '
        else:
            prompt = instructions + _json(data)
        if stage in ('coverage', 'assembled_review'):
            prompt += '\nWrap as coverage_review (legacy checks, or null when obligations unknown) and raw_query_review {"status":"complete|unknown|missing","discrepancy_ids":["every supplied discrepancy ID"]}. Independently audit ORIGINAL raw question and every discrepancy for omitted requests; positive vote is advisory. ' + _json(data)
        if stage == 'assembled_review':
            prompt += '\nFinal response keys: partition, proposition_review, dependencies, coverage_review, raw_query_review. dependencies schema: ' + _json(dependency_schema)
    result = {'version': VERSION, 'shadow_only': True, 'may_override_guard': False, 'stage': stage, 'case_id': case['id'], 'question': question, 'context': context, 'trusted_context': trusted, 'draft': draft, 'actual_citations': citations, 'chunks': chunks, 'partition': partition, 'obligations': ledger, 'discrepancies': discrepancies, 'unknown_inputs': unknown, 'structural_status': rebuilt['structural_status'], 'query_sha256': _hash({'question': question, 'context': context}), 'draft_sha256': proposition.digest(draft), 'sources_sha256': _hash(chunks), 'prompt': prompt}
    result['input_sha256'] = _hash(result)
    return deepcopy(result)


VERSION_V2 = 'calibrated-assessments-shadow-v2'
HANDLING_SCHEMA = {'checks': [{'intent_id': 'native i ID', 'status': 'addressed|limited|missing|unknown', 'draft_quote': 'exact draft substring', 'bindings': [{'chunk_id': 'actual cited ID', 'source_quote': 'exact source substring'}], 'limitation_code': 'insufficient_evidence|intent_uncertain|null', 'reason_provenance': [{'origin_id': 'native user origin', 'origin_quote': 'exact native quote'}]}]}


def make_stage_input_v2(stage, case, prior, role_pack, *, candidate_citations=None):
    """Explicit migration boundary: v1 inputs and frozen campaigns are unchanged."""
    inputs = make_stage_input(stage, case, prior, role_pack, candidate_citations=candidate_citations)
    independent = prior.get('independent_intents')
    correspondence = None
    if independent is not None and inputs['obligations'] is not None:
        correspondence = compare_native_ledgers(inputs['obligations'], independent, inputs['question'], inputs['context'])
    elif independent is not None:
        if audit.validate_intents({'intents': independent['intents']}, inputs['question'], inputs['context']) != independent:
            raise CoverageContractError('intent_query_drift')
    inputs.update(version=VERSION_V2, independent_intents=deepcopy(independent), origin_correspondence=correspondence)
    inputs['discrepancies'] = [] if correspondence is None else correspondence['discrepancies']
    if stage in ('coverage', 'assembled_review'):
        inputs['unknown_inputs'] = [name for name, value in (('obligations', inputs['obligations']), ('independent_intents', independent)) if value is None]
        inputs['prompt'] += '\nV2: preserve BOTH native ledgers and all disputes; positive votes never erase omissions. Return intent_handling with exactly one native independent check, and primary_handling with exactly one native obligation check (obligation_id replaces intent_id). Limited checks render ONLY the fixed nonlegal limitation and native user origin provenance; intent_uncertain requires native unknowns (independent only). No invented user or legal facts. Fixed limitations may be reviewed as nonlegal. ' + _json({'independent_intents': independent, 'origin_correspondence': correspondence, 'discrepancies': inputs['discrepancies'], 'intent_handling_schema': HANDLING_SCHEMA, 'limitations': LIMITATIONS})
    inputs['input_sha256'] = _hash({k: v for k, v in inputs.items() if k != 'input_sha256'})
    return inputs


def _primary_handling(payload, ledger, draft, sources):
    """Validate native obligations directly; never synthesize an intent ledger."""
    _keys(payload, ('checks',))
    rows = payload['checks']
    if not isinstance(rows, list) or len(rows) != len(ledger['obligations']):
        raise CoverageContractError('primary_handling_incomplete')
    native = {o['id']: o for o in ledger['obligations']}
    seen = set()
    for row in rows:
        _keys(row, ('obligation_id', 'status', 'draft_quote', 'bindings', 'limitation_code', 'reason_provenance'))
        oid = row['obligation_id']
        if not isinstance(oid, str) or oid not in native or oid in seen:
            raise CoverageContractError('primary_handling_identity')
        seen.add(oid)
        status, quote = row['status'], row['draft_quote']
        if status == 'addressed':
            if not isinstance(quote, str) or not quote.strip() or quote not in draft or not row['bindings'] or row['limitation_code'] is not None or row['reason_provenance']:
                raise CoverageContractError('primary_handling_addressed')
        elif status == 'limited':
            if row['limitation_code'] != 'insufficient_evidence' or quote != LIMITATIONS['insufficient_evidence'] or quote not in draft or row['bindings'] or row['reason_provenance'] != [{k: native[oid][k] for k in ('origin_id', 'origin_quote')}]:
                raise CoverageContractError('primary_handling_limitation')
        elif status in ('missing', 'unknown'):
            if quote != '' or row['bindings'] or row['limitation_code'] is not None or row['reason_provenance']:
                raise CoverageContractError('primary_handling_unresolved')
        else:
            raise CoverageContractError('primary_handling_status')
        if not isinstance(row['bindings'], list) or len(row['bindings']) > 8:
            raise CoverageContractError('primary_handling_bindings')
        seen_bindings = set()
        for binding in row['bindings']:
            _keys(binding, ('chunk_id', 'source_quote'))
            cid, sq = binding['chunk_id'], binding['source_quote']
            if not isinstance(cid, str) or cid not in sources or not isinstance(sq, str) or not sq.strip() or sq not in sources[cid] or (cid, sq) in seen_bindings:
                raise CoverageContractError('primary_handling_binding')
            seen_bindings.add((cid, sq))
    return deepcopy(payload)


def validate_stage_result_v2(stage, payload, inputs):
    extra = {'independent_intents', 'origin_correspondence'}
    if not isinstance(inputs, dict) or not extra <= set(inputs) or inputs['version'] != VERSION_V2 or inputs['input_sha256'] != _hash({k: v for k, v in inputs.items() if k != 'input_sha256'}):
        raise CoverageContractError('assessment_input_drift')
    independent, ledger = inputs['independent_intents'], inputs['obligations']
    correspondence = None
    if independent is not None and ledger is not None:
        correspondence = compare_native_ledgers(ledger, independent, inputs['question'], inputs['context'])
    elif independent is not None and audit.validate_intents({'intents': independent['intents']}, inputs['question'], inputs['context']) != independent:
        raise CoverageContractError('intent_query_drift')
    if correspondence != inputs['origin_correspondence'] or inputs['discrepancies'] != ([] if correspondence is None else correspondence['discrepancies']):
        raise CoverageContractError('origin_correspondence_drift')
    legacy_inputs = {k: deepcopy(v) for k, v in inputs.items() if k not in extra}
    legacy_inputs['version'] = VERSION
    legacy_inputs['input_sha256'] = _hash({k: v for k, v in legacy_inputs.items() if k != 'input_sha256'})
    legacy_payload = deepcopy(payload)
    if stage in ('coverage', 'assembled_review'):
        for key in ('intent_handling', 'primary_handling'):
            if key not in legacy_payload:
                raise CoverageContractError('intent_handling_missing')
            legacy_payload.pop(key)
    result = validate_stage_result(stage, legacy_payload, legacy_inputs)
    result.update(version=VERSION_V2, input_sha256=inputs['input_sha256'], independent_intents=deepcopy(independent), origin_correspondence=correspondence)
    if stage in ('coverage', 'assembled_review'):
        sources = proposition.inputs(inputs['draft'], inputs['actual_citations'], inputs['chunks'])
        cited = {cid: sources[cid] for cid in inputs['actual_citations']}
        if ledger is None or independent is None:
            raise CoverageContractError('missing_native_ledgers')
        result['intent_handling'] = validate_intent_handling(payload['intent_handling'], independent, inputs['draft'], cited)
        result['primary_handling'] = _primary_handling(payload['primary_handling'], ledger, inputs['draft'], cited)
        primary_coverage = {c['obligation_id']: c for c in result['coverage']['checks']}
        for row in result['primary_handling']['checks']:
            reviewed = primary_coverage[row['obligation_id']]
            if row['status'] == 'addressed' and (reviewed['status'] != 'addressed' or reviewed['draft_quote'] != row['draft_quote'] or [{k: b[k] for k in ('chunk_id', 'source_quote')} for b in reviewed['bindings']] != row['bindings']):
                raise CoverageContractError('primary_handling_coverage_conflict')
        checks = result['intent_handling']['checks'] + result['primary_handling']['checks']
        result['all_requests_answered'] = all(c['status'] == 'addressed' for c in checks) and result['coverage']['complete_advisory'] and result['raw_query_review']['status'] == 'complete'
        result['all_requests_handled'] = all(c['status'] in ('addressed', 'limited') for c in checks) and result['raw_query_review']['status'] == 'complete' and inputs['structural_status'] == 'pass'
    result['result_sha256'] = _hash({k: v for k, v in result.items() if k != 'result_sha256'})
    return deepcopy(result)


def validate_stage_result(stage: str, payload: JsonObject, inputs: JsonObject) -> JsonObject:
    expected = {'version', 'shadow_only', 'may_override_guard', 'stage', 'case_id', 'question', 'context', 'trusted_context', 'draft', 'actual_citations', 'chunks', 'partition', 'obligations', 'discrepancies', 'unknown_inputs', 'structural_status', 'query_sha256', 'draft_sha256', 'sources_sha256', 'prompt', 'input_sha256'}
    _keys(inputs, expected)
    if stage not in STAGES or inputs['stage'] != stage or inputs['version'] != VERSION or inputs['shadow_only'] is not True or inputs['may_override_guard'] is not False or _hash({k: v for k, v in inputs.items() if k != 'input_sha256'}) != inputs['input_sha256']:
        raise CoverageContractError('assessment_input_drift')
    if len(_json(payload)) > 100000:
        raise CoverageContractError('assessment_result_budget')
    q, draft, cited, chunks = inputs['question'], inputs['draft'], inputs['actual_citations'], inputs['chunks']
    result = {'version': VERSION, 'stage': stage, 'shadow_only': True, 'may_override_guard': False, 'formal_proof': False, 'semantic_votes_advisory': True, 'input_sha256': inputs['input_sha256'], 'query_sha256': inputs['query_sha256'], 'draft_sha256': inputs['draft_sha256'], 'sources_sha256': inputs['sources_sha256'], 'unknown_inputs': inputs['unknown_inputs']}
    if stage == 'obligations':
        result['legacy'] = coverage.validate_obligations(payload, q, inputs['trusted_context'])
    elif stage == 'independent_intents':
        result['legacy'] = audit.validate_intents(payload, q, inputs['context'])
    elif stage == 'partition':
        result['legacy'] = proposition.validate_partition(payload, draft)
    else:
        required = {'support': ('proposition_review', 'dependencies'), 'coverage': ('coverage_review', 'raw_query_review'), 'assembled_review': ('partition', 'proposition_review', 'dependencies', 'coverage_review', 'raw_query_review')}[stage]
        _keys(payload, required)
        if stage in ('support', 'assembled_review'):
            partition = proposition.validate_partition(payload['partition'], draft) if stage == 'assembled_review' else inputs['partition']
            if partition is None:
                raise CoverageContractError('missing_partition')
            result['legacy'] = proposition.validate_review(payload['proposition_review'], draft, cited, chunks, partition)
            if stage == 'assembled_review':
                result['partition'] = partition
            result['normalized_checks'] = [{**c, 'status': 'insufficient' if c['status'] in ('unsupported', 'unmapped') else c['status']} for c in result['legacy']['checks']]
            sources = proposition.inputs(draft, cited, chunks)
            result['dependencies'] = validate_dependencies(payload['dependencies'], partition, {cid: sources[cid] for cid in cited})
            result['supported_advisory'] = result['legacy']['supported_advisory'] and inputs['structural_status'] == 'pass' and result['dependencies']['complete_advisory']
        if stage in ('coverage', 'assembled_review'):
            ledger = inputs['obligations']
            if ledger is None:
                if payload['coverage_review'] is not None:
                    raise CoverageContractError('unknown_obligations')
                result['coverage'] = None
            else:
                result['coverage'] = coverage.validate_review(payload['coverage_review'], q, inputs['trusted_context'], draft, cited, chunks, ledger)
            raw = payload['raw_query_review']
            _keys(raw, ('status', 'discrepancy_ids'))
            ids = [d['id'] for d in inputs['discrepancies']]
            if raw['status'] not in ('complete', 'unknown', 'missing') or not isinstance(raw['discrepancy_ids'], list) or raw['discrepancy_ids'] != ids:
                raise CoverageContractError('raw_query_review')
            result['raw_query_review'] = deepcopy(raw)
            result['complete_advisory'] = ledger is not None and result['coverage']['complete_advisory'] and raw['status'] == 'complete' and not ids and inputs['structural_status'] == 'pass'
    result['result_sha256'] = _hash(result)
    return deepcopy(result)
