"""Native ledger origin proposals and per-intent shadow handling contracts.

Only question/raw_question origin identifiers are normalized. Exact anchors
never establish semantic equivalence. Native dimensions and provenance survive.
Handling input is {checks: [{intent_id, status, draft_quote, bindings,
limitation_code, reason_provenance}]}; cited_sources maps actual cited IDs to
source body text. Reason provenance quotes native user origins, not law.
Before consuming handling, callers MUST bind the independent ledger to the
actual question and role-bearing context with compare_native_ledgers or an
equivalent trusted stage query/hash check. Handling only revalidates the
ledger's embedded inputs: internal consistency is not authentication or
semantic correctness. Callers MUST supply only actual cited source IDs and
their validated native bodies; this function cannot establish citation origin.
"""
from copy import deepcopy
from traffic_rag.runtime import answer_completeness as completeness
from traffic_rag.runtime import query_intent_audit as audit
from traffic_rag.runtime.proposition_review import digest
from traffic_rag.runtime.semantic_coverage import CoverageContractError

VERSION = 'intent-origin-correspondence-shadow-v2'
LIMITATIONS = {
    'insufficient_evidence': 'The available evidence does not establish an answer to this request.',
    'intent_uncertain': 'This request remains unresolved because its interpretation is uncertain.',
}

def _fail(code):
    raise CoverageContractError(code)

def _keys(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        _fail('intent_handling_schema')

def _shadow():
    return {'version': VERSION, 'shadow_only': True, 'may_override_guard': False,
            'semantic_votes_advisory': True, 'formal_proof': False}

def compare_native_ledgers(obligations, independent_intents, question, turns):
    """Validate native consistency against caller inputs, then group anchors.

    Caller-supplied question/turns must be the actual trusted stage inputs.
    Recomputed ledger hashes establish consistency, not authenticity or truth.
    """
    independent = audit._ledger(independent_intents)
    if independent['raw_question'] != question or independent['context'] != turns:
        _fail('intent_query_drift')
    trusted = [{'id': t['id'], 'text': t['text']} for t in turns if t['role'] == 'user']
    primary = completeness._ledger(obligations, question, trusted)
    grouped = {}
    for side, rows in (('primary', primary['obligations']), ('independent', independent['intents'])):
        for row in rows:
            cid = 'raw_question' if row['origin_id'] == 'question' else row['origin_id']
            grouped.setdefault((cid, row['origin_quote']), {'primary': [], 'independent': []})[side].append(row)
    proposals, discrepancies, left_only, right_only = [], [], [], []
    for (cid, quote), group in grouped.items():
        left, right = group['primary'], group['independent']
        lids, rids = [r['id'] for r in left], [r['id'] for r in right]
        if not left:
            reason = 'independent_only'
            right_only.extend(rids)
        elif not right:
            reason = 'primary_only'
            left_only.extend(lids)
        elif len(left) != len(right):
            reason = 'unequal_decomposition'
        elif len(left) > 1:
            reason = 'ambiguous_decomposition'
        else:
            # Different native schemas cannot verify semantic agreement, even
            # when request strings happen to be identical.
            reason = 'native_schema_semantics_unverified'
        if left and right:
            proposals.append({'primary_ids': lids, 'independent_ids': rids,
                'origin_id': cid, 'origin_quote': quote, 'status': 'disputed',
                'semantic_equivalence_verified': False})
        discrepancies.append({'id': f'd{len(discrepancies)+1}', 'reason': reason,
                              'primary_ids': lids, 'independent_ids': rids})
    return deepcopy({**_shadow(), 'obligations': primary, 'independent_intents': independent,
        'query_sha256': independent['query_sha256'], 'proposed_correspondence': proposals,
        'discrepancies': discrepancies, 'primary_only_ids': left_only,
        'independent_only_ids': right_only, 'disputed': bool(discrepancies),
        'extraction_completeness_verified': False})

def validate_intent_handling(payload, independent_intents, draft, cited_sources):
    """Validate spans against embedded ledger inputs and caller source bodies.

    Mandatory precondition: bind this ledger to the actual question/context
    using compare_native_ledgers or an equivalent trusted stage query/hash
    check. Supply only independently validated actual cited source bodies.
    Internal ledger consistency and span checks do not authenticate inputs or
    establish semantic correctness; status judgments cannot accept an answer.
    """
    ledger = audit._ledger(independent_intents)
    if not isinstance(draft, str) or not draft.strip() or len(draft) > 16000:
        _fail('intent_handling_draft')
    if (not isinstance(cited_sources, dict) or len(cited_sources) > 20
            or any(not isinstance(k, str) or not k.strip() or len(k) > 240
                   or not isinstance(v, str) or not v.strip() or len(v) > 20000
                   for k, v in cited_sources.items())):
        _fail('intent_handling_sources')
    _keys(payload, ('checks',))
    intents = {r['id']: r for r in ledger['intents']}
    rows = payload['checks']
    if not isinstance(rows, list) or len(rows) != len(intents):
        _fail('intent_handling_incomplete')
    seen, checked = set(), []
    for row in rows:
        _keys(row, ('intent_id', 'status', 'draft_quote', 'bindings', 'limitation_code', 'reason_provenance'))
        iid, status = row['intent_id'], row['status']
        if not isinstance(iid, str) or iid not in intents or iid in seen:
            _fail('intent_handling_identity')
        if not isinstance(status, str) or status not in ('addressed', 'limited', 'missing', 'unknown'):
            _fail('intent_handling_status')
        seen.add(iid)
        quote, bindings, provenance = row['draft_quote'], row['bindings'], row['reason_provenance']
        if not isinstance(quote, str) or len(quote) > 16000:
            _fail('intent_handling_span')
        if not isinstance(bindings, list) or len(bindings) > 8 or not isinstance(provenance, list) or len(provenance) > 16:
            _fail('intent_handling_budget')
        if status == 'addressed':
            if not quote.strip() or quote not in draft or not bindings or row['limitation_code'] is not None or provenance:
                _fail('intent_handling_addressed')
        elif status == 'limited':
            code = row['limitation_code']
            if not isinstance(code, str) or code not in LIMITATIONS or quote != LIMITATIONS[code] or quote not in draft or bindings or not provenance:
                _fail('intent_handling_limitation')
            native = intents[iid]
            anchors = {(native['origin_id'], native['origin_quote'])} | {(f['origin_id'], f['origin_quote']) for f in native['user_facts']}
            anchors_seen = set()
            for p in provenance:
                _keys(p, ('origin_id', 'origin_quote'))
                if not isinstance(p['origin_id'], str) or not isinstance(p['origin_quote'], str):
                    _fail('intent_handling_reason_provenance')
                anchor = (p['origin_id'], p['origin_quote'])
                if anchor not in anchors or anchor in anchors_seen:
                    _fail('intent_handling_reason_provenance')
                anchors_seen.add(anchor)
            if code == 'intent_uncertain' and not native['unknowns']:
                _fail('intent_handling_limitation')
        elif quote != '' or bindings or row['limitation_code'] is not None or provenance:
            _fail('intent_handling_unresolved')
        spans, bound = set(), []
        for binding in bindings:
            _keys(binding, ('chunk_id', 'source_quote'))
            cid, source_quote = binding['chunk_id'], binding['source_quote']
            if (not isinstance(cid, str) or cid not in cited_sources
                    or not isinstance(source_quote, str) or not source_quote.strip()
                    or len(source_quote) > 20000 or source_quote not in cited_sources[cid]
                    or (cid, source_quote) in spans):
                _fail('intent_handling_binding')
            spans.add((cid, source_quote))
            bound.append({**binding, 'source_sha256': digest(cited_sources[cid])})
        checked.append({**row, 'bindings': bound})
    return deepcopy({**_shadow(), 'query_sha256': ledger['query_sha256'],
        'draft_sha256': digest(draft), 'independent_intents': ledger,
        'handling_scope': 'listed_independent_intents_only',
        'extraction_completeness_verified': False, 'checks': checked,
        'unresolved_intent_ids': [r['intent_id'] for r in checked if r['status'] != 'addressed']})
