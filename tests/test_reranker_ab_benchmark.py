from tools.eval.benchmark_reranker_ab import legal_unit_id, score_ranking
import math
import pytest
from argparse import Namespace
from pathlib import Path
from tools.eval import benchmark_reranker_ab as benchmark


def test_legal_unit_id_ignores_split_suffix_and_build_ordinal():
    assert legal_unit_id("LAW-TTATGTDB-2024-P1::dieu_6::khoan_3::0045") == (
        "LAW-TTATGTDB-2024::dieu_6::khoan_3"
    )


def test_score_ranking_reports_exact_and_stable_metrics():
    expected = ["TT-79-2024-BCA::dieu_6::khoan_3::0045"]
    ranked = [
        "other::dieu_1::0001",
        "TT-79-2024-BCA::dieu_6::khoan_3::9999",
    ]

    metrics = score_ranking(expected, ranked, cutoffs=(1, 2))

    assert metrics["exact_recall_at_2"] == 0.0
    assert metrics["stable_recall_at_1"] == 0.0
    assert metrics["stable_recall_at_2"] == 1.0
    assert metrics["stable_mrr_at_2"] == 0.5
    assert metrics["stable_ndcg_at_2"] > 0.0
    assert metrics["stable_all_hit_at_2"] == 1.0


def test_duplicate_stable_unit_gets_gain_once_not_inflated_ndcg():
    expected = ['TT-79-2024-BCA::dieu_6::khoan_3::0001']
    ranked = [f'TT-79-2024-BCA::dieu_6::khoan_3::{i:04}' for i in range(1, 4)]
    metrics = score_ranking(expected, ranked, cutoffs=(3,))
    assert metrics['stable_ndcg_at_3'] == 1.0
    assert metrics['stable_recall_at_3'] == metrics['stable_mrr_at_3'] == 1.0


def test_duplicate_zero_gain_preserves_later_original_rank():
    expected = ['doc::dieu_1::0001', 'doc::dieu_2::0002']
    ranked = ['doc::dieu_1::0001', 'doc::dieu_1::9999', 'doc::dieu_2::0002']
    metrics = score_ranking(expected, ranked, cutoffs=(2, 3))
    assert metrics['stable_recall_at_2'] == 0.5
    assert metrics['stable_all_hit_at_2'] == 0.0
    assert metrics['stable_ndcg_at_2'] == pytest.approx(1 / (1 + 1 / math.log2(3)))
    assert metrics['stable_ndcg_at_3'] == pytest.approx((1 + 1 / math.log2(4)) / (1 + 1 / math.log2(3)))
    assert metrics['stable_ndcg_at_3'] < 1.0
    assert metrics['stable_all_hit_at_3'] == 1.0


def test_canonical_part_suffix_duplicate_does_not_double_gain():
    expected = ['LAW-TTATGTDB-2024-P1::dieu_6::khoan_3::0001']
    ranked = ['LAW-TTATGTDB-2024-P2::dieu_6::khoan_3::8888',
              'LAW-TTATGTDB-2024-P1::dieu_6::khoan_3::0001']
    metrics = score_ranking(expected, ranked, cutoffs=(2,))
    assert metrics['stable_ndcg_at_2'] == 1.0
    assert metrics['exact_mrr_at_2'] == 0.5


def test_exact_duplicate_chunks_also_earn_gain_only_once():
    metrics = score_ranking(['a'], ['a', 'a', 'a'], cutoffs=(3,))
    assert metrics['exact_ndcg_at_3'] == metrics['stable_ndcg_at_3'] == 1.0


def test_duplicates_do_not_pull_relevant_unit_into_top_k():
    metrics = score_ranking(['b'], ['a', 'a', 'b'], cutoffs=(2, 3))
    assert metrics['stable_recall_at_2'] == metrics['stable_ndcg_at_2'] == 0.0
    assert metrics['stable_mrr_at_3'] == pytest.approx(1 / 3)


@pytest.mark.parametrize('ranked', [['a'] * 20, ['a', 'a', 'b'] * 5, ['x', 'b', 'a', 'b', 'c'] * 4])
def test_metrics_bounded_under_repeated_ranked_units(ranked):
    metrics = score_ranking(['a', 'b', 'c'], ranked, cutoffs=(1, 2, 3, 10, 20))
    assert all(0.0 <= value <= 1.0 for value in metrics.values())


class FakeRetriever:
    calls = []

    def __init__(self, config):
        self.config = config
        self.chunks_by_id = {'doc::dieu_1::0001': {'chunk_id': 'doc::dieu_1::0001',
            'doc_id': 'doc', 'text': 'Exact source body.', 'heading_chain': ['Article 1']}}

    def retrieve(self, query, *, query_date=None):
        self.calls.append((query, query_date, self.config.reranker_enabled))
        return {'retrieved_chunk_ids': ['doc::dieu_1::0001'],
                'candidate_pool_ids': ['doc::dieu_1::0001'], 'latency_ms': 1,
                'reranker': {'applied': self.config.reranker_enabled, 'fallback': None}}


def fake_args():
    return Namespace(gold=[Path('fixture.yaml')], variant='bm25_safe_router',
        chunks=Path('chunks.jsonl'), model=Path('model.onnx'), top_k=20,
        candidate_k=50, batch_size=4, threads=4, max_latency_ms=5000,
        source_packs_output=Path('sources.json'))


def test_source_packs_include_refusal_queries_but_no_gold_targets(monkeypatch):
    fixtures = [
        {'id': 'yes', 'question': 'Q1', 'answerable': True,
         'relevant_chunk_ids': ['doc::dieu_1::0001'], 'expected_answer': 'SECRET',
         'required_facts': ['SECRET'], 'as_of_date': '2026-06-24'},
        {'id': 'no', 'question': 'Q2', 'answerable': False,
         'relevant_chunk_ids': [], 'refusal_reason': 'SECRET'},
    ]
    monkeypatch.setattr(benchmark, 'load_cases', lambda paths: fixtures)
    monkeypatch.setattr(benchmark, 'RuntimeRetriever', FakeRetriever)
    monkeypatch.setattr(benchmark, '_provenance', lambda args, configs: {'test_only': True})
    FakeRetriever.calls = []
    output = benchmark.run(fake_args())
    assert output['planned_gold_cases'] == 2
    assert output['planned_answerable_with_relevant_ids'] == 1
    assert output['summary']['onnx_candidate']['cases'] == 1
    source = output['_generation_source_packs']
    assert source['planned_query_count'] == 2
    assert [c['id'] for c in source['cases']] == ['yes', 'no']
    assert source['gold_target_used_for_retrieval'] is False
    for c in source['cases']:
        assert set(c) == {'id', 'question', 'as_of_date', 'trusted_context',
                         'retrieval', 'admitted_chunks', 'source_body_sha256'}
        assert c['admitted_chunks'][0]['text'] == 'Exact source body.'
        for prohibited in ('answerable', 'expected_answer', 'relevant_chunk_ids', 'required_facts', 'SECRET'):
            assert prohibited not in str(c)
    assert FakeRetriever.calls == [('Q1', '2026-06-24', False),
                                   ('Q1', '2026-06-24', True), ('Q2', None, True)]


def test_source_pack_keeps_duplicate_ranks_and_original_chunk_records():
    retriever = FakeRetriever(benchmark.RuntimeRetrieverConfig())
    pack = benchmark._source_pack({'id': 'x', 'question': 'Q', 'expected_answer': 'SECRET'},
        {'retrieved_chunk_ids': ['doc::dieu_1::0001', 'doc::dieu_1::0001']}, retriever)
    assert pack['retrieval']['retrieved_chunk_ids'] == ['doc::dieu_1::0001'] * 2
    assert pack['admitted_chunks'] == [retriever.chunks_by_id['doc::dieu_1::0001']] * 2


def test_duplicate_gold_ids_cannot_silently_collapse_source_packs(monkeypatch):
    monkeypatch.setattr(benchmark, 'load_cases', lambda paths: [
        {'id': 'duplicate', 'question': 'Q1'}, {'id': 'duplicate', 'question': 'Q2'}])
    with pytest.raises(ValueError, match='duplicate_gold_case_ids'):
        benchmark.run(fake_args())
