import copy
import pytest

from tools.eval.next_identity_retrieval import BASE, ROUTES, command, digest, validate_sources


@pytest.mark.parametrize('route', ROUTES)
def test_only_fixed_retrieval_scope(route):
    value = command(BASE+'/incoming/identity-next-v1', route)
    assert '--threads 4' in value and '--candidate-k 50' in value
    assert 'runtime-antigravity.env' not in value and 'source ' not in value
    assert '--variant '+route in value


@pytest.mark.parametrize('root,route', [(BASE+'/app/current', ROUTES[0]),
    (BASE+'/incoming/a;echo', ROUTES[0]), (BASE+'/incoming/x', 'bad;curl')])
def test_reject_unsafe_commands(root, route):
    with pytest.raises(ValueError):
        command(root, route)


def test_digest():
    assert digest(b'abc') == 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'


def sample():
    cases = [{'id':str(i), 'question':'query'+str(i), 'answerable':i<87,
              'relevant_chunk_ids':['D::dieu_1::0001'] if i<87 else []} for i in range(90)]
    source = {'chunk_id':'D::dieu_1::0001', 'text':'body'}
    rows = [{'id':c['id'],'expected':c['relevant_chunk_ids']} for c in cases[:87]]
    payload = {'planned_gold_cases':90,'planned_answerable_with_relevant_ids':87,
               'rows':{'control':rows,'onnx_candidate':copy.deepcopy(rows)}}
    packs = {'cases':[{'id':c['id'],'question':c['question'],
        'retrieval':{'retrieved_chunk_ids':[source['chunk_id']]},
        'admitted_chunks':[copy.deepcopy(source)],
        'source_body_sha256':{source['chunk_id']:digest(b'body')}} for c in cases]}
    return payload,packs,cases,{source['chunk_id']:source}


def test_exact_source_validation():
    assert validate_sources(*sample())['source_record_occurrences_verified'] == 90


@pytest.mark.parametrize('kind', ['duplicate_rank','duplicate_source','changed_body','query_changed'])
def test_no_count_only_acceptance(kind):
    payload,packs,cases,corpus = sample()
    if kind=='duplicate_rank': payload['rows']['control'][0]=payload['rows']['control'][1]
    if kind=='duplicate_source': packs['cases'][0]=packs['cases'][1]
    if kind=='changed_body': packs['cases'][0]['admitted_chunks'][0]['text']='different'
    if kind=='query_changed': packs['cases'][0]['question']='different'
    with pytest.raises(ValueError): validate_sources(payload,packs,cases,corpus)
