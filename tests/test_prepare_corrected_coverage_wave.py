import json
from pathlib import Path
import pytest
from tools.data.prepare_corrected_coverage_wave import build_packets, verify_baseline, EXTRACT, JUDGE


class Tokenizer:
    def no_padding(self):pass
    def enable_truncation(self,**kwargs):pass
    def encode(self,q,p):
        class Enc:
            ids=[1];sequence_ids=[1];offsets=[(0,min(len(p),80))]
        return Enc()


def row(cid='D::dieu_1::khoan_1::0001',text='Một quy định cụ thể có đủ căn cứ.'):
    return {'chunk_id':cid,'doc_id':'D','text':text,'page_start':1,'page_end':1}


def decision(cid,eligible=True,status='retain_train_group_pending_semantic_reaudit'):
    return {'chunk_id':cid,'eligible_for_rejudge_only':eligible,'status':status,'component_id':'D::dieu_1','canonical_family':'D::dieu_1'}


def build(corpus=None,ds=None,baseline=None,hints=None):
    corpus=corpus or [row()];ds=ds or [decision(corpus[0]['chunk_id'])]
    return build_packets(corpus,ds,baseline or [],[],hints or [],Tokenizer(),lambda c:c['text'])


def test_heldout_is_never_qualification_source():
    c=row();packets,inventory,dispositions=build(ds=[decision(c['chunk_id'],False,'excluded_gold_component')])
    assert packets==[] and inventory==[]


def test_old_qualified_is_not_carried_into_packet():
    c=row();hint={'atom_id':'old','source_id':c['chunk_id'],'fact':'f','quote':'Một','intent':'i','qualified':True}
    packets,_,_=build(hints=[hint])
    assert packets[0]['legacy_atom_hints'][0]['atom_id']=='old'
    assert 'qualified' not in packets[0]['legacy_atom_hints'][0]
    assert packets[0]['fresh_qualification_required'] is True


def test_source_and_family_caps_block_allocation():
    c=row();baseline=[{'id':str(i),'positive_chunk_id':c['chunk_id'],'required_facts':[]} for i in range(3)]
    packets,_,d=build(baseline=baseline)
    assert not packets and d[0]['reason']=='source_cap'


def test_family_cap_applies_across_chunks():
    c=row();baseline=[{'id':str(i),'positive_chunk_id':f'D::dieu_1::other::{i}','required_facts':[]} for i in range(8)]
    assert not build(baseline=baseline)[0]


def test_preview_truncation_cannot_be_hidden_by_sibling():
    c=row(text='A'*100+'QUOTE');packets,_,_=build(corpus=[c])
    assert packets[0]['passage_truncated'] is True
    assert 'QUOTE' not in packets[0]['visible_passage']
    assert 'defect detectors' in EXTRACT and 'MUST NOT supply' in JUDGE


def test_duplicate_legacy_atom_ids_fail():
    hint={'atom_id':'same','source_id':row()['chunk_id'],'fact':'f','quote':'Một','intent':'i'}
    with pytest.raises(ValueError,match='duplicate_legacy_atom'):
        build(hints=[hint,hint])


def test_final_baseline_requires_frozen_manifest(tmp_path):
    p=tmp_path/'frozen-draft.jsonl';p.write_text('',encoding='utf-8')
    with pytest.raises(FileNotFoundError):verify_baseline(p,False)


def test_planning_baseline_is_explicitly_not_allocation(tmp_path):
    p=tmp_path/'provisional.jsonl';p.write_text('',encoding='utf-8')
    assert verify_baseline(p,True)['provisional'] is True


def test_string_true_does_not_pass_source_gate():
    c=row();d=decision(c['chunk_id']);d['eligible_for_rejudge_only']='true'
    assert not build(ds=[d])[0]


def test_final_baseline_raw_dependency_tamper_blocks(tmp_path):
    import hashlib
    billing=tmp_path/'billing';freeze=billing/'freeze';freeze.mkdir(parents=True)
    draft=freeze/'frozen-draft.jsonl';draft.write_text('',encoding='utf-8')
    summary=freeze/'summary.json';summary.write_text('{"gate":"PASS_REJUDGE_DRAFT"}',encoding='utf-8')
    raw=billing/'raw.json';raw.write_text('{"ok":true}',encoding='utf-8')
    files={str(p.relative_to(billing)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [draft,summary,raw]}
    (freeze/'manifest.json').write_text(json.dumps({'billing_root':str(billing),'files_relative_to_billing_root':files,'external_inputs':{}}),encoding='utf-8')
    raw.write_text('{"ok":false}',encoding='utf-8')
    with pytest.raises(ValueError,match='frozen_baseline_dependency_changed'):verify_baseline(draft,False)


def test_preparation_never_overwrites_existing_output(tmp_path):
    from tools.data.prepare_corrected_coverage_wave import prepare
    out=tmp_path/'existing';out.mkdir()
    with pytest.raises(FileExistsError,match='Immutable expansion'):prepare(out=out,planning_only=True)
