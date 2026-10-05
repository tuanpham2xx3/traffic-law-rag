"""Bounded extractive proposals for offline research; no serving authority."""
from copy import deepcopy
import json

from traffic_rag.runtime import proposition_review as proposition
from traffic_rag.runtime import answer_completeness as coverage_contract
from traffic_rag.runtime.query_intent_audit import intent_prompt
from traffic_rag.runtime.evidence_role_pack import build_role_pack
from traffic_rag.runtime.semantic_coverage import CoverageContractError
from tools.eval.calibrated_assessments import validate_dependencies, validate_stage_result
from tools.eval.calibrated_assessments import validate_stage_result_v2, VERSION_V2 as ASSESSMENT_V2
from traffic_rag.runtime.intent_origin_correspondence import LIMITATIONS

JsonObject = dict[str, object]
VERSION = 'claim-group-policy-shadow-v1'
REFUSAL = 'No selected response is available.'
SEPARATOR = '\n\n'


def _fail():
    raise CoverageContractError('claim_policy_contract')


def _json(value):
    try:
        text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    except (TypeError, ValueError):
        _fail()
    if len(text) > 200000:
        _fail()
    return text


def _hash(value):
    return proposition.digest(_json(value))


def _keys(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        _fail()


def _seal(value):
    value.update(version=VERSION, shadow_only=True, may_override_guard=False)
    value['result_sha256'] = _hash(value)
    return deepcopy(value)


def _sealed(value, keys):
    _keys(value, set(keys) | {'version', 'shadow_only', 'may_override_guard', 'result_sha256'})
    if value['version'] != VERSION or value['shadow_only'] is not True or value['may_override_guard'] is not False or value['result_sha256'] != _hash({k: v for k, v in value.items() if k != 'result_sha256'}):
        _fail()


_BASE = {'version', 'stage', 'shadow_only', 'may_override_guard', 'formal_proof', 'semantic_votes_advisory', 'input_sha256', 'query_sha256', 'draft_sha256', 'sources_sha256', 'unknown_inputs', 'result_sha256'}


def _assessment(value, stage):
    extra = {'support': {'legacy', 'normalized_checks', 'dependencies', 'supported_advisory'}, 'coverage': {'coverage', 'raw_query_review', 'complete_advisory'}, 'assembled_review': {'legacy', 'normalized_checks', 'dependencies', 'supported_advisory', 'partition', 'coverage', 'raw_query_review', 'complete_advisory'}}[stage]
    _keys(value, _BASE | extra)
    if value['stage'] != stage or value['version'] != 'calibrated-assessments-shadow-v1' or value['shadow_only'] is not True or value['may_override_guard'] is not False or value['formal_proof'] is not False or value['semantic_votes_advisory'] is not True or value['result_sha256'] != _hash({k: v for k, v in value.items() if k != 'result_sha256'}):
        _fail()
    return value


def _partition(partition, draft):
    try:
        raw = {'segments': [{k: s[k] for k in ('quote', 'kind', 'subject', 'action', 'conditions', 'quantities')} for s in partition['segments']]}
        checked = proposition.validate_partition(raw, draft)
    except (KeyError, TypeError):
        _fail()
    if checked != partition or not 1 <= len(draft) <= 16000:
        _fail()


def _final_inputs(inputs, proposal):
    """Validate native input fields; a recomputed envelope hash is insufficient."""
    intent_prompt(inputs['question'], inputs['context'])
    trusted = [{'id': t['id'], 'text': t['text']} for t in inputs['context'] if t['role'] == 'user']
    if inputs['trusted_context'] != trusted:
        _fail()
    if inputs['query_sha256'] != _hash({'question': inputs['question'], 'context': inputs['context']}) or inputs['sources_sha256'] != _hash(inputs['chunks']) or inputs['draft_sha256'] != proposition.digest(inputs['draft']):
        _fail()
    if not isinstance(inputs['chunks'], list) or len(inputs['chunks']) > 20:
        _fail()
    sources = proposition.inputs(inputs['draft'], inputs['actual_citations'], inputs['chunks'])
    proposition.evidence_context(inputs['chunks'], sources)
    if any(cid not in sources for cid in inputs['actual_citations']):
        _fail()
    ledger = inputs['obligations']
    if ledger is not None and coverage_contract.validate_obligations({'obligations': ledger['obligations']}, inputs['question'], trusted) != ledger:
        _fail()
    if inputs['unknown_inputs'] != (['obligations'] if ledger is None else []) or inputs['structural_status'] not in ('pass', 'unknown'):
        _fail()
    if inputs['partition'] is not None and inputs['partition'] != proposal['groups']['partition']:
        _fail()
    if not isinstance(inputs['case_id'], str) or not inputs['case_id'].strip() or len(inputs['case_id']) > 240 or not isinstance(inputs['prompt'], str) or not inputs['prompt'].strip():
        _fail()
    discrepancies = inputs['discrepancies']
    if not isinstance(discrepancies, list) or len(discrepancies) > 32:
        _fail()
    for index, row in enumerate(discrepancies, 1):
        _keys(row, ('id', 'reason', 'primary_ids', 'independent_ids'))
        if row['id'] != f'd{index}' or row['reason'] not in ('independent_only', 'primary_only', 'unequal_decomposition', 'ambiguous_decomposition', 'interpretation_difference'):
            _fail()
        for key in ('primary_ids', 'independent_ids'):
            ids = row[key]
            if not isinstance(ids, list) or len(ids) > 16 or len(set(ids)) != len(ids) or any(cid not in {f'i{i}' for i in range(1, 17)} for cid in ids):
                _fail()


def _raw_checks(rows, coverage=False):
    fields = ('obligation_id', 'status', 'draft_quote', 'reason') if coverage else ('id', 'status', 'reason')
    return [{**{k: row[k] for k in fields}, 'bindings': [{k: b[k] for k in ('chunk_id', 'source_quote')} for b in row['bindings']]} for row in rows]


def _revalidate_final(result, inputs):
    payload = {
        'partition': {'segments': [{k: s[k] for k in ('quote', 'kind', 'subject', 'action', 'conditions', 'quantities')} for s in result['partition']['segments']]},
        'proposition_review': {'checks': _raw_checks(result['legacy']['checks'])},
        'dependencies': {'groups': result['dependencies']['groups']},
        'coverage_review': None if result['coverage'] is None else {'checks': _raw_checks(result['coverage']['checks'], coverage=True)},
        'raw_query_review': result['raw_query_review'],
    }
    if validate_stage_result('assembled_review', payload, inputs) != result:
        _fail()


_GROUP_KEYS = {'partition', 'selected_segment_ids', 'excluded', 'citations', 'query_sha256', 'sources_sha256', 'draft_sha256', 'assessment_sha256', 'structural_closure_only'}
_PROPOSAL_KEYS = {'groups', 'draft', 'actual_citations', 'selected_spans', 'gaps', 'assumptions', 'disposition', 'end_session', 'requires_final_review', 'promoted', 'query_sha256', 'sources_sha256', 'original_draft_sha256', 'draft_sha256', 'coverage_sha256'}


def select_groups(partition: JsonObject, assessments: JsonObject, dependencies: JsonObject, structural: JsonObject) -> JsonObject:
    """Consume Task4 support plus Task3 pack; retain only entire closed spans."""
    a = _assessment(assessments, 'support')
    try:
        draft = ''.join(s['quote'] for s in partition['segments'])
        _partition(partition, draft)
        original = [s['native_source'] for s in structural['sources'] if s['role'] == 'original']
        additions = [s['native_source'] for s in structural['sources'] if s['role'] != 'original']
        relations = [{k: r[k] for k in ('relation_id', 'kind', 'direction', 'governing_source', 'governing_locator', 'target', 'operative', 'provenance_status', 'hop')} for r in structural['relations']]
        rebuilt = build_role_pack(original, additions, relations, structural['corpus_sha256'])
        if rebuilt != structural or a['draft_sha256'] != proposition.digest(draft) or a['sources_sha256'] != _hash([s['native_source'] for s in structural['sources']]):
            _fail()
        cited = list(dict.fromkeys([b['chunk_id'] for c in a['legacy']['checks'] for b in c['bindings']] + [b['chunk_id'] for g in dependencies['groups'] for b in g['bindings']]))
        sources = {s['chunk_id']: s['source_quote'] for s in structural['sources'] if s['chunk_id'] in cited}
        checked = validate_dependencies({'groups': dependencies['groups']}, partition, sources)
        if checked != dependencies or dependencies != a['dependencies']:
            _fail()
        raw_checks = [{'id': c['id'], 'status': c['status'], 'bindings': [{k: b[k] for k in ('chunk_id', 'source_quote')} for b in c['bindings']], 'reason': c['reason']} for c in a['legacy']['checks']]
        legacy = proposition.validate_review({'checks': raw_checks}, draft, cited, [s['native_source'] for s in structural['sources']], partition)
        if legacy != a['legacy']:
            _fail()
    except (KeyError, TypeError):
        _fail()
    checks = {c['id']: c for c in legacy['checks']}
    graph = {g['segment_id']: g for g in checked['groups']}
    selected, excluded = [], []

    def closed(sid, trail):
        if sid in trail or sid not in graph or checks[sid]['status'] != 'supported':
            return False
        node = graph[sid]
        if node['status'] != 'closed':
            return False
        return all(graph.get(dep, {}).get('scope') == node['scope'] and closed(dep, trail | {sid}) for dep in node['depends_on'])

    for s in partition['segments']:
        sid = s['id']
        if structural['structural_status'] == 'pass' and not a['unknown_inputs'] and s['kind'] == 'factual' and closed(sid, set()):
            selected.append(sid)
        else:
            excluded.append({'segment_id': sid, 'reason': 'unresolved_or_blocked'})
    citations = list(dict.fromkeys(b['chunk_id'] for sid in selected for b in checks[sid]['bindings']))
    return _seal({'partition': partition, 'selected_segment_ids': selected, 'excluded': excluded, 'citations': citations, 'query_sha256': a['query_sha256'], 'sources_sha256': a['sources_sha256'], 'draft_sha256': a['draft_sha256'], 'assessment_sha256': a['result_sha256'], 'structural_closure_only': True})


def render_shadow(groups: JsonObject, draft: str, coverage: JsonObject) -> JsonObject:
    _sealed(groups, _GROUP_KEYS)
    _partition(groups['partition'], draft)
    c = _assessment(coverage, 'coverage')
    if any(c[k] != groups[k] for k in ('query_sha256', 'sources_sha256', 'draft_sha256')):
        _fail()
    spans = [deepcopy(s) for s in groups['partition']['segments'] if s['id'] in groups['selected_segment_ids']]
    assembled = SEPARATOR.join(s['quote'] for s in spans) if spans else REFUSAL
    gaps = deepcopy(groups['excluded'])
    if c['complete_advisory'] is not True:
        gaps.append({'segment_id': None, 'reason': 'query_coverage_unresolved'})
    return _seal({'groups': groups, 'draft': assembled, 'actual_citations': groups['citations'], 'selected_spans': spans, 'gaps': gaps, 'assumptions': [], 'disposition': 'partial_pending_review' if spans else 'unresolved', 'end_session': False, 'requires_final_review': True, 'promoted': False, 'query_sha256': groups['query_sha256'], 'sources_sha256': groups['sources_sha256'], 'original_draft_sha256': groups['draft_sha256'], 'draft_sha256': proposition.digest(assembled), 'coverage_sha256': c['result_sha256']})


def finalize_shadow(proposal: JsonObject, final_review: JsonObject) -> JsonObject:
    _sealed(proposal, _PROPOSAL_KEYS)
    _sealed(proposal['groups'], _GROUP_KEYS)
    spans = [s for s in proposal['groups']['partition']['segments'] if s['id'] in proposal['groups']['selected_segment_ids']]
    expected = SEPARATOR.join(s['quote'] for s in spans) if spans else REFUSAL
    if proposal['draft'] != expected or proposal['selected_spans'] != spans or proposal['actual_citations'] != proposal['groups']['citations'] or proposal['draft_sha256'] != proposition.digest(expected) or proposal['assumptions'] != [] or proposal['end_session'] is not False or proposal['promoted'] is not False or proposal['requires_final_review'] is not True:
        _fail()
    disposition, reviewed = 'technical_error', False
    try:
        # Retain the complete Task4 input so the result's input hash binds the
        # exact citation list as well as the whole rendered text and query.
        _keys(final_review, ('assessment', 'inputs'))
        inputs = final_review['inputs']
        _keys(inputs, ('version', 'shadow_only', 'may_override_guard', 'stage', 'case_id', 'question', 'context', 'trusted_context', 'draft', 'actual_citations', 'chunks', 'partition', 'obligations', 'discrepancies', 'unknown_inputs', 'structural_status', 'query_sha256', 'draft_sha256', 'sources_sha256', 'prompt', 'input_sha256'))
        if inputs['stage'] != 'assembled_review' or inputs['version'] != 'calibrated-assessments-shadow-v1' or inputs['shadow_only'] is not True or inputs['may_override_guard'] is not False or inputs['input_sha256'] != _hash({k: v for k, v in inputs.items() if k != 'input_sha256'}) or inputs['actual_citations'] != proposal['actual_citations'] or inputs['draft'] != proposal['draft']:
            _fail()
        r = _assessment(final_review['assessment'], 'assembled_review')
        if r['input_sha256'] != inputs['input_sha256'] or any(r[k] != proposal[k] or r[k] != inputs[k] for k in ('query_sha256', 'sources_sha256', 'draft_sha256')):
            _fail()
        _final_inputs(inputs, proposal)
        _revalidate_final(r, inputs)
        _partition(r['partition'], proposal['draft'])
        reviewed = True
        graph = {g['segment_id']: g for g in r['dependencies']['groups']}

        def closed(sid, trail):
            if sid in trail or sid not in graph:
                return False
            node = graph[sid]
            return node['status'] == 'closed' and all(isinstance(v, str) and v.strip() for v in node['scope'].values()) and all(graph.get(dep, {}).get('scope') == node['scope'] and closed(dep, trail | {sid}) for dep in node['depends_on'])

        checks = r['legacy']['checks']
        exact_checks = {c['id'] for c in checks} == {s['id'] for s in r['partition']['segments']}
        safe_checks = all(c['status'] in ('supported', 'nonlegal') and (c['status'] != 'supported' or bool(c['bindings'])) and all(b['chunk_id'] in proposal['actual_citations'] for b in c['bindings']) for c in checks)
        good = exact_checks and safe_checks and all(closed(c['id'], set()) for c in checks if c['status'] == 'supported') and r['supported_advisory'] is True and r['complete_advisory'] is True and not r['unknown_inputs'] and r['dependencies']['complete_advisory'] is True
        disposition = 'partial_advisory' if spans and good else 'unresolved'
    except (CoverageContractError, KeyError, TypeError, ValueError):
        pass
    return _seal({'proposal': proposal, 'disposition': disposition, 'whole_output_reviewed': reviewed, 'end_session': False, 'promoted': False, 'requires_final_review': not reviewed, 'formal_proof': False})


VERSION_V2 = 'claim-group-policy-shadow-v2'


def _seal_v2(value):
    value.update(version=VERSION_V2, shadow_only=True, may_override_guard=False)
    value['result_sha256'] = _hash(value)
    return deepcopy(value)


def _check_v2(value):
    if not isinstance(value, dict) or value.get('version') != VERSION_V2 or value.get('shadow_only') is not True or value.get('may_override_guard') is not False or value.get('result_sha256') != _hash({k: v for k, v in value.items() if k != 'result_sha256'}):
        _fail()


def select_groups_v2(partition, assessments, dependencies, structural):
    # Span selection retains the existing dependency closure and native offsets.
    if assessments.get('version') != ASSESSMENT_V2 or assessments.get('result_sha256') != _hash({k: v for k, v in assessments.items() if k != 'result_sha256'}):
        _fail()
    legacy = {k: deepcopy(v) for k, v in assessments.items() if k not in ('independent_intents', 'origin_correspondence')}
    legacy['version'] = 'calibrated-assessments-shadow-v1'
    legacy['result_sha256'] = _hash({k: v for k, v in legacy.items() if k != 'result_sha256'})
    selected = select_groups(partition, legacy, dependencies, structural)
    checks = {c['id']: c for c in assessments['legacy']['checks']}
    graph = {g['segment_id']: g for g in dependencies['groups']}
    natives = {s['chunk_id']: s['native_source'] for s in structural['sources']}
    citations, visited = [], set()

    def retain(sid, trail):
        if sid in trail or sid not in graph or checks[sid]['status'] != 'supported' or graph[sid]['status'] != 'closed':
            _fail()
        if sid in visited:
            return
        visited.add(sid)
        for binding in checks[sid]['bindings'] + graph[sid]['bindings']:
            cid, quote = binding['chunk_id'], binding['source_quote']
            if cid not in natives or not quote or quote not in natives[cid]['text']:
                _fail()
            if cid not in citations:
                citations.append(cid)
        for dep in graph[sid]['depends_on']:
            if graph.get(dep, {}).get('scope') != graph[sid]['scope']:
                _fail()
            retain(dep, trail | {sid})

    for sid in selected['selected_segment_ids']:
        retain(sid, set())
    selected['citations'] = citations
    selected['result_sha256'] = _hash({k: v for k, v in selected.items() if k != 'result_sha256'})
    return selected


def render_shadow_v2(groups, draft, coverage):
    """Append fixed limitations only; selection never rewrites source spans."""
    _sealed(groups, _GROUP_KEYS)
    _partition(groups['partition'], draft)
    if coverage.get('version') != ASSESSMENT_V2 or coverage.get('stage') != 'coverage' or coverage.get('result_sha256') != _hash({k: v for k, v in coverage.items() if k != 'result_sha256'}):
        _fail()
    if any(coverage[k] != groups[k] for k in ('query_sha256', 'sources_sha256', 'draft_sha256')):
        _fail()
    spans = [deepcopy(s) for s in groups['partition']['segments'] if s['id'] in groups['selected_segment_ids']]
    limitations = []
    proposed_limitations = []
    for scope, handling, identity in (('independent', coverage['intent_handling'], 'intent_id'), ('primary', coverage['primary_handling'], 'obligation_id')):
        for row in handling['checks']:
            if row['status'] in ('limited', 'missing'):
                code = row['limitation_code'] if row['status'] == 'limited' else 'insufficient_evidence'
                provenance = deepcopy(row['reason_provenance'])
                if row['status'] == 'missing':
                    native_rows = coverage['independent_intents']['intents'] if scope == 'independent' else coverage['origin_correspondence']['obligations']['obligations']
                    native = next(r for r in native_rows if r['id'] == row[identity])
                    provenance = [{k: native[k] for k in ('origin_id', 'origin_quote')}]
                    proposed_limitations.append(dict(scope=scope, request_id=row[identity], original_status='missing', proposed_code=code, reason_provenance=deepcopy(provenance), semantic_votes_advisory=True))
                if code not in LIMITATIONS or (row['status'] == 'limited' and row['draft_quote'] != LIMITATIONS[code]):
                    _fail()
                limitations.append(dict(scope=scope, request_id=row[identity], limitation_code=code, quote=LIMITATIONS[code], reason_provenance=provenance))
    assembled = SEPARATOR.join(s['quote'] for s in spans) if spans else REFUSAL
    for item in limitations:
        assembled += SEPARATOR
        item['start'] = len(assembled)
        assembled += item['quote']
        item['end'] = len(assembled)
    return _seal_v2(dict(groups=groups, draft=assembled, actual_citations=groups['citations'], selected_spans=spans, limitations=limitations, proposed_limitations=proposed_limitations, coverage_record=deepcopy(coverage), gaps=deepcopy(groups['excluded']), assumptions=[], disposition='partial_pending_review' if spans else 'unresolved', end_session=False, requires_final_review=True, promoted=False, query_sha256=groups['query_sha256'], sources_sha256=groups['sources_sha256'], original_draft_sha256=groups['draft_sha256'], draft_sha256=proposition.digest(assembled), coverage_sha256=coverage['result_sha256'], obligations=deepcopy(coverage['origin_correspondence']['obligations']), independent_intents=deepcopy(coverage['independent_intents']), origin_correspondence=deepcopy(coverage['origin_correspondence'])))


def finalize_shadow_v2(proposal, final_review):
    """Every rendered claim is reviewed; incomplete facts may have fixed gaps."""
    disposition, reviewed, supported, answered = 'technical_error', False, False, False
    try:
        _check_v2(proposal)
        _keys(proposal, _PROPOSAL_KEYS | {'version', 'shadow_only', 'may_override_guard', 'result_sha256', 'limitations', 'proposed_limitations', 'coverage_record', 'obligations', 'independent_intents', 'origin_correspondence'})
        _sealed(proposal['groups'], _GROUP_KEYS)
        original_draft = ''.join(s['quote'] for s in proposal['groups']['partition']['segments'])
        _partition(proposal['groups']['partition'], original_draft)
        if render_shadow_v2(proposal['groups'], original_draft, proposal['coverage_record']) != proposal:
            _fail()
        if proposal['original_draft_sha256'] != proposition.digest(original_draft):
            _fail()
        spans = [s for s in proposal['groups']['partition']['segments'] if s['id'] in proposal['groups']['selected_segment_ids']]
        if proposal['groups']['selected_segment_ids'] != [s['id'] for s in spans]:
            _fail()
        expected = SEPARATOR.join(s['quote'] for s in spans) if spans else REFUSAL
        for item in proposal['limitations']:
            _keys(item, ('scope', 'request_id', 'limitation_code', 'quote', 'reason_provenance', 'start', 'end'))
            expected += SEPARATOR
            if item['quote'] != LIMITATIONS[item['limitation_code']] or item['start'] != len(expected):
                _fail()
            expected += item['quote']
            if item['end'] != len(expected):
                _fail()
        if proposal['draft'] != expected or proposal['selected_spans'] != spans or proposal['actual_citations'] != proposal['groups']['citations'] or proposal['draft_sha256'] != proposition.digest(expected) or proposal['assumptions'] != [] or proposal['end_session'] is not False or proposal['promoted'] is not False or proposal['requires_final_review'] is not True:
            _fail()
        _keys(final_review, ('assessment', 'inputs'))
        r, inputs = final_review['assessment'], final_review['inputs']
        if inputs['draft'] != expected or inputs['actual_citations'] != proposal['actual_citations'] or any(inputs[k] != proposal[k] for k in ('obligations', 'independent_intents', 'origin_correspondence', 'query_sha256', 'sources_sha256', 'draft_sha256')):
            _fail()
        # Native primary fields, sources, role context and structural status.
        native_inputs = deepcopy(inputs)
        native_inputs['discrepancies'] = []
        native_inputs['unknown_inputs'] = []
        _final_inputs(native_inputs, proposal)
        payload = {'partition': {'segments': [{k: s[k] for k in ('quote', 'kind', 'subject', 'action', 'conditions', 'quantities')} for s in r['partition']['segments']]}, 'proposition_review': {'checks': _raw_checks(r['legacy']['checks'])}, 'dependencies': {'groups': r['dependencies']['groups']}, 'coverage_review': {'checks': _raw_checks(r['coverage']['checks'], coverage=True)}, 'raw_query_review': r['raw_query_review'], 'intent_handling': {'checks': [{**c, 'bindings': [{k: b[k] for k in ('chunk_id', 'source_quote')} for b in c['bindings']]} for c in r['intent_handling']['checks']]}, 'primary_handling': r['primary_handling']}
        if validate_stage_result_v2('assembled_review', payload, inputs) != r:
            _fail()
        # Bind each rendered limitation occurrence to final per-request handling.
        for item in proposal['limitations']:
            key, rows = ('intent_id', r['intent_handling']['checks']) if item['scope'] == 'independent' else ('obligation_id', r['primary_handling']['checks'])
            matching = [c for c in rows if c[key] == item['request_id']]
            if len(matching) != 1 or matching[0]['status'] != 'limited' or any(matching[0][k] != item[k] for k in ('limitation_code', 'reason_provenance')):
                _fail()
            containing = [s for s in r['partition']['segments'] if s['start'] <= item['start'] and s['end'] >= item['end']]
            if len(containing) != 1 or containing[0]['kind'] != 'nonlegal':
                _fail()
        limited = {(scope, c[key]) for scope, rows, key in (('independent', r['intent_handling']['checks'], 'intent_id'), ('primary', r['primary_handling']['checks'], 'obligation_id')) for c in rows if c['status'] == 'limited'}
        if limited != {(i['scope'], i['request_id']) for i in proposal['limitations']}:
            _fail()
        segment_checks = {c['id']: c for c in r['legacy']['checks']}
        for segment in r['partition']['segments']:
            if segment_checks[segment['id']]['status'] == 'nonlegal' and segment['quote'].strip() and segment['quote'].strip() not in LIMITATIONS.values():
                _fail()
        for row in r['intent_handling']['checks'] + r['primary_handling']['checks']:
            if row['status'] == 'addressed':
                supported_spans = [s for s in r['partition']['segments'] if row['draft_quote'] in s['quote'] and segment_checks[s['id']]['status'] == 'supported']
                if not supported_spans or not any(all(any(b['chunk_id'] == rb['chunk_id'] and b['source_quote'] == rb['source_quote'] for rb in segment_checks[s['id']]['bindings']) for b in row['bindings']) for s in supported_spans):
                    _fail()
        reviewed = True
        graph = {g['segment_id']: g for g in r['dependencies']['groups']}
        def closed(sid, trail):
            node = graph.get(sid)
            return sid not in trail and node is not None and node['status'] == 'closed' and all(isinstance(v, str) and v.strip() for v in node['scope'].values()) and all(graph.get(dep, {}).get('scope') == node['scope'] and closed(dep, trail | {sid}) for dep in node['depends_on'])
        supported = inputs['structural_status'] == 'pass' and r['legacy']['supported_advisory'] is True and all(c['status'] in ('supported', 'nonlegal') and (c['status'] != 'supported' or closed(c['id'], set())) for c in r['legacy']['checks'])
        answered = r['all_requests_answered']
        disposition = 'partial_advisory' if spans and supported and r['all_requests_handled'] and not r['unknown_inputs'] else 'unresolved'
    except (CoverageContractError, KeyError, TypeError, ValueError):
        pass
    return _seal_v2(dict(proposal=proposal, disposition=disposition, whole_output_reviewed=reviewed, all_rendered_claims_supported=supported, all_requests_answered=answered, end_session=False, promoted=False, requires_final_review=not reviewed, formal_proof=False, semantic_votes_advisory=True))
