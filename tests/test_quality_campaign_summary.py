from tools.eval.summarize_quality_campaign import METRICS, compare, telemetry


def test_missing_provider_usage_is_not_zero_tokens_or_measured_cost():
    result = telemetry([{'caseId': 'a', 'status': 'completed', 'terminalMs': 123}])
    assert result['provider_usage_observed_count'] == 0
    assert result['cost_measured'] is False
    assert result['observed_uncached_token_totals'] is None
    assert result['cache_slices']['unknown'] == {'count': 1, 'p95_ms': 123}


def test_cache_slices_preserve_missing_latency():
    result = telemetry([{'runtimeDiagnostics': {'cacheHit': True}},
                        {'terminalMs': 456, 'runtimeDiagnostics': {'cacheHit': False}}])
    assert result['cache_slices']['warm']['p95_ms'] is None
    assert result['cache_slices']['cold']['p95_ms'] == 456


def test_duplicate_or_mismatched_ids_cannot_get_metric_deltas():
    summary = dict.fromkeys(METRICS, 1)
    for rows in ([{'caseId': 'a'}, {'caseId': 'a'}], [{'caseId': 'b'}]):
        result = compare(summary, summary, [{'caseId': 'a'}], rows)
        assert not result['matched_unique_cases']
        assert all(item['delta'] is None for item in result['metrics'].values())


def test_matched_cases_can_compare_even_if_order_differs():
    baseline = dict.fromkeys(METRICS, 1)
    candidate = dict.fromkeys(METRICS, 2)
    result = compare(baseline, candidate, [{'caseId': 'a'}, {'caseId': 'b'}],
                     [{'caseId': 'b'}, {'caseId': 'a'}])
    assert result['matched_unique_cases']
    assert result['metrics']['requiredFactRecall']['delta'] == 1


def test_cached_usage_is_not_counted_again_as_fresh_token_usage():
    usage = {'input_tokens': 10, 'output_tokens': 3, 'total_tokens': 14}
    result = telemetry([{'runtimeDiagnostics': {'cacheHit': True, 'providerUsage': usage}},
                        {'runtimeDiagnostics': {'cacheHit': False, 'providerUsage': usage}},
                        {'runtimeDiagnostics': {'cacheHit': False, 'providerUsage': {'total_tokens': 0}}}])
    assert result['uncached_nonzero_usage_records'] == 1
    assert result['observed_uncached_token_totals']['total_tokens'] == 14
