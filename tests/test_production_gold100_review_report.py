from tools.eval.report_production_gold100_review import aggregate, render


def test_missing_reviews_preserve_all100_denominator():
    cases = [{'id': str(i), 'question': 'test'} for i in range(100)]
    report = aggregate(cases, {'results': [{'id': 'r1', 'ok': False, 'error_class': 'TimeoutError'}]})
    assert report['denominator'] == 100
    assert len(report['rows']) == report['missing_reviews'] == 100
    assert report['counts'] == {'pending': 100}
    assert report['gate'] == 'STOP_NOT_MET'


def test_html_escapes_xss_and_rejects_unsafe_pdf_scheme():
    attack = '<script>alert(1)</script>'
    report = aggregate([{'id': 'a', 'question': attack, 'pdf_evidence': {
        'pdf_page_url': 'javascript:alert(1)'}, 'author_provenance': attack}], {})
    page = render(report)
    assert '<script>' not in page
    assert '&lt;script&gt;' in page
    assert 'href="javascript:' not in page


def test_pass_is_only_ai_review_not_production_and_duplicates_fail():
    cases = [{'id': str(i), 'question': 'control', 'category': 'source_gap'} for i in range(100)]
    reviews = [{'id': str(i), 'verdict': 'pass', 'reasons': ['source supported'], 'missing_conditions': []} for i in range(100)]
    payload = {'results': [{'id': 'r', 'ok': True, 'response': {'reviews': reviews}}]}
    report = aggregate(cases, payload)
    assert report['counts']['AI-reviewed source-relative'] == 100
    assert not report['source_relative_ai_review_complete']  # wrong category denominator
    assert report['gate'] == 'STOP_NOT_MET'
    assert not report['human_certified'] and not report['production_sealed']
    reviews.append(reviews[0])
    report = aggregate(cases, payload)
    assert report['counts']['rejected'] == 1


def test_exact_offsets_and_pdf_errors_block_review_pass():
    case = {'id': 'a', 'question': 'q', 'expected_answer': 'a', 'source': {'text': 'abc'},
            'required_facts': [{'source_quote': 'abc', 'source_start': 1, 'source_end': 3}],
            'pdf_evidence': {'pdf_page_url': 'https://example.org/a.pdf#page=1', 'errors': ['bad_page']}}
    report = aggregate([case], {'results': [{'id': 'r', 'ok': True, 'response': {'reviews': [
        {'id': 'a', 'verdict': 'pass', 'reasons': ['source supported'], 'missing_conditions': []}]}}]})
    assert report['rows'][0]['status'] == 'rejected'
    assert 'invalid_exact_fact_offsets' in report['rows'][0]['issues']
    assert 'bad_page' in report['rows'][0]['issues']


def test_full_source_relative_preparation_can_pass_without_production_seal():
    categories = sum(([category] * 20 for category in (
        'multi_intent', 'slang_missing_details', 'procedure', 'single_fact')), [])
    categories += ['source_gap'] * 10 + ['out_of_scope'] * 10
    cases = []
    for i, category in enumerate(categories):
        case = {'id': str(i), 'question': 'q', 'category': category}
        if i < 80:
            case.update(expected_answer='abc', source={'text': 'abc'},
                        required_facts=[{'text': 'abc', 'source_quote': 'abc',
                                         'source_start': 0, 'source_end': 3}],
                        pdf_evidence={'pdf_page_url': 'https://example.org/a.pdf#page=1'})
        cases.append(case)
    payload = {'results': [{'id': 'review', 'ok': True, 'response': {'reviews': [
        {'id': case['id'], 'verdict': 'pass', 'reasons': ['source supported'], 'missing_conditions': []}
        for case in cases]}}]}
    report = aggregate(cases, payload)
    assert report['gold_preparation_gate'] == 'PASS_SOURCE_RELATIVE_AI'
    assert report['source_relative_ai_review_complete']
    assert report['p4_holdout_gate'] == 'NOT_RUN'
    assert not report['human_certified'] and not report['production_sealed']


def test_pass_without_reason_remains_pending_and_raw_verdict_is_retained():
    for review in ({'id': 'a', 'verdict': 'pass', 'reasons': [], 'missing_conditions': []},
                   {'id': 'a', 'verdict': 'pass', 'missing_conditions': []},
                   {'id': 'a', 'verdict': 'pass', 'reasons': [123], 'missing_conditions': []},
                   {'id': 'a', 'verdict': 'pass', 'reasons': ['ok']}):
        report = aggregate([{'id': 'a', 'category': 'source_gap'}], {'results': [
            {'id': 'r', 'ok': True, 'response': {'reviews': [review]}}]})
        assert report['rows'][0]['status'] == 'pending'
        assert report['rows'][0]['review']['verdict'] == 'pass'
        assert report['gold_preparation_gate'] == 'STOP_NOT_MET'
    report = aggregate([{'id': 'a', 'category': 'source_gap'}], {'results': [
        {'id': 'r', 'ok': True, 'response': {'reviews': [
            {'id': 'a', 'verdict': 'unknown', 'reasons': ['cannot establish'], 'missing_conditions': []}]}}]})
    assert report['rows'][0]['status'] == 'pending'
