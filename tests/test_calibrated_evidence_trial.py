"""Neutral offline coordinator tests; no research dataset reads."""
import importlib.util
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, local

import pytest
from traffic_rag.runtime.semantic_coverage import CoverageContractError
from tools.eval import calibrated_evidence_protocol as protocol


def module():
    from tools.eval import calibrated_evidence_trial
    return calibrated_evidence_trial


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@pytest.fixture
def campaign(tmp_path, monkeypatch):
    cases, labels, corpus = [], [], []
    for split, count in [('calibration', 24), ('heldout', 48)]:
        for index in range(count):
            cid = f'{split}-{index}'
            text = f'Neutral item {cid} is present.'
            source = dict(chunk_id=cid, doc_id=f'd-{cid}', official_symbol=f'S-{cid}', text=text, heading_chain=['Neutral'], article_path={'article': '1'}, source_pages=[1], source_pdf=None, sha256=hashlib.sha256(text.encode()).hexdigest())
            native = {k: v for k, v in source.items() if k not in ('source_pages', 'source_pdf', 'sha256')}
            native.update(page_start=1, page_end=1)
            corpus.append(native)
            case = dict(id=cid, split=split, family=cid, template_group=cid, raw_question=f'Describe {cid}.', context=[], draft=text, actual_citations=[cid], original_sources=[source])
            cases.append(case)
            status = ['supported', 'contradicted', 'insufficient'][index % 3]
            labels.append(dict(id=cid, assertions=[dict(start=0, end=len(text), text=text, status=status, source_spans=[dict(chunk_id=cid, start=0, end=len(text), text=text, sha256=source['sha256'])])], requested_intents=[dict(id='i1', text='Describe neutral item', coverage='covered', assertion_indices=[0])], allowed_limited_outcome='none', provenance=dict(reviewers=['r1', 'r2'], adjudication_kind='adjudicated', adjudicator='r3', development_overlap=False)))
    raw = ''.join(json.dumps(s)+'\n' for s in corpus).encode()
    pin = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(protocol, 'CORPUS_SHA256', pin)
    calibration = [c for c in cases if c['split'] == 'calibration']
    heldout = [c for c in cases if c['split'] == 'heldout']
    frozen = protocol.freeze_protocol(calibration, heldout, labels, corpus_sha256=pin)
    (tmp_path / 'source').mkdir()
    (tmp_path / 'heldout').mkdir()
    (tmp_path / 'source/corpus.jsonl').write_bytes(raw)
    for name, value in [('protocol.json', frozen), ('calibration.json', calibration), ('heldout/cases.json', heldout)]:
        (tmp_path / name).write_text(json.dumps(value), encoding='utf-8')
    from pathlib import Path
    m = module()
    code_root = Path(m.__file__).resolve().parents[2]
    manifest = dict(version=m.VERSION, campaign_id='neutral-offline', mode='protocol-independent', protocol_sha256=frozen['hashes']['protocol_sha256'], corpus_sha256=pin,
                    file_sha256={name: hashlib.sha256((tmp_path/name).read_bytes()).hexdigest() for name in m.INPUT_FILES},
                    code_sha256={name: hashlib.sha256((code_root/name).read_bytes()).hexdigest() for name in m.CODE_FILES},
                    config=dict(model='neutral-no-provider', providertransport='Antigravity', output_token_cap=1000, timeout_seconds=30, max_retries=0))
    (tmp_path/'manifest.json').write_text(json.dumps(manifest))
    # Deliberately invalid gold files: opening them must never be necessary.
    (tmp_path / 'labels.json').write_text('SECRET_GOLD_INVALID_JSON', encoding='utf-8')
    return tmp_path


def worker(job):
    inputs = job['inputs']; stage = job['stage']; cid = inputs['case_id']; text = inputs['draft']
    partition = {'segments': [dict(quote=text, kind='factual', subject='Neutral item', action='present', conditions='', quantities=[])]}
    support = {'checks': [dict(id='p1', status='supported', bindings=[dict(chunk_id=cid, source_quote=inputs['chunks'][0]['text'])], reason='neutral advisory')]}
    dependencies = {'groups': [dict(id='g1', segment_id='p1', depends_on=[], status='closed', scope=dict(actor='neutral', condition='none', exception='none', antecedent='neutral'), bindings=[dict(chunk_id=cid, source_quote=inputs['chunks'][0]['text'])])]}
    coverage = {'checks': [dict(obligation_id='o1', status='addressed', draft_quote=text, bindings=[dict(chunk_id=cid, source_quote=inputs['chunks'][0]['text'])], reason='neutral')]}
    raw = dict(status='complete', discrepancy_ids=[])
    if stage == 'obligations':
        payload = {'obligations': [dict(id='o1', kind='legal', request=inputs['question'], origin_id='question', origin_quote=inputs['question'])]}
    elif stage == 'independent_intents':
        payload = {'intents': [dict(id='i1', request=inputs['question'], origin_id='raw_question', origin_quote=inputs['question'], interpretations={k: dict(value=None, basis='unknown', origin_id=None, origin_quote=None) for k in ('actor', 'action', 'class', 'purpose', 'target')}, user_facts=[], assistant_references=[], unknowns=['neutral scope unspecified'], corrections=[])]}
    elif stage == 'partition':
        payload = partition
    elif stage == 'support':
        payload = dict(proposition_review=support, dependencies=dependencies)
    elif stage == 'coverage':
        payload = dict(coverage_review=coverage, raw_query_review=raw)
    else:
        payload = dict(partition=partition, proposition_review=support, dependencies=dependencies, coverage_review=coverage, raw_query_review=raw)
    return dict(version=module().VERSION, job_id=job['job_id'], stage=stage, input_sha256=job['input_sha256'], assessment_version=job['assessment_version'], status='ok', payload=payload, error=None)


def test_500_reserved_attempts_refuse_501(tmp_path):
    m = module(); ledger = m.AttemptLedger(tmp_path/'ledger.db')
    for index in range(500):
        assert ledger.reserve(str(index), 'a'*64, 'phase')['new_reservation']
    with pytest.raises(CoverageContractError, match='trial_attempt_cap'):
        ledger.reserve('501', 'a'*64, 'phase')
    assert ledger.summary()['reserved'] == 500
    ledger.close()


def test_resume_keeps_crash_reservation(tmp_path):
    m = module(); path = tmp_path/'ledger.db'
    ledger = m.AttemptLedger(path); ledger.reserve('lost', 'a'*64, 'phase'); ledger.close()
    ledger = m.AttemptLedger(path)
    assert not ledger.reserve('lost', 'a'*64, 'phase')['new_reservation']
    assert ledger.summary()['pending'] == 1
    with pytest.raises(CoverageContractError, match='trial_input_drift'):
        ledger.reserve('lost', 'b'*64, 'phase')
    ledger.close()


def test_duplicate_ingest_preserves_first_result_and_sanitizes(tmp_path):
    ledger = module().AttemptLedger(tmp_path/'ledger.db'); ledger.reserve('x', 'a'*64, 'p')
    ledger.record('x', dict(status='failed', assessment=None, failure='SECRET_PROVIDER_TOKEN'))
    ledger.record('x', dict(status='ok', assessment={'replacement': True}, failure=None))
    assert ledger.lookup('x')['outcome'] == dict(status='failed', assessment=None, failure='external_failure')
    assert 'SECRET' not in json.dumps(ledger.summary())
    ledger.close()


def test_full72_six_stages_432_unique_and_zero_resume(campaign):
    m = module(); ids = set()
    for stage in m.STAGES:
        for split in ('calibration', 'heldout'):
            prepared = m.prepare_stage(campaign, stage, split)
            assert prepared['not_run'] == []
            assert len(prepared['jobs']) == (24 if split == 'calibration' else 48)
            assert 'SECRET_GOLD' not in json.dumps(prepared)
            for job in prepared['jobs']:
                assert job['input_sha256'] == digest({k:v for k,v in job['inputs'].items() if k != 'input_sha256'})
                assert job['job_id'] not in ids
                ids.add(job['job_id'])
            results = [worker(job) for job in prepared['jobs']]
            ingested = m.ingest_stage(campaign, stage, results, split=split)
            assert ingested['accepted'] == len(results)
            assert m.ingest_stage(campaign, stage, results, split=split)['duplicates'] == len(results)
            assert m.prepare_stage(campaign, stage, split)['jobs'] == []
            if stage == 'assembled_review':
                assert len(ingested['final']) == len(results)
                assert all(r['decision']['promoted'] is False for r in ingested['final'])
                assert all(r['decision']['whole_output_reviewed'] is True for r in ingested['final'])
                assert all(r['decision']['disposition'] == 'partial_advisory' for r in ingested['final'])
    ledger = m.AttemptLedger(campaign/'attempts.sqlite3')
    assert len(ids) == 432
    assert ledger.summary()['reserved'] == ledger.summary()['completed'] == 432
    assert ledger.summary()['pending'] == 0
    ledger.close()


def test_failure_blocks_dependent_and_hash_schema_rejected(campaign):
    m = module(); jobs = m.prepare_stage(campaign, 'partition', 'calibration')['jobs']
    response = worker(jobs[0]); response['input_sha256'] = 'b'*64
    with pytest.raises(CoverageContractError, match='trial_result_hash'):
        m.ingest_stage(campaign, 'partition', [response])
    response = worker(jobs[0]); response['extra'] = True
    with pytest.raises(CoverageContractError, match='trial_schema'):
        m.ingest_stage(campaign, 'partition', [response])
    response = worker(jobs[0]); response.update(status='failed', payload=None, error='SECRET_TIMEOUT')
    m.ingest_stage(campaign, 'partition', [response])
    prepared = m.prepare_stage(campaign, 'support', 'calibration')
    assert prepared['jobs'] == [] and len(prepared['not_run']) == 24
    assert prepared['not_run'][0]['dependency'] == 'partition'
    assert 'SECRET' not in json.dumps(prepared)


def test_freeze_gate_research_named_and_corpus_drift(campaign):
    m = module(); path = campaign/'protocol.json'; frozen = json.loads(path.read_text())
    frozen['eligible_for_independent_pilot'] = False
    frozen['provenance_counts'] = dict(silver=72, adjudicated=0)
    frozen['hashes'].pop('protocol_sha256')
    frozen['hashes']['protocol_sha256'] = digest(frozen)
    path.write_text(json.dumps(frozen))
    manifest = json.loads((campaign/'manifest.json').read_text())
    manifest['protocol_sha256'] = frozen['hashes']['protocol_sha256']
    manifest['file_sha256']['protocol.json'] = hashlib.sha256(path.read_bytes()).hexdigest()
    (campaign/'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(CoverageContractError, match='trial_ineligible'):
        m.prepare_stage(campaign, 'partition', 'calibration')
    manifest['mode'] = 'source-relative-research'
    (campaign/'manifest.json').write_text(json.dumps(manifest))
    result = m.prepare_stage(campaign, 'partition', 'calibration', mode=m.RESEARCH_MODE)
    assert result['mode'] == m.RESEARCH_MODE and result['promoted'] is False
    (campaign/'source/corpus.jsonl').write_text('{}\n')
    with pytest.raises(CoverageContractError):
        m.prepare_stage(campaign, 'partition', 'calibration', mode=m.RESEARCH_MODE)


def test_no_provider_dispatch_without_frozen_manifest(tmp_path):
    with pytest.raises(CoverageContractError, match='trial_artifact_unavailable'):
        module().prepare_stage(tmp_path, 'partition', 'calibration')
    assert not (tmp_path/'attempts.sqlite3').exists()


def test_concurrent_reservation_unique(tmp_path):
    m = module(); path = tmp_path/'ledger.db'; m.AttemptLedger(path).close()
    def reserve(_):
        ledger = m.AttemptLedger(path)
        try:
            return ledger.reserve('same', 'a'*64, 'p')['new_reservation']
        finally:
            ledger.close()
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(reserve, range(8))) == 1


@pytest.mark.parametrize('field', ['version', 'assessment_version', 'stage', 'job_id'])
def test_result_identity_versions_reject(campaign, field):
    m = module(); job = m.prepare_stage(campaign, 'partition', 'calibration')['jobs'][0]
    response = worker(job); response[field] = 'changed'
    with pytest.raises(CoverageContractError, match='trial_result_identity'):
        m.ingest_stage(campaign, 'partition', [response])


@pytest.mark.parametrize('file', ['protocol.json', 'calibration.json', 'source/corpus.jsonl'])
def test_changed_frozen_file_cannot_reuse_cache(campaign, file):
    m = module(); m.prepare_stage(campaign, 'partition', 'calibration')
    path = campaign/file
    path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(CoverageContractError, match='trial_frozen_file_drift'):
        m.prepare_stage(campaign, 'partition', 'calibration')


def test_code_pin_and_manifest_unknown_keys_reject(campaign):
    m = module(); path = campaign/'manifest.json'; manifest = json.loads(path.read_text())
    manifest['code_sha256'][m.CODE_FILES[0]] = 'a'*64
    path.write_text(json.dumps(manifest))
    with pytest.raises(CoverageContractError, match='trial_frozen_file_drift'):
        m.prepare_stage(campaign, 'partition', 'calibration')
    manifest['extra'] = True
    path.write_text(json.dumps(manifest))
    with pytest.raises(CoverageContractError, match='trial_schema'):
        m.prepare_stage(campaign, 'partition', 'calibration')


def test_campaign_config_cannot_change_after_reservation(campaign):
    m = module(); m.prepare_stage(campaign, 'partition', 'calibration')
    path = campaign/'manifest.json'; manifest = json.loads(path.read_text())
    manifest['config']['model'] = 'another-model'
    path.write_text(json.dumps(manifest))
    with pytest.raises(CoverageContractError, match='trial_campaign_drift'):
        m.prepare_stage(campaign, 'partition', 'calibration')


@pytest.mark.parametrize('field', ['doc_id', 'official_symbol', 'heading_chain', 'article_path', 'text', 'source_pages'])
def test_source_membership_matches_all_native_fields(campaign, field):
    m = module(); path = campaign/'calibration.json'; cases = json.loads(path.read_text())
    source = cases[0]['original_sources'][0]
    source[field] = {'article':'2'} if field == 'article_path' else ['different'] if field == 'heading_chain' else [2] if field == 'source_pages' else 'different'
    if field == 'text':
        source['sha256'] = hashlib.sha256(source['text'].encode()).hexdigest()
    path.write_text(json.dumps(cases))
    frozen_path = campaign/'protocol.json'; frozen = json.loads(frozen_path.read_text())
    frozen['hashes']['calibration_sha256'] = digest(sorted(cases,key=lambda c:c['id']))
    frozen['hashes'].pop('protocol_sha256'); frozen['hashes']['protocol_sha256'] = digest(frozen)
    frozen_path.write_text(json.dumps(frozen))
    manifest_path = campaign/'manifest.json'; manifest = json.loads(manifest_path.read_text())
    manifest['protocol_sha256'] = frozen['hashes']['protocol_sha256']
    for name in ('protocol.json', 'calibration.json'):
        manifest['file_sha256'][name] = hashlib.sha256((campaign/name).read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(CoverageContractError, match='trial_source_drift'):
        m.prepare_stage(campaign, 'partition', 'calibration')


def test_trial_coordinator_available():
    assert importlib.util.find_spec('tools.eval.calibrated_evidence_trial') is not None, 'durable bounded coordinator required'


@pytest.mark.parametrize('winner_status', ['failed', 'ok'])
def test_concurrent_final_ingest_reports_only_persisted_winner(campaign, monkeypatch, winner_status):
    m = module()
    for stage in m.STAGES[:-1]:
        jobs = m.prepare_stage(campaign, stage, 'calibration')['jobs']
        m.ingest_stage(campaign, stage, [worker(job) for job in jobs])
    job = m.prepare_stage(campaign, 'assembled_review', 'calibration')['jobs'][0]
    winner = worker(job)
    if winner_status == 'failed':
        winner.update(status='failed', payload=None, error='SECRET_TIMEOUT')
    loser = worker(job)
    loser['payload']['raw_query_review']['status'] = 'unknown'
    barrier, committed, role = Barrier(2), Event(), local()
    original = m.AttemptLedger.record

    def racing_record(self, job_id, outcome, **kwargs):
        barrier.wait(timeout=10)
        if role.value == 'loser':
            assert committed.wait(timeout=10)
        try:
            return original(self, job_id, outcome, **kwargs)
        finally:
            if role.value == 'winner':
                committed.set()

    monkeypatch.setattr(m.AttemptLedger, 'record', racing_record)

    def ingest(which, response):
        role.value = which
        return m.ingest_stage(campaign, 'assembled_review', [response])

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(ingest, 'winner', winner)
        second = pool.submit(ingest, 'loser', loser)
        first, second = first.result(timeout=30), second.result(timeout=30)
    assert first['accepted'] == 1 and first['duplicates'] == 0
    assert second['accepted'] == 0 and second['duplicates'] == 1
    assert second['final'] == first['final']
    ledger = m.AttemptLedger(campaign/'attempts.sqlite3')
    try:
        assert ledger.lookup(job['job_id'])['outcome']['status'] == winner_status
        saved = ledger.db.execute('SELECT decision FROM final_decisions WHERE job_id=?', (job['job_id'],)).fetchone()
        if winner_status == 'failed':
            assert first['final'] == [] and saved is None
        else:
            assert first['final'][0]['decision']['disposition'] == 'partial_advisory'
            assert first['final'][0]['decision'] == json.loads(saved[0])
    finally:
        ledger.close()
