import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.deploy import pdf_mapping_patch as mod


@pytest.fixture(autouse=True)
def windows_link_emulation(monkeypatch):
    # Windows lacks symlink privilege here; Linux uses real links. This local
    # emulation tests pointer policy, not Windows or POSIX atomicity guarantees.
    if os.name!='nt':return
    links={}
    original_resolve=Path.resolve
    original_is_symlink=Path.is_symlink
    original_replace=Path.replace
    original_unlink=Path.unlink
    original_readlink=os.readlink
    def link(p,target,target_is_directory=False):
        if p.exists():raise FileExistsError(p)
        p.touch();links[str(p)]=Path(target)
    def resolve(p,strict=False):
        return original_resolve(links.get(str(p),p),strict=strict)
    def replace(p,target):
        dest=Path(target)
        if str(p) in links:links[str(dest)]=links.pop(str(p))
        return original_replace(p,target)
    def unlink(p,missing_ok=False):
        links.pop(str(p),None);return original_unlink(p,missing_ok=missing_ok)
    monkeypatch.setattr(Path,'symlink_to',link)
    monkeypatch.setattr(Path,'resolve',resolve)
    monkeypatch.setattr(Path,'is_symlink',lambda p:str(p) in links or original_is_symlink(p))
    monkeypatch.setattr(Path,'replace',replace)
    monkeypatch.setattr(Path,'unlink',unlink)
    monkeypatch.setattr(os,'readlink',lambda p:str(links[str(p)]) if str(p) in links else original_readlink(p))


def source(path,mapping=None,extra=''):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text('_PDF_KEYS = '+repr(mapping or {'OLD':'old.pdf'})+'\nX=1\n'+extra,encoding='utf-8')


def setup(tmp_path,monkeypatch):
    base=tmp_path/'base'
    old=base/'app/releases'/mod.EXPECTED
    old.mkdir(parents=True)
    source(old/mod.TARGET)
    (old/'keep.txt').write_text('unchanged')
    (base/'app/current').symlink_to(old,target_is_directory=True)
    before,after=tmp_path/'before.py',tmp_path/'after.py'
    source(before);source(after,{'OLD':'old.pdf',**mod.ADDITIONS})
    calls=[]
    monkeypatch.setattr(mod.subprocess,'run',lambda args,**kwargs:(calls.append(args) or SimpleNamespace(returncode=0)))
    return base,before,after,calls


def test_exact_real_seven_mapping_delta():
    old,new=mod.mapping_patch(Path('reports/final-acceptance/E4/pdf-mapping-source-before.py'),Path('traffic_rag/runtime/citations.py'))
    assert len(new)-len(old)==7


@pytest.mark.parametrize('mutation',['extra','old','outside','missing','duplicate'])
def test_reject_any_change_outside_exact_seven(tmp_path,mutation):
    before,after=tmp_path/'before.py',tmp_path/'after.py'
    source(before)
    mapping={'OLD':'old.pdf',**mod.ADDITIONS}
    extra=''
    if mutation=='extra': mapping['OTHER']='other.pdf'
    if mutation=='old': mapping['OLD']='changed.pdf'
    if mutation=='missing': mapping.pop(next(iter(mod.ADDITIONS)))
    if mutation=='outside': extra='X=2\n'
    if mutation=='duplicate': extra='_PDF_KEYS={}\n'
    source(after,mapping,extra)
    with pytest.raises(ValueError):mod.mapping_patch(before,after)


def test_stage_does_not_promote_and_atomic_promote_rollback(tmp_path,monkeypatch):
    base,before,after,calls=setup(tmp_path,monkeypatch)
    old=(base/'app/current').resolve()
    pins=mod.tree_pins(old)
    result=mod.stage(base,before,after)
    assert (base/'app/current').resolve()==old
    assert len(calls)==1 and calls[0][1]=='-B'
    assert mod.tree_pins(old)==pins
    assert mod.switch(base,result['manifest_sha256'])['current']==mod.RELEASE
    assert calls[-1]==['pkill','-f','[u]vicorn traffic_rag.api.local_main:app']
    assert mod.switch(base,result['manifest_sha256'],True)['current']==mod.EXPECTED
    assert (base/'app/releases'/mod.RELEASE).exists() and old.exists()


def test_immutable_stage_and_live_source_pin(tmp_path,monkeypatch):
    base,before,after,calls=setup(tmp_path,monkeypatch)
    before.write_text('DIFFERENT=1')
    with pytest.raises((ValueError,StopIteration)):mod.stage(base,before,after)
    source(before)
    mod.stage(base,before,after)
    with pytest.raises(ValueError,match='immutable'):mod.stage(base,before,after)


@pytest.mark.parametrize('mutation',['manifest','old','new','wrong_current'])
def test_switch_drift_blocked_without_pkill(tmp_path,monkeypatch,mutation):
    base,before,after,calls=setup(tmp_path,monkeypatch)
    result=mod.stage(base,before,after)
    old=base/'app/releases'/mod.EXPECTED
    new=base/'app/releases'/mod.RELEASE
    if mutation=='manifest':(new/mod.MANIFEST).write_text('{}')
    if mutation=='old':(old/'keep.txt').write_text('changed')
    if mutation=='new':(new/'keep.txt').write_text('changed')
    if mutation=='wrong_current':
        current=base/'app/current';current.unlink();current.symlink_to(new,target_is_directory=True)
    with pytest.raises(ValueError):mod.switch(base,result['manifest_sha256'])
    assert len(calls)==1


def test_compile_failure_never_changes_current(tmp_path,monkeypatch):
    base,before,after,calls=setup(tmp_path,monkeypatch)
    def fail(*args,**kwargs):raise mod.subprocess.CalledProcessError(1,args[0])
    monkeypatch.setattr(mod.subprocess,'run',fail)
    with pytest.raises(mod.subprocess.CalledProcessError):mod.stage(base,before,after)
    assert (base/'app/current').resolve().name==mod.EXPECTED
    assert not (base/'app/releases'/mod.RELEASE/mod.MANIFEST).exists()


def test_rollback_refuses_not_own_current(tmp_path,monkeypatch):
    base,before,after,calls=setup(tmp_path,monkeypatch)
    result=mod.stage(base,before,after)
    with pytest.raises(ValueError,match='unexpected_current'):mod.switch(base,result['manifest_sha256'],True)


def test_symlink_target_rejected(tmp_path,monkeypatch):
    base,before,after,calls=setup(tmp_path,monkeypatch)
    target=base/'app/releases'/mod.EXPECTED/mod.TARGET
    target.unlink();target.symlink_to(before)
    with pytest.raises(ValueError,match='regular_file'):mod.stage(base,before,after)


def test_duplicate_literal_dictionary_keys_rejected(tmp_path):
    before,after=tmp_path/'before.py',tmp_path/'after.py'
    source(before);source(after,{'OLD':'old.pdf',**mod.ADDITIONS})
    after.write_text(after.read_text().replace("{'OLD': 'old.pdf'","{'OLD': 'old.pdf', 'OLD': 'old.pdf'"))
    with pytest.raises(ValueError,match='unique_literal'):mod.mapping_patch(before,after)
