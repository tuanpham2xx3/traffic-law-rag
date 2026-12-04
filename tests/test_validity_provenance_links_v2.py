import pytest
from tests.test_validity_provenance_links import fixture
from traffic_rag.runtime.validity_provenance_links_v2 import resolve_date_provenance_v2


def test_same_valid_provenance_not_applicability():
    seed, corpus = fixture()
    assert not resolve_date_provenance_v2(seed, corpus)[0]['applicability_verified']


@pytest.mark.parametrize('mutation', ['quote', 'resolution', 'title', 'domain', 'credentials'])
def test_reviewer_findings_are_fail_closed(mutation):
    seed, corpus = fixture()
    if mutation == 'quote': corpus['source']['text'] = '‘' + corpus['source']['text'] + '’'
    elif mutation == 'resolution': seed['doc_id'] = 'NQ-X-P1'; corpus['source']['doc_id'] = 'NQ-X-P2'
    elif mutation == 'title': corpus['source']['title'] = 'Nghị quyết về Luật...'
    elif mutation == 'domain': seed['validity']['official_source_refs'] = ['https://chinhphu.vn.example.com/date']
    elif mutation == 'credentials': seed['validity']['official_source_refs'] = ['https://user:secret@vanban.chinhphu.vn/date']
    with pytest.raises(ValueError): resolve_date_provenance_v2(seed, corpus)
