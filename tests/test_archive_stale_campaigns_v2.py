import pytest
from tools.eval.archive_stale_campaigns_v2 import archive_campaigns

def test_archive_preserves_sources_and_excludes_active(tmp_path):
    src=tmp_path/'src'; old=src/'calibrated-evidence-policy-v2'; old.mkdir(parents=True)
    (old/'evidence').write_bytes(b'original')
    active=src/'calibrated-evidence-policy-v5-fresh'; active.mkdir()
    (active/'evidence').write_bytes(b'active')
    dst=tmp_path/'archive'
    result=archive_campaigns(src,dst,{active.name})
    assert len(result['files'])==1
    assert (old/'evidence').read_bytes()==b'original'
    assert (dst/old.name/'evidence').read_bytes()==b'original'
    assert not (dst/active.name).exists()
    with pytest.raises(ValueError):archive_campaigns(src,dst,{active.name})

def test_archive_rejects_nested_target(tmp_path):
    with pytest.raises(ValueError):archive_campaigns(tmp_path,tmp_path/'archive',set())
