from tools.data.verify_missing12_target_witnesses import verify_witness
from tools.data.all33_answer_units import sha_bytes


def test_verifier_rejects_changed_quote_and_authoring(tmp_path):
    path=tmp_path/'source.md'; data='Điều 1. Nội dung\r\n'.encode();path.write_bytes(data)
    row=dict(target_source_md=str(path),target_source_sha256=sha_bytes(data),
             target_char_start=0,target_char_end=len(data.decode()),
             exact_target_article_scope=data.decode(),target_quote_sha256=sha_bytes(data),
             authoring_authorized=False)
    assert verify_witness(row)==[]
    row['exact_target_article_scope']='Nội dung khác'
    row['authoring_authorized']=True
    assert set(verify_witness(row))=={'target_quote_mismatch','witness_must_not_grant_authoring'}
    row['target_char_end']=9999
    assert 'target_bounds_invalid' in verify_witness(row)
