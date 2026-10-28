import pytest
from tools.data import audit_deeper_expansion_capacity as audit


def test_context_restores_worker_and_prior_after_error(monkeypatch):
    original={n:getattr(audit.worker,n) for n in ('EXTRACT','JUDGE','valid_extraction','valid_judgment')}
    registry=audit.deeper.PRIOR
    def configure(root):
        audit.worker.EXTRACT='changed';audit.deeper.PRIOR=['changed']
        raise ValueError('failed configuration')
    monkeypatch.setattr(audit.deeper,'configure',configure)
    with pytest.raises(ValueError):
        with audit.qualification_version('unused',True):pass
    assert all(getattr(audit.worker,n) is v for n,v in original.items())
    assert audit.deeper.PRIOR is registry


def test_old_version_reads_use_original_globals_then_restore(monkeypatch):
    monkeypatch.setattr(audit.worker,'EXTRACT','caller revision')
    with pytest.raises(RuntimeError):
        with audit.qualification_version('unused'):
            assert audit.worker.EXTRACT==audit.EXTRACT
            assert audit.worker.valid_extraction is audit.deeper.ORIGINAL_EXTRACTION
            raise RuntimeError('raw verification fails')
    assert audit.worker.EXTRACT=='caller revision'


def test_union_dedup_veto_and_caps():
    def atom(aid,sid,fact):
        return dict(atom_id=aid,source_id=sid,fact=fact,quote=fact,qualified=True,coverage='new')
    slots=[dict(slot_id='veto',source_id='D::dieu_1::a',atom_ids=['old'],facts=[dict(fact='veto',quote='veto')])]
    rows=[atom('old','D::dieu_1::a','veto'),atom('new','D::dieu_1::a','new'),
          atom('deep','D::dieu_1::b','new'),atom('prior','D::dieu_1::c','prior')]
    kept,_=audit.prior.prepare_atoms(rows,[dict(required_facts=[dict(fact='prior',quote='prior')])],[])
    result=audit.prior.allocate_union(kept,[],slots,{'veto'})
    assert [a['atom_id'] for a in result['additional_backlog']]==['new']
    assert not result['priority_slot_ids']
    baseline=[dict(positive_chunk_id=f'D::dieu_1::{i}') for i in range(8)]
    assert not audit.prior.allocate_union(kept,baseline,[],set())['additional_backlog']


def test_incomplete_deeper_verification_cannot_create_output(tmp_path,monkeypatch):
    def fail(*args,**kwargs):raise ValueError('qualification_review_scope_incomplete')
    # Read adapter itself never exports; completeness is required by shared reader.
    monkeypatch.setattr(audit.prior,'read_fresh_verified',fail)
    with pytest.raises(ValueError,match='scope_incomplete'):
        audit.read_revision(tmp_path)
    assert list(tmp_path.iterdir())==[]
