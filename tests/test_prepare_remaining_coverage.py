from tools.data.prepare_remaining_coverage import select_remaining


def test_remaining_excludes_reviewed_and_respects_real_caps():
    packets=[{'id':'a','source_family':'D::dieu_1'}, {'id':'b','source_family':'D::dieu_2'},
             {'id':'c','source_family':'D::dieu_3'}]
    baseline=[{'positive_chunk_id':'b'}]*3
    kept,dispositions=select_remaining(packets,{'a'},baseline,lambda sid:'D::dieu_2' if sid=='b' else '')
    assert [p['id'] for p in kept]==['c']
    assert kept[0]['source_cap_headroom']==3
    assert {d['reason'] for d in dispositions}=={'already_fresh_qualified_source','source_cap'}


def test_used_source_without_legacy_hint_can_be_fresh_reviewed():
    packets=[{'id':'a','source_family':'F'}]
    kept,_=select_remaining(packets,set(),[{'positive_chunk_id':'a'}],lambda sid:'F')
    assert len(kept)==1 and kept[0]['source_cap_headroom']==2
    assert kept[0]['family_cap_headroom']==7
    assert kept[0]['qualification_scope']=='remaining_train_source_fresh_extract_no_legacy_flag'


def test_family_cap_is_not_relaxed():
    packets=[{'id':'a','source_family':'F'}]
    kept,dispositions=select_remaining(packets,set(),[{'positive_chunk_id':str(i)} for i in range(8)],lambda sid:'F')
    assert not kept and dispositions[0]['reason']=='canonical_family_cap'


def test_prior_verifier_preserves_parent_manifest_with_new_descendant(tmp_path,monkeypatch):
    import json
    import tools.data.prepare_remaining_coverage as module
    monkeypatch.setattr(module,'verify_activation',lambda root:None)
    monkeypatch.setattr(module,'verify_state',lambda *args:None)
    monkeypatch.setattr(module,'assemble',lambda *args:([],[]))
    for name,body in [('qualification-jobs.json','[]'),('qualification-state.json','{}'),
                      ('atoms.jsonl',''),('atom-source-dispositions.json','[]')]:
        (tmp_path/name).write_text(body,encoding='utf-8')
    record={'gate':'PASS_RAW_FRESH_QUALIFICATION_INTEGRITY',
            'state_sha256':module.old.sha(tmp_path/'qualification-state.json'),
            'jobs_sha256':module.old.sha(tmp_path/'qualification-jobs.json'),
            'export_sha256':module.old.sha(tmp_path/'atoms.jsonl')}
    (tmp_path/'qualification-raw-integrity.json').write_text(json.dumps(record),encoding='utf-8')
    parent=tmp_path/'qualification-manifest.json'
    parent.write_text(json.dumps({'artifacts':{'atoms.jsonl':module.old.sha(tmp_path/'atoms.jsonl')}}),encoding='utf-8')
    child=tmp_path/'generation-stage';child.mkdir()
    (child/'new-job.json').write_text('{}',encoding='utf-8')
    before={str(p):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    assert module.verify_prior_qualification_readonly(tmp_path)==record
    assert {str(p):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}==before
