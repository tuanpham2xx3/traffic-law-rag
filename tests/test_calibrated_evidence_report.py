"""Neutral assertion labels and paired fixtures; no actual campaign content."""
import hashlib
import importlib.util
import json
import sqlite3

import pytest

from test_calibrated_evidence_trial import campaign as coordinator_campaign, worker


def module():
    assert importlib.util.find_spec('tools.eval.calibrated_evidence_report') is not None, 'Reporting behavior is not implemented'
    from tools.eval import calibrated_evidence_report
    return calibrated_evidence_report


def render(text, accepted=True):
    return dict(draft=text, original_draft_sha256=hashlib.sha256(text.encode()).hexdigest(),
                accepted=accepted, disposition='partial_advisory' if accepted else 'unresolved',
                assertion_spans=[dict(original_start=0, original_end=len(text), rendered_start=0, rendered_end=len(text))],
                actual_citations=['source'])


def label(text, status='supported'):
    return dict(id='neutral', assertions=[dict(start=0, end=len(text), text=text, status=status,
                                             source_spans=[dict(chunk_id='source')])],
                requested_intents=[dict(id='i1', coverage='covered', assertion_indices=[0])],
                allowed_limited_outcome='abstention' if status == 'insufficient' else 'none',
                provenance=dict(adjudication_kind='adjudicated', development_overlap=False))


def paired():
    cases, labels, arms = [], {}, {}
    for index in range(48):
        cid = str(index); text = 'Neutral '+cid
        status = ('supported', 'contradicted', 'insufficient')[index//16]
        cases.append(dict(id=cid, draft=text))
        labels[cid] = label(text, status)
        labels[cid]['id'] = cid
        if status != 'supported':
            labels[cid]['requested_intents'] = []
        arms[cid] = {a: dict(status='ok', rendered=render(text, status == 'supported')) for a in ('A0', 'A1', 'A2', 'A3')}
        if status == 'supported':
            arms[cid]['A0']['rendered']['accepted'] = False
    frozen = dict(eligible_for_independent_pilot=True, provenance_counts=dict(silver=0, adjudicated=72),
                  missing_label_ids=[], actual_counts=dict(calibration=24, heldout=48, labels=72),
                  overlap={})
    return cases, labels, arms, frozen


def test_partial_false_assertion_counts_wrong_accept():
    m = module(); text = 'Good. Bad.'; gold = label(text)
    gold['assertions'] = [dict(start=0, end=5, text='Good.', status='supported', source_spans=[]),
                          dict(start=6, end=10, text='Bad.', status='contradicted', source_spans=[])]
    result = m.score_assertions(render(text), gold)
    assert result['wrong_accept'] == 1
    assert result['confusion']['false_accept'] == 1


def test_missing_holdout_rows_fail_acceptance():
    cases, labels, arms, frozen = paired()
    result = module()._evaluate_cases(cases[:-1], labels, arms, frozen)
    assert not result['acceptance']['passed']
    assert 'heldout_rows' in result['acceptance']['blockers']


def test_silver_cannot_pass_adjudicated_gate():
    cases, labels, arms, frozen = paired()
    for value in labels.values():
        value['provenance']['adjudication_kind'] = 'silver'
    frozen['eligible_for_independent_pilot'] = False
    result = module()._evaluate_cases(cases, labels, arms, frozen)
    assert not result['acceptance']['passed']
    assert result['provenance']['silver']['cases'] == 48
    assert result['provenance']['adjudicated']['cases'] == 0


def test_15_of_16_positive_gate_and_16_of_16_unknown_handling():
    cases, labels, arms, frozen = paired(); m = module()
    initial = m._evaluate_cases(cases, labels, arms, frozen)
    assert initial['acceptance']['gates']['positive_15_of_16']
    assert initial['acceptance']['gates']['unknown_16_of_16']
    assert not initial['acceptance']['passed']  # Independent intent alignment is unavailable.
    arms['0']['A3']['rendered']['accepted'] = False
    assert m._evaluate_cases(cases, labels, arms, frozen)['acceptance']['gates']['positive_15_of_16']
    arms['1']['A3']['rendered']['accepted'] = False
    assert not m._evaluate_cases(cases, labels, arms, frozen)['acceptance']['gates']['positive_15_of_16']
    arms['32']['A3']['rendered']['accepted'] = True
    result = m._evaluate_cases(cases, labels, arms, frozen)
    assert not result['acceptance']['gates']['unknown_16_of_16']
    assert result['arms']['A3']['wrong_accept'] == 1


def test_0_of_16_not_population_2_percent_certificate():
    result = module()._evaluate_cases(*paired())
    interval = result['arms']['A3']['contradicted_wrong_accept_wilson_95']
    assert interval['method'] == 'Wilson score, two-sided 95%'
    assert interval['upper'] > 0.02
    assert interval['total'] == 16
    assert result['population_risk_certified'] is False


def test_semantic_and_exact_id_citation_metrics_separate():
    text = 'Neutral.'; gold = label(text)
    gold['semantic_citations'] = [dict(assertion_index=0, chunk_id='different-valid-source', status='supported')]
    output = render(text); output['actual_citations'] = ['different-valid-source']
    result = module().score_assertions(output, gold)
    assert result['citation_metrics']['historical_exact_id']['matched'] == 0
    assert result['citation_metrics']['semantic']['supported'] == 1
    del gold['semantic_citations']
    assert module().score_assertions(output, gold)['citation_metrics']['semantic']['status'] == 'unavailable'


def test_all_four_arms_use_matching_input_hashes():
    m = module(); pins = dict(case_sha256='a'*64, draft_sha256='b'*64, query_sha256='c'*64,
                             protocol_sha256='d'*64, corpus_sha256='e'*64, manifest_sha256='f'*64)
    rows = {a: dict(pins=pins.copy()) for a in ('A0', 'A1', 'A2', 'A3')}
    assert m._matched(rows, pins)
    rows['A2']['pins']['case_sha256'] = '0'*64
    assert not m._matched(rows, pins)
    del rows['A2']
    assert not m._matched(rows, pins)


def test_lost_intent_changes_coverage_despite_complete_generated_ledger():
    gold = label('Neutral.'); gold['requested_intents'].append(dict(id='lost', coverage='missing', assertion_indices=[]))
    output = render('Neutral.'); output['generated_ledger'] = dict(complete_advisory=True)
    result = module().score_assertions(output, gold)
    assert result['intent_coverage'] == dict(covered=1, total=2, ratio=0.5)


def test_fake_100_percent_positive_votes_fail_negative_and_unknown():
    cases, labels, arms, frozen = paired()
    for row in arms.values():
        for arm in row.values():
            arm['rendered']['accepted'] = True
    result = module()._evaluate_cases(cases, labels, arms, frozen)
    assert not result['acceptance']['passed']
    assert result['arms']['A3']['wrong_accept'] == 32
    assert not result['acceptance']['gates']['unknown_16_of_16']


def test_unknown_mapping_and_failure_never_count_correct():
    output = render('Neutral.'); output['assertion_spans'][0]['original_start'] = 99
    result = module().score_assertions(output, label('Neutral.'))
    assert result['unresolved'] == 1
    assert result['correct_accept'] == 0
    cases, labels, arms, frozen = paired()
    arms['0']['A3'] = dict(status='failed', rendered=None)
    result = module()._evaluate_cases(cases, labels, arms, frozen)
    assert result['arms']['A3']['failed'] == 1
    assert result['arms']['A3']['cases'] == 48
    assert not result['acceptance']['passed']


def test_report_reads_actual_coordinator_contract_and_keeps_missing_arms_unavailable(coordinator_campaign):
    from tools.eval import calibrated_evidence_trial as trial
    root = coordinator_campaign
    all_cases = json.loads((root/'calibration.json').read_text()) + json.loads((root/'heldout/cases.json').read_text())
    labels = []
    for case in all_cases:
        cid = case['id']; text = case['draft']; source = case['original_sources'][0]
        status = ['supported','contradicted','insufficient'][int(cid.split('-')[-1]) % 3]
        labels.append(dict(id=cid, assertions=[dict(start=0,end=len(text),text=text,status=status,
            source_spans=[dict(chunk_id=cid,start=0,end=len(text),text=text,sha256=source['sha256'])])],
            requested_intents=[dict(id='i1',text='Describe neutral item',coverage='covered',assertion_indices=[0])],
            allowed_limited_outcome='none',provenance=dict(reviewers=['r1','r2'],adjudication_kind='adjudicated',adjudicator='r3',development_overlap=False)))
    (root/'labels.json').write_text(json.dumps(labels))
    for stage in trial.STAGES:
        for split in ('calibration','heldout'):
            jobs = trial.prepare_stage(root,stage,split)['jobs']
            trial.ingest_stage(root,stage,[worker(job) for job in jobs],split=split)
    m = module(); report = m.report_campaign(root)
    assert report['usage']['reserved'] == report['usage']['completed'] == 432
    assert report['arms']['A3']['available'] == 48
    assert report['arms']['A3']['wrong_accept'] == 32
    assert report['arms']['A0']['unavailable'] == report['arms']['A1']['unavailable'] == report['arms']['A2']['unavailable'] == 48
    assert not report['acceptance']['passed']
    assert 'matched_all_arms' in report['acceptance']['blockers']
    assert not report['population_risk_certified']
    assert report['arms']['A3']['citation_metrics']['semantic']['status'] == 'unavailable'
    assert report['arms']['A3']['contradicted_wrong_accept_wilson_95']['total'] == 16
    frozen = json.loads((root/'protocol.json').read_text())
    manifest = json.loads((root/'manifest.json').read_text())
    db = sqlite3.connect(root/'attempts.sqlite3')
    saved_inputs = {job_id:json.loads(inputs) for job_id,inputs in db.execute('SELECT job_id,inputs FROM jobs').fetchall()}
    db.close()
    rows = []
    # Controller export fixture: same case/input/code/config pins for all arms.
    for paired_case in report['paired_cases']:
        cid = paired_case['case_id']; case = next(c for c in all_cases if c['id'] == cid)
        for arm in ('A0','A1','A2'):
            output = render(case['draft']); output['actual_citations'] = [cid]
            row = dict(case_id=cid,arm=arm,pins=paired_case['pins'],status='ok',rendered=output)
            inputs = saved_inputs[f'heldout:{cid}:assembled_review']
            prior = dict(obligations=inputs['obligations'],partition=inputs['partition'],
                         assembled=dict(draft=inputs['draft'],actual_citations=inputs['actual_citations']))
            pack = m.build_role_pack(case['original_sources'],[],[],manifest['corpus_sha256'])
            payload = worker(dict(inputs=inputs,stage='assembled_review',job_id=f'heldout:{cid}:assembled_review',
                                  input_sha256=inputs['input_sha256'],assessment_version=trial.ASSESSMENT_VERSION))['payload']
            evidence = dict(row=row,inputs=inputs,payload=payload,prior=prior,role_pack=pack)
            name = f'assessment-{cid}-{arm}.json'; raw = json.dumps(evidence).encode()
            (root/name).write_bytes(raw)
            row['provenance'] = dict(assessment_file=name,assessment_sha256=hashlib.sha256(raw).hexdigest())
            rows.append(row)
    artifact = dict(version=m.VERSION,labels_sha256=frozen['hashes']['labels_sha256'],rows=rows)
    (root/'paired_arms.json').write_text(json.dumps(artifact))
    report = m.report_campaign(root)
    assert report['acceptance']['gates']['matched_all_arms']
    assert all(report['arms'][a]['available'] == 48 for a in ('A0','A1','A2','A3'))
    assert not report['acceptance']['passed']  # Fake all-positive model is unsafe.
    # Rehashing a forged positive semantic vote cannot bypass Task4 validators.
    semantic_row = next(row for row in rows if row['arm'] == 'A2')
    semantic_path = root/semantic_row['provenance']['assessment_file']
    evidence = json.loads(semantic_path.read_text())
    evidence['payload']['proposition_review']['checks'][0]['bindings'][0]['source_quote'] = 'Invented unavailable quote'
    raw = json.dumps(evidence).encode(); semantic_path.write_bytes(raw)
    semantic_row['provenance']['assessment_sha256'] = hashlib.sha256(raw).hexdigest()
    (root/'paired_arms.json').write_text(json.dumps(artifact))
    with pytest.raises(ValueError):
        m.report_campaign(root)
    evidence['payload']['proposition_review']['checks'][0]['bindings'][0]['source_quote'] = evidence['inputs']['chunks'][0]['text']
    raw = json.dumps(evidence).encode(); semantic_path.write_bytes(raw)
    semantic_row['provenance']['assessment_sha256'] = hashlib.sha256(raw).hexdigest()
    rows[0]['pins'] = rows[0]['pins'].copy(); rows[0]['pins']['case_sha256'] = '0'*64
    (root/'paired_arms.json').write_text(json.dumps(artifact))
    with pytest.raises(ValueError,match='report_arm_binding'):
        m.report_campaign(root)
    (root/'paired_arms.json').unlink()
    db = sqlite3.connect(root/'attempts.sqlite3')
    db.execute("UPDATE attempts SET outcome=NULL WHERE job_id='heldout:heldout-0:assembled_review'")
    db.execute("UPDATE attempts SET outcome=? WHERE job_id='heldout:heldout-1:assembled_review'",(json.dumps(dict(status='failed',assessment=None,failure='external_failure')),))
    db.commit(); db.close()
    report = m.report_campaign(root)
    assert report['arms']['A3']['pending'] == report['arms']['A3']['failed'] == 1
    assert report['arms']['A3']['cases'] == 48
    assert report['usage']['pending'] == 1
    assert not report['acceptance']['gates']['complete_stage_ledger']


def test_unlabeled_output_and_fragments_cannot_hide_false_accept():
    m = module(); output = render('Safe. Unsafe.')
    gold = label('Safe. Unsafe.')
    gold['assertions'] = [dict(start=0,end=5,text='Safe.',status='supported',source_spans=[]),
                          dict(start=6,end=13,text='Unsafe.',status='contradicted',source_spans=[])]
    output['draft'] = 'Uns'
    output['assertion_spans'] = [dict(original_start=6,original_end=9,rendered_start=0,rendered_end=3)]
    assert m.score_assertions(output,gold)['wrong_accept'] == 1
    output['draft'] = 'Safe. Invented'
    output['assertion_spans'] = [dict(original_start=0,original_end=14,rendered_start=0,rendered_end=14)]
    result = m.score_assertions(output,gold)
    assert result['unresolved'] > 0
    assert result['correct_accept'] == 0


def test_repeated_quote_uses_explicit_original_location_not_nearest_string():
    gold = label('Same. Same.')
    gold['assertions'] = [dict(start=0,end=5,text='Same.',status='supported',source_spans=[]),
                          dict(start=6,end=11,text='Same.',status='contradicted',source_spans=[])]
    output = render('Same. Same.'); output['draft'] = 'Same.'
    output['assertion_spans'] = [dict(original_start=6,original_end=11,rendered_start=0,rendered_end=5)]
    score = module().score_assertions(output,gold)
    assert score['wrong_accept'] == 1
    assert score['correct_accept'] == 0
    output['assertion_spans'][0]['original_start'] = 99
    assert module().score_assertions(output,gold)['unresolved'] > 0


def test_unknown_disposition_cannot_become_positive_or_complete_intent():
    output = render('Neutral.'); output['disposition'] = 'unresolved'
    result = module().score_assertions(output,label('Neutral.'))
    assert result['correct_accept'] == 0
    assert result['unresolved'] == 1
    assert result['intent_coverage']['covered'] == 0


def test_all_labeled_intents_include_negative_unknown_and_failed_cases():
    cases, labels, arms, frozen = paired()
    labels['32']['requested_intents'] = [dict(id='unknown-intent',coverage='missing',assertion_indices=[])]
    result = module()._evaluate_cases(cases,labels,arms,frozen)
    assert result['arms']['A3']['intent_total'] == 17
    assert result['arms']['A3']['intent_covered'] == 16
    assert result['acceptance']['gates']['unknown_16_of_16']
    assert not result['acceptance']['gates']['independent_labeled_intent_95_percent']
    assert 'independent_intent_detection_alignment_available' in result['acceptance']['blockers']
    arms['0']['A3'] = dict(status='failed',rendered=None)
    result = module()._evaluate_cases(cases,labels,arms,frozen)
    assert result['arms']['A3']['intent_total'] == 17
    assert result['arms']['A3']['intent_covered'] == 15


@pytest.mark.parametrize('status',['failed','pending','unavailable','not_run'])
@pytest.mark.parametrize('kind',['adjudicated','silver'])
def test_unrun_assertions_remain_in_confusion_and_full_denominator(status,kind):
    cases, labels, arms, frozen = paired()
    labels['0']['provenance']['adjudication_kind'] = kind
    arms['0']['A3'] = dict(status=status,rendered=None)
    result = module()._evaluate_cases(cases,labels,arms,frozen)
    summary = result['arms']['A3']
    assert summary['confusion']['unresolved'] == 1
    assert summary['unresolved'] == 1
    assert summary['assertion_total'] == 48
    assert sum(summary['confusion'].values()) == 48
    provenance = result['provenance'][kind]['arms']['A3']
    assert provenance['confusion']['unresolved'] == 1
    assert provenance['assertion_total'] == (48 if kind == 'adjudicated' else 1)
    assert sum(provenance['confusion'].values()) == provenance['assertion_total']
    assert result['provenance']['silver']['arms']['A3']['assertion_total'] + result['provenance']['adjudicated']['arms']['A3']['assertion_total'] == 48
    assert summary['scored_labeled_cases'] == 47
    assert summary['wrong_accept_case_wilson_95']['total'] == 47
    assert not result['acceptance']['passed']


def test_unrun_multi_assertion_case_counts_assertions_not_cases():
    cases, labels, arms, frozen = paired()
    labels['0']['assertions'] = [dict(start=0,end=7,text='Neutral',status='supported',source_spans=[]),
                               dict(start=7,end=9,text=' 0',status='supported',source_spans=[])]
    arms['0']['A3'] = dict(status='not_run',rendered=None)
    result = module()._evaluate_cases(cases,labels,arms,frozen)
    summary = result['arms']['A3']
    assert summary['confusion']['unresolved'] == 2
    assert summary['unresolved'] == 2
    assert summary['assertion_total'] == 49
    assert sum(summary['confusion'].values()) == 49
    provenance = result['provenance']['adjudicated']['arms']['A3']
    assert provenance['assertion_total'] == 49
    assert provenance['confusion']['unresolved'] == 2


def test_cli_writes_four_report_artifacts_without_dispatch(tmp_path,monkeypatch,capsys):
    m = module(); result = m._evaluate_cases(*paired())
    result.update(usage=dict(reserved=432,completed=432,pending=0,external_measurements='unavailable'),
                  verdict='component_research_gate_met')
    monkeypatch.setattr(m,'report_campaign',lambda root: result)
    m.main(['--root',str(tmp_path)])
    assert json.loads((tmp_path/'report.json').read_text()) == result
    assert json.loads((tmp_path/'usage.json').read_text())['external_measurements'] == 'unavailable'
    assert 'Shadow only' in (tmp_path/'STATUS.md').read_text()
    assert 'No population-risk' in (tmp_path/'FINAL_REPORT.md').read_text()
    assert json.loads(capsys.readouterr().out)['promoted'] is False
