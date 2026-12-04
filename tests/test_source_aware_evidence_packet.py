import copy
import pytest
from tests.test_validity_provenance_links import fixture
from traffic_rag.runtime.source_aware_evidence_packet import select_packet


def data():
    seed, corpus = fixture()
    for i in range(30):
        corpus[f'x{i}'] = {'chunk_id': f'x{i}', 'text': 'ordinary source', 'doc_id': 'OTHER'}
    base = [{'chunk_id': 'seed'}] + [{'chunk_id': f'x{i}'} for i in range(19)]
    rank = list(reversed(base)) + [{'chunk_id': f'x{i}'} for i in range(19, 30)]
    return corpus, base, rank


def test_preserves_actual_first10_even_if_global_order_differs():
    corpus, base, rank = data()
    before = copy.deepcopy((corpus, base, rank))
    p = select_packet(base, rank, corpus, include_date_provenance=False)
    assert p['final_ids'][:10] == [r['chunk_id'] for r in base[:10]]
    assert len(p['final_ids']) == 20 and len(set(p['final_ids'])) == 20
    assert (corpus, base, rank) == before


def test_date_source_exact_role_and_total20_not_extra_hits():
    corpus, base, rank = data()
    p = select_packet(base, rank, corpus, include_date_provenance=True)
    assert p['auxiliary_ids'] == ['source'] and p['final_ids'][-1] == 'source'
    assert len(p['final_ids']) == 20
    assert p['source_roles']['source'] == 'general_date_provenance_only'
    assert not p['applicability_verified'] and not p['auxiliary_sources_are_scored_semantic_hits']
    assert p['date_provenance_links'][0]['exception_text_flagged']


def test_bad_metadata_never_refuses_or_changes_primary_prefix():
    corpus, base, rank = data()
    corpus['seed']['validity']['effective_date_verified'] = False
    p = select_packet(base, rank, corpus, include_date_provenance=True)
    assert not p['auxiliary_ids'] and p['blocked_date_edges']
    assert p['final_ids'][:10] == [r['chunk_id'] for r in base[:10]]


def test_auxiliary_does_not_duplicate_existing_protected_source():
    corpus, base, rank = data()
    base[1] = {'chunk_id': 'source'}
    rank.append({'chunk_id': 'source'})
    p = select_packet(base, rank, corpus, include_date_provenance=True)
    assert not p['auxiliary_ids'] and p['final_ids'].count('source') == 1


@pytest.mark.parametrize('mutation', ['duplicate', 'unknown', 'cap', 'lost', 'mode'])
def test_guarded_rank_inputs(mutation):
    corpus, base, rank = data()
    if mutation == 'duplicate': rank.append(rank[0])
    elif mutation == 'unknown': rank.append({'chunk_id': 'missing'})
    elif mutation == 'cap': rank = [{'chunk_id': f'u{i}'} for i in range(101)]
    elif mutation == 'lost': rank = rank[1:]
    with pytest.raises(ValueError):
        select_packet(base, rank, corpus, include_date_provenance='yes' if mutation == 'mode' else False)


def test_short_pool_stays_short_no_synthetic_fill():
    corpus, base, _ = data()
    p = select_packet(base[:1], base[:1], corpus, include_date_provenance=False)
    assert p['final_ids'] == ['seed']
