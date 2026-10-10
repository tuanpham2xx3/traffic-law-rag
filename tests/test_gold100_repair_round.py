import hashlib
import json

import pytest

from tools.eval.prepare_gold100_repair_round import prepare


def put(root, name, obj):
    (root / name).write_text(json.dumps(obj), encoding='utf-8')


def inputs(root):
    root.mkdir()
    source={'chunk_id':'DOC::dieu_1::old','text':'Source', 'heading_chain':[], 'page_start':1, 'page_end':1, 'source_pdf':None, 'text_sha256':hashlib.sha256(b'Source').hexdigest(), 'split_family':'DOC::dieu_1'}
    cases=[{'id':f'c{i}', 'category':'procedure' if i<80 else 'source_gap', 'question':f'Question {i}', **({'source':dict(source)} if i<80 else {})} for i in range(100)]
    put(root, 'source-selection.json', cases)
    put(root, 'provisional-gold100.json', cases)
    put(root, 'gold100-review-report.json', {'rows':[{'case':c, 'status':'rejected', 'issues':['missing_condition'], 'review':{'reasons':['Condition needed']}} for c in cases]})
    put(root, 'draft-manifest.json', {'corpus_sha256':'pinned', 'exclusion_inputs':{'history':'hash'}})
    proposals=[]
    for i in range(11):
        new={**source, 'chunk_id':f'DOC::dieu_2::{i}', 'split_family':'DOC::dieu_2', 'text':'New source', 'text_sha256':hashlib.sha256(b'New source').hexdigest()}
        proposals.append({'old_case_id':f'c{i}', 'new_source':new, 'historical_family_excluded':False})
    put(root, 'procedure-source-replacements-proposed.json', {'corpus_sha256':'pinned', 'proposals':proposals})
    return cases


def test_repair_createonly_preserves_context_and_exclusions(tmp_path):
    root=tmp_path/'v2'; output=tmp_path/'v3'; original=inputs(root)
    result=prepare(root, output)
    assert result['author_jobs']==20
    slots=json.loads((output/'source-selection.json').read_text())
    assert slots[0]['source']['text']=='New source'
    assert slots[11]['source']==original[11]['source']
    assert [s['question'] for s in slots]==[s['question'] for s in original]
    manifest=json.loads((output/'draft-manifest.json').read_text())
    assert manifest['exclusion_inputs']=={'history':'hash'}
    assert len(manifest['parent_artifact_hashes'])==5
    assert manifest['pdf_source_audit_required']
    assert not (output/'pdf-source-audit.json').exists()
    jobs=json.loads((output/'author-jobs.json').read_text(encoding='utf-8'))
    assert len(jobs)==20 and 'original_source' in jobs[0]['prompt']
    assert '1200' in jobs[0]['prompt'] and 'missing_condition' in jobs[0]['prompt']
    with pytest.raises(ValueError, match='immutable_output_exists'):
        prepare(root, output)


def test_bad_replacement_hash_rejected_before_output(tmp_path):
    root=tmp_path/'v2'; output=tmp_path/'v3'; inputs(root)
    path=root/'procedure-source-replacements-proposed.json'
    proposal=json.loads(path.read_text())
    proposal['proposals'][0]['new_source']['text_sha256']='wrong'
    put(root, path.name, proposal)
    with pytest.raises(ValueError, match='replacement_source_hash_mismatch'):
        prepare(root, output)
    assert not output.exists()


def test_corpus_mismatch_rejected(tmp_path):
    root=tmp_path/'v2'; output=tmp_path/'v3'; inputs(root)
    put(root, 'draft-manifest.json', {'corpus_sha256':'other'})
    with pytest.raises(ValueError, match='replacement_corpus_mismatch'):
        prepare(root, output)
