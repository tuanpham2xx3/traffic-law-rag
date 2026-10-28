import hashlib
import json
from pathlib import Path

import pytest

from tools.data.apply_unassigned_source_groups import apply_assignment


ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'reports/reranker-balanced-v1/P1-split-v3'
PROPOSAL=ROOT/'reports/reranker-balanced-v1/source-assignment-feasibility-v1.json'


def test_actual_assignment_creates_new_edition_keeps_edges_and_all_blocked_sources(tmp_path):
    output=tmp_path/'assigned'
    before=(SOURCE/'split-decisions.json').read_bytes()
    summary=apply_assignment(output,'actual-assignment-test')
    assert summary['gate']=='PASS_SPLIT'
    assert summary['metrics']['family_splits']=={
        'gold_blocked':408,'quarantine':11,'train':59,'validation':12,'test':17}
    assert summary['metrics']['relation_edges']==13484
    assert summary['train_admitted']==0
    assert (output/'relation-evidence.jsonl').read_bytes()==(SOURCE/'relation-evidence.jsonl').read_bytes()
    old={r['chunk_id']:r for r in json.loads(before)}
    new={r['chunk_id']:r for r in json.loads((output/'split-decisions.json').read_text(encoding='utf8'))}
    for cid,row in old.items():
        if row['split'] in {'gold_blocked','train','validation','test'}:
            assert new[cid]['split']==row['split']
        assert new[cid]['train_admitted'] is False
    assert (SOURCE/'split-decisions.json').read_bytes()==before
    manifest=json.loads((output/'manifest.json').read_text(encoding='utf8'))
    for name,pin in manifest['outputs'].items():
        assert hashlib.sha256((output/name).read_bytes()).hexdigest()==pin
    with pytest.raises(FileExistsError):
        apply_assignment(output,'second-attempt')


def test_tampered_proposal_cannot_bypass_recomputation(tmp_path):
    payload=json.loads(PROPOSAL.read_text(encoding='utf8'))
    payload['proposals'][0]['proposed_split']='test'
    proposal=tmp_path/'proposal.json'
    proposal.write_text(json.dumps(payload),encoding='utf8')
    output=tmp_path/'output'
    with pytest.raises(ValueError,match='proposal_recomputation_mismatch'):
        apply_assignment(output,'test',proposal_path=proposal)
    assert not output.exists()


def test_missing_execution_identity_cannot_create_output(tmp_path):
    output=tmp_path/'output'
    with pytest.raises(ValueError,match='missing_harness_execution_id'):
        apply_assignment(output,'')
    assert not output.exists()
