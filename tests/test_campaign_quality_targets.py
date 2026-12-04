from tools.eval.check_v83_quality_targets import check


def _summary():
    return {'caseCount': 90, 'hardFailureCount': 0, 'requiredFactRecall': .86,
            'citationRecall': .91, 'citationPrecision': .86,
            'successfulAnswerOrRefusalRate': 1, 'latencyP95Ms': 14000,
            'refusalCorrect': 3, 'refusalTotal': 3}


def _rows():
    return [{'caseId': str(i), 'answerable': i >= 3,
             'status': 'completed' if i >= 3 else 'refused',
             'refusal_correct': i < 3, 'hardFailures': [], 'terminalMs': 14000,
             'required_fact_recall': .86, 'citation_recall': .91,
             'citation_precision': .86} for i in range(90)]


def test_campaign_accepts_all_stated_targets():
    assert check(_summary(), _rows(), expected_ids=[str(i) for i in range(90)])['decision'] == 'PASS'


def test_legacy_looser_latency_cannot_pass_campaign():
    summary = {**_summary(), 'latencyP95Ms': 20000}
    assert 'p95_at_most_15s' in check(summary, [{}]*90)['failed_checks']


def test_small_probe_cannot_substitute_for_expanded90():
    summary = {**_summary(), 'caseCount': 3}
    assert 'complete_fixture' in check(summary, [{}]*3)['failed_checks']


def test_false_refusal_count_is_explicit():
    rows = _rows()
    for row in rows[3:6]:
        row['status'] = 'refused'
    result = check(_summary(), rows)
    assert result['false_refusals'] == 3
    assert 'false_refusal_at_most_2' in result['failed_checks']


def test_duplicate_cases_cannot_pass_even_with_good_summary():
    rows = _rows()
    rows[-1]['caseId'] = rows[-2]['caseId']
    assert 'complete_fixture' in check(_summary(), rows)['failed_checks']


def test_unrelated_case_ids_cannot_substitute_for_expected_fixture():
    assert 'complete_fixture' in check(_summary(), _rows(), expected_ids=['other']*90)['failed_checks']


def test_zero_refusals_cannot_satisfy_three_expected_refusals():
    result = check({**_summary(), 'refusalCorrect': 0, 'refusalTotal': 0},
                   [{**row, 'answerable': True, 'status': 'completed'} for row in _rows()])
    assert 'expected_refusals_correct' in result['failed_checks']
    assert 'fixture_composition' in result['failed_checks']


def test_stale_summary_cannot_hide_lower_row_metrics():
    rows = _rows()
    rows[-1]['required_fact_recall'] = 0
    assert 'summary_matches_scored_rows' in check(_summary(), rows)['failed_checks']


def test_invalid_or_missing_latency_cannot_pass():
    for value in (None, 0, -1, float('nan'), float('inf')):
        rows = _rows()
        rows[-1]['terminalMs'] = value
        assert 'complete_valid_latency_observations' in check(_summary(), rows)['failed_checks']


def test_changed_answerability_label_cannot_match_fixture():
    rows = _rows()
    labels = {row['caseId']: row['answerable'] for row in rows}
    rows[0]['answerable'], rows[5]['answerable'] = True, False
    assert 'fixture_composition' in check(_summary(), rows, expected_labels=labels)['failed_checks']


def test_advisory_gold_correction_cannot_self_promote():
    result = check({**_summary(), 'advisoryGoldCorrection': {'not_release_acceptance': True}}, _rows())
    assert 'approved_gold_not_advisory_correction' in result['failed_checks']
