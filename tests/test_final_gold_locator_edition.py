import copy
import json
from pathlib import Path

import pytest
import yaml

from tools.eval import final_gold_locator_edition as mod


def test_only_target_references_change_no_question_fact_or_split_changes():
    data=Path('evals/gold/validation.yaml').read_bytes()
    edited=mod.correction(data)
    old,new=yaml.safe_load(data),yaml.safe_load(edited)
    before={r['id']:r for r in old['cases']}
    after={r['id']:r for r in new['cases']}
    assert before.keys()==after.keys()
    for cid,row in before.items():
        expected=copy.deepcopy(row)
        if cid==mod.CASE:
            expected['relevant_chunk_ids']=[mod.TARGETS[x] for x in row['relevant_chunk_ids']]
            expected['expected_citations']=[mod.TARGETS[x] for x in row['expected_citations']]
            for fact in expected['required_facts']:
                fact['supported_by']=[mod.TARGETS[x] for x in fact['supported_by']]
        assert after[cid]==expected
    assert edited.count(b'khoan_1::diem_d::1044')-data.count(b'khoan_1::diem_d::1044')==3


def test_no_global_locator_alias_applied_to_other_case():
    data=Path('evals/gold/validation.yaml').read_bytes()
    old=next(iter(mod.TARGETS))
    data+=b'\n- id: other_case\n  relevant_chunk_ids:\n  - '+old.encode()+b'\n'
    edited=mod.correction(data)
    assert edited.split(b'- id: other_case')[1]==data.split(b'- id: other_case')[1]


def test_full_candidate_edition_is_create_only_source_attested(tmp_path):
    dest=tmp_path/'edition'
    result=mod.generate(Path.cwd(),dest)
    manifest=json.loads((dest/'manifest.json').read_text(encoding='utf-8'))
    assert result['file_count']==4 and manifest['global_alias_created'] is False
    assert manifest['original_fresh_scores_unchanged'] is True and manifest['promoted'] is False
    assert len(manifest['source_attestations'])==2
    assert all((r['page_start'],r['page_end'])==(103,104) for r in manifest['source_attestations'])
    assert (dest/'dev.yaml').read_bytes()==Path('evals/gold/dev.yaml').read_bytes()
    assert (dest/'live-gold-cases.expanded-v83.locator-edition-v1.json').read_bytes()==Path('frontend/e2e/fixtures/live-gold-cases.expanded-v83.json').read_bytes()
    with pytest.raises(ValueError,match='immutable'):mod.generate(Path.cwd(),dest)


def test_input_drift_stops_before_destination_creation(tmp_path):
    root=tmp_path/'source';p=root/'evals/gold/dev.yaml'
    p.parent.mkdir(parents=True);p.write_bytes(b'changed')
    dest=tmp_path/'edition'
    with pytest.raises(ValueError,match='hash_drift'):mod.generate(root,dest)
    assert not dest.exists()


def test_missing_target_or_unexpected_reference_count_blocks():
    data=Path('evals/gold/validation.yaml').read_bytes()
    with pytest.raises(ValueError,match='unique_target'):mod.correction(data.replace(mod.CASE.encode(),b'other_id'))
    old=next(iter(mod.TARGETS)).encode()
    with pytest.raises(ValueError,match='three_references'):mod.correction(data.replace(old,b'unexpected',1))
