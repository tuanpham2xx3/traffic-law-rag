"""Bounded extractive proposals for offline research; no serving authority."""
from copy import deepcopy
import json

from traffic_rag.runtime import proposition_review as proposition
from traffic_rag.runtime import answer_completeness as coverage_contract
from traffic_rag.runtime.query_intent_audit import intent_prompt
from traffic_rag.runtime.evidence_role_pack import build_role_pack
from traffic_rag.runtime.semantic_coverage import CoverageContractError
from tools.eval.calibrated_assessments import validate_dependencies, validate_stage_result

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
