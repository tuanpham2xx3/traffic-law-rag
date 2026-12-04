"""Frozen offline replay: excerpts never count as new hard-approved answers."""
from collections import Counter
from pathlib import Path

from tools.eval.proposition_shadow import read, write, sha
from tools.eval.unit_verification_trial import verifier
from traffic_rag.runtime import bounded_response_policy_v2 as legacy
from traffic_rag.runtime import source_excerpt_policy as candidate
from traffic_rag.runtime.answer_completeness import validate_obligations

ROOT = Path('reports/source-excerpt-next-v1')
NL = Path('reports/unit-verification-next-v1/language60-recovered-v1')


def payload(draft):
    return {'units': [{'obligation_id': u['obligation_id'], 'status': u['status'], 'text': u['text'],
                       'bindings': [{'chunk_id': b['chunk_id'], 'source_quote': b['source_quote']}
                                    for b in u['bindings']]} for u in draft['units']]}


def replay(c, draft, ledger):
    kw = dict(question=c['question'], trusted_context=c.get('trusted_context', []),
              chunks=c['admitted_chunks'], ledger=ledger, payload=payload(draft))
    decisions, reports = legacy.verify_units(**kw)
    before = legacy.compose_response(**kw, hard_unit_decisions=decisions)
    after = candidate.compose_response(**kw, hard_unit_decisions=decisions)
    parity = all(before[k] == after[k] for k in ('answer', 'citations', 'accepted_units', 'gap_units', 'end_session'))
    if not parity:
        raise ValueError('legacy_output_parity_failure')
    bad = [u['text'] for u in draft['units'] if u['obligation_id'] in before['gap_units']]
    # A draft may itself be an exact source quote: that text is legitimately
    # reproduced ONLY as an explicitly labelled source, never a new acceptance.
    source_quotes = {x['quote'] for x in after['source_excerpts']}
    leaked = [s for s in bad if s in after['display_answer'] and not any(s in q for q in source_quotes)
              and s not in {u['text'] for u in draft['units'] if u['obligation_id'] in before['accepted_units']}]
    return {'id': c['id'], 'legacy_parity': parity, 'before': before, 'after': after,
            'hard_reports': reports, 'blocked_prose_present_outside_exact_source': leaked}


def main():
    if ROOT.exists():
        raise ValueError('immutable_run_exists')
    cases = {c['id']: c for c in read(NL / 'canary-cases.json')}
    rows = []
    for r in read(NL / 'generated.json'):
        if not r['evaluated']:
            rows.append({'id': r['id'], 'unknown': True})
            continue
        c = cases[r['id']]
        row = replay(c, r['draft'], c['ledger'])
        for key in ('answer', 'citations', 'accepted_units', 'gap_units', 'disposition'):
            if row['before'][key] != r['response'][key]:
                raise ValueError('frozen_canary_baseline_drift')
        rows.append(row)

    contracts = Path('reports/answer-evidence-v1/candidate/contracts.json')
    ledgers_path = Path('reports/answer-evidence-v1/candidate/ledgers.json')
    drafts_path = Path('reports/answer-evidence-v1/recovery-v1/report.json')
    prior = Path('reports/unit-verification-next-v1/regression90/report.json')
    cc = {c['id']: c for c in read(contracts)}
    ledgers = read(ledgers_path)
    previous = {r['id']: r['after'] for r in read(prior)['rows']}
    unit_paths = [Path('reports/answer-evidence-v1/candidate/units.json'),
                  Path('reports/answer-evidence-v1/recovery-v1/units.json')]
    saved_units, recovered_units = (read(p) for p in unit_paths)
    if set(saved_units) & set(recovered_units):
        raise ValueError('ambiguous_unit_recovery')
    saved_units = {**saved_units, **recovered_units}
    gold_rows = []
    for r in read(drafts_path)['rows']:
        c, d = cc[r['id']], r['draft']
        _, whole = verifier(c['question'], d['answer'], d['citations'], c['admitted_chunks'])
        if whole != previous[r['id']]:
            raise ValueError('whole_guard_baseline_drift')
        unit_draft = saved_units[r['id']]
        if any(unit_draft[k] != d[k] for k in ('answer', 'citations')):
            raise ValueError('frozen_unit_draft_drift')
        row = replay(c, unit_draft, ledgers[r['id']])
        row['whole_guard_verdict'] = whole['verdict']
        gold_rows.append(row)

    controls_path = Path('reports/per-claim-evidence-v1/controls.json')
    control_rows = []
    for c in read(controls_path)['cases']:
        q = c['question']
        ledger = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'legal',
            'request': q, 'origin_id': 'question', 'origin_quote': q}]}, q, [])
        chosen = [x for x in c['admitted_chunks'] if x['chunk_id'] in c['cited_ids']]
        if len(chosen) != len(c['cited_ids']):
            raise ValueError('control_binding_missing')
        d = {'units': [{'obligation_id': 'o1', 'status': 'answered', 'text': c['draft'],
                        'bindings': [{'chunk_id': x['chunk_id'], 'source_quote': x['text']} for x in chosen]}]}
        row = replay(c, d, ledger)
        row['expected_source_relative_supported'] = c['expected_supported']
        control_rows.append(row)

    summary = {'provider_calls': 0, 'serving_changed': False, 'promoted': False,
               'oracle_evidence_canary': True, 'independent_gold': False,
               'whole_guard_passed_90': sum(r['whole_guard_verdict'] == 'passed' for r in gold_rows),
               'frozen_canary_before': dict(Counter(r['before']['disposition'] if 'before' in r else 'unknown' for r in rows)),
               'frozen_canary_display_after': dict(Counter(r['after']['disposition'] if 'after' in r else 'unknown' for r in rows)),
               'new_hard_approved_units': 0,
               'legacy_parity_90': sum(r['legacy_parity'] for r in gold_rows),
               'false_accept_negative_controls': sum(not r['expected_source_relative_supported']
                   and bool(r['after']['accepted_units']) for r in control_rows),
               'positive_controls_still_not_accepted': sum(r['expected_source_relative_supported']
                   and not r['after']['accepted_units'] for r in control_rows),
               'excerpt_is_not_full_answer': True, 'full_trial_expanded': False,
               'session_persistence_tested': False, 'pdf_resolution_tested': False}
    ROOT.mkdir(parents=True)
    write(ROOT, 'report.json', {**summary, 'canary_rows': rows, 'regression_rows': gold_rows,
                               'control_rows': control_rows})
    paths = [NL / 'canary-cases.json', NL / 'generated.json', contracts, ledgers_path, drafts_path, prior, *unit_paths,
             controls_path, Path(__file__), Path('traffic_rag/runtime/source_excerpt_policy.py'),
             Path('traffic_rag/runtime/typed_effective_dates.py'), Path('traffic_rag/runtime/typed_exam_rules.py'),
             Path('traffic_rag/runtime/bounded_response_policy_v2.py'), Path('tests/test_source_excerpt_policy.py')]
    write(ROOT, 'manifest.json', {'pins': {str(p): sha(p) for p in paths}})
    print(summary)


if __name__ == '__main__':
    main()
