import importlib.util
from copy import deepcopy
import pytest
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def prepared(empty=False):
    from tests.test_calibrated_evidence_assessments import partitioned
    from traffic_rag.runtime.evidence_augmentation import canonical_digest, validate_augmentation_sidecar
    from tools.eval import paired_evidence_assessments as paired
    _, case, _, partition = partitioned()
    added = deepcopy(case['original_sources'][0]); added['chunk_id'] = 'source-b'
    corpus = {s['chunk_id']: s for s in case['original_sources'] + [added]}
    relation = dict(relation_id='r1', kind='references', direction='governing_to_target', governing_source='s1', governing_locator={'article': '1'}, target={'source_id': 'source-b', 'locator': {'article': '1'}}, operative={'source_id': 's1', 'quote': 'Actor'}, provenance_status='candidate', hop=1)
    raw = dict(version='evidence-augmentation-sidecar-v2', case_id=case['id'], corpus_sha256='a'*64, original_sources_sha256=canonical_digest(case['original_sources']), addition_ids=[] if empty else ['source-b'], relations=[] if empty else [relation])
    prior = {'partition': partition}
    ctx = paired.PairedReconstructionContext(case, prior, raw, corpus, 'a'*64)
    aug = validate_augmentation_sidecar(raw, case_id=case['id'], original_sources=case['original_sources'], corpus_by_id=corpus, corpus_sha256='a'*64)
    inp = paired.make_paired_stage_input_v2('support', case, prior, aug, trusted_context=ctx)
    def branch(cid):
        return {'proposition_review': {'checks': [{'id': 'p1', 'status': 'supported', 'bindings': [{'chunk_id': cid, 'source_quote': 'Actor may act'}], 'reason': 'advisory'}]}, 'dependencies': {'groups': []}}
    payload = {name: {'pack_sha256': inp[name+'_pack_sha256'], 'payload': branch('s1' if name == 'original' or empty else 'source-b')} for name in ('original', 'augmented')}
    return paired, ctx, aug, inp, payload


def test_paired_adapter_available():
    assert importlib.util.find_spec('tools.eval.paired_evidence_assessments'), 'corpus-bound paired assessment adapter missing'


def test_candidate_admission_and_isolated_review():
    m, ctx, _, inp, payload = prepared()
    before = deepcopy(ctx.case)
    assert inp['citation_delta'] == ['source-b']
    assert inp['branches']['original']['actual_citations'] == ['s1']
    assert inp['branches']['augmented']['actual_citations'] == ['s1', 'source-b']
    assert inp['branches']['original']['partition'] == inp['branches']['augmented']['partition']
    result = m.validate_paired_stage_result_v2('support', payload, inp, trusted_context=ctx)
    assert ctx.case == before
    assert result['branches']['augmented']['assessment']['supported_advisory'] is False
    assert 'actual_citations' not in result
    assert result == m.validate_paired_stage_result_v2('support', payload, inp, trusted_context=ctx)


@pytest.mark.parametrize('change', ['delta', 'pack', 'prompt', 'ledger', 'partition', 'hash', 'extra'])
def test_rehashed_inputs_still_require_external_reconstruction(change):
    from traffic_rag.runtime.evidence_augmentation import canonical_digest
    m, ctx, _, inp, payload = prepared()
    if change == 'delta': inp['citation_delta'] = ['foreign']
    if change == 'pack': inp['packs']['augmented']['sources'][1]['native_source']['text'] = 'forged'
    if change == 'prompt': inp['prompt'] += ' changed'
    if change == 'ledger': inp['branches']['original']['obligations'] = {}
    if change == 'partition': inp['branches']['original']['partition'] = {}
    if change == 'hash': inp['original_pack_sha256'] = 'b'*64
    if change == 'extra': inp['labels'] = []
    inp['input_sha256'] = canonical_digest({k: v for k, v in inp.items() if k != 'input_sha256'})
    with pytest.raises(CoverageContractError): m.validate_paired_stage_result_v2('support', payload, inp, trusted_context=ctx)


@pytest.mark.parametrize('change', ['missing', 'extra', 'swap_hash', 'swap_payload', 'malformed', 'status_container', 'nan', 'budget'])
def test_atomic_failure(change):
    m, ctx, _, inp, payload = prepared()
    if change == 'missing': del payload['augmented']
    if change == 'extra': payload['third'] = {}
    if change == 'swap_hash': payload['original']['pack_sha256'] = inp['augmented_pack_sha256']
    if change == 'swap_payload': payload['original']['payload'] = payload['augmented']['payload']
    if change == 'malformed': payload['augmented']['payload'] = {}
    if change == 'status_container': payload['augmented']['payload']['proposition_review']['checks'][0]['status'] = []
    if change == 'nan': payload['augmented']['payload'] = float('nan')
    if change == 'budget': payload['augmented']['payload'] = 'x' * m.MAX_PAIRED_OUTPUT_CHARACTERS
    with pytest.raises(CoverageContractError): m.validate_paired_stage_result_v2('support', payload, inp, trusted_context=ctx)


def test_empty_equal_pack_requires_both_named_branches():
    m, ctx, _, inp, payload = prepared(empty=True)
    assert inp['original_pack_sha256'] == inp['augmented_pack_sha256']
    assert inp['citation_delta'] == []
    assert set(m.validate_paired_stage_result_v2('support', payload, inp, trusted_context=ctx)['branches']) == {'original', 'augmented'}


def test_complete_result_revalidation():
    m, ctx, _, inp, payload = prepared()
    result = m.validate_paired_stage_result_v2('support', payload, inp, trusted_context=ctx)
    result['branches']['augmented']['assessment']['supported_advisory'] = True
    with pytest.raises(CoverageContractError): m.revalidate_paired_stage_result_v2('support', result, payload, inp, trusted_context=ctx)


@pytest.mark.parametrize('stage, citations', [('partition',['s1','source-b']), ('assembled_review',['s1','source-b']), ('support',['source-b','s1']), ('support',['s1','foreign']), ('coverage',['s1']), ('support',[[]])])
def test_candidate_override_is_bounded(stage, citations):
    from tools.eval.calibrated_assessments import make_stage_input_v2
    _, ctx, aug, _, _ = prepared()
    with pytest.raises(CoverageContractError): make_stage_input_v2(stage, ctx.case, ctx.prior, aug['augmented_pack'], candidate_citations=citations)


@pytest.mark.parametrize('limited', [False, True])
def test_coverage_preserves_both_ledgers_and_independent_only_requests(limited):
    from traffic_rag.runtime.answer_completeness import validate_obligations
    from traffic_rag.runtime.query_intent_audit import validate_intents
    m, ctx, aug, _, _ = prepared()
    case = deepcopy(ctx.case); case['raw_question'] = 'Compare bicycle and scooter.'
    if limited:
        from traffic_rag.runtime.intent_origin_correspondence import LIMITATIONS
        case['draft'] = LIMITATIONS['insufficient_evidence']
    primary = validate_obligations({'obligations': [dict(id='o1', kind='legal', request='bicycle', origin_id='question', origin_quote='bicycle')]}, case['raw_question'], [])
    def native(iid, quote):
        return dict(id=iid, request=quote, origin_id='raw_question', origin_quote=quote, interpretations={k: dict(value=None,basis='unknown',origin_id=None,origin_quote=None) for k in ('actor','action','class','purpose','target')}, user_facts=[],assistant_references=[],unknowns=['unspecified'],corrections=[])
    independent = validate_intents({'intents':[native('i1','bicycle'),native('i2','scooter')]},case['raw_question'],[])
    prior = dict(obligations=primary, independent_intents=independent)
    context = m.PairedReconstructionContext(case, prior, ctx.raw_sidecar, ctx.corpus_by_id, ctx.corpus_sha256)
    inp = m.make_paired_stage_input_v2('coverage',case,prior,aug,trusted_context=context)
    wire = {}
    for name in ('original','augmented'):
        branch = inp['branches'][name]
        assert branch['obligations'] == primary and branch['independent_intents'] == independent
        assert branch['origin_correspondence']['independent_only_ids'] == ['i2']
        payload = {'coverage_review': {'checks':[{'obligation_id':'o1','status':'missing','draft_quote':'','bindings':[],'reason':'unanswered'}]},
                   'raw_query_review':{'status':'unknown','discrepancy_ids':[d['id'] for d in branch['discrepancies']]},
                   'intent_handling':{'checks':[dict(intent_id=iid,status='missing',draft_quote='',bindings=[],limitation_code=None,reason_provenance=[]) for iid in ('i1','i2')]},
                   'primary_handling':{'checks':[dict(obligation_id='o1',status='missing',draft_quote='',bindings=[],limitation_code=None,reason_provenance=[])]}}
        if limited:
            payload['coverage_review']['checks'][0].update(status='not_answerable',draft_quote=case['draft'])
            for row, native_row in zip(payload['intent_handling']['checks'], independent['intents']):
                row.update(status='limited',draft_quote=case['draft'],limitation_code='insufficient_evidence',reason_provenance=[{k:native_row[k] for k in ('origin_id','origin_quote')}])
            payload['primary_handling']['checks'][0].update(status='limited',draft_quote=case['draft'],limitation_code='insufficient_evidence',reason_provenance=[{k:primary['obligations'][0][k] for k in ('origin_id','origin_quote')}])
        wire[name] = {'pack_sha256':inp[name+'_pack_sha256'],'payload':payload}
    result = m.validate_paired_stage_result_v2('coverage',wire,inp,trusted_context=context)
    assert all(not r['assessment']['all_requests_handled'] for r in result['branches'].values())


def test_context_rejects_unapproved_prior_metadata():
    m, ctx, aug, _, _ = prepared()
    prior = dict(ctx.prior, labels=['forbidden'])
    context = m.PairedReconstructionContext(ctx.case, prior, ctx.raw_sidecar, ctx.corpus_by_id, ctx.corpus_sha256)
    with pytest.raises(CoverageContractError): m.make_paired_stage_input_v2('support',ctx.case,prior,aug,trusted_context=context)


def test_self_consistently_forged_source_fails_trusted_corpus_boundary():
    from traffic_rag.runtime.evidence_augmentation import validate_augmentation_sidecar
    m, ctx, _, _, _ = prepared()
    forged = deepcopy(ctx.corpus_by_id); forged['source-b']['text'] = 'Actor may act. Forged source.'
    forged_augmentation = validate_augmentation_sidecar(ctx.raw_sidecar,case_id=ctx.case['id'],original_sources=ctx.case['original_sources'],corpus_by_id=forged,corpus_sha256=ctx.corpus_sha256)
    forged_context = m.PairedReconstructionContext(ctx.case,ctx.prior,ctx.raw_sidecar,forged,ctx.corpus_sha256)
    forged_input = m.make_paired_stage_input_v2('support',ctx.case,ctx.prior,forged_augmentation,trusted_context=forged_context)
    with pytest.raises(CoverageContractError): m.validate_paired_stage_input_v2('support',forged_input,trusted_context=ctx)
