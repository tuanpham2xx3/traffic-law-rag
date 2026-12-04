"""Standalone seven-key PDF metadata patch. Stage first; never auto-promote."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

EXPECTED = 'rag-v83-license-exam-citation-parity'
RELEASE = 'rag-v83-pdf-map-v1'
TARGET = Path('traffic_rag/runtime/citations.py')
MANIFEST = 'pdf-mapping-patch-manifest.json'
ADDITIONS = {
    'TT-13-2025-BCA-P1': 'amendments/TT-13-2025-BCA__phan1.pdf',
    'TT-13-2025-BCA-P2': 'amendments/TT-13-2025-BCA__phan2.pdf',
    '08-VBHN-BTC-2023': 'fees/08-VBHN-BTC-2023.pdf',
    'TT-11-2024-BGTVT': 'fees/TT-11-2024-BGTVT.pdf',
    'TT-238-2016-TT-BTC': 'fees/TT-238-2016-TT-BTC.pdf',
    'TT-40-2025-BXD': 'fees/TT-40-2025-BXD.pdf',
    'TT-55-2022-TT-BTC': 'fees/TT-55-2022-TT-BTC.pdf',
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mapping_patch(before, after):
    trees=[ast.parse(p.read_text(encoding='utf-8')) for p in (before,after)]
    maps=[]
    for tree in trees:
        nodes=[n for n in ast.walk(tree) if isinstance(n,ast.Assign) and
            any(isinstance(t,ast.Name) and t.id=='_PDF_KEYS' for t in n.targets)]
        if len(nodes)!=1 or len(nodes[0].targets)!=1:
            raise ValueError('unique_mapping_assignment_required')
        if not isinstance(nodes[0].value,ast.Dict) or len(nodes[0].value.keys)!=len({ast.literal_eval(k) for k in nodes[0].value.keys}):
            raise ValueError('unique_literal_mapping_keys_required')
        maps.append(ast.literal_eval(nodes[0].value))
        nodes[0].value=ast.Constant(value='PDF_MAPPING_PLACEHOLDER')
    old,new=maps
    if not isinstance(old,dict) or not isinstance(new,dict) or set(old)&set(ADDITIONS):
        raise ValueError('unexpected_original_mapping')
    if new!={**old,**ADDITIONS}:
        raise ValueError('only_exact_seven_additions_allowed')
    if ast.dump(trees[0],include_attributes=False)!=ast.dump(trees[1],include_attributes=False):
        raise ValueError('non_mapping_ast_change')
    return old,new


def tree_pins(root):
    pins={}
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root)
        if '__pycache__' in rel.parts or p.suffix=='.pyc' or str(rel)==MANIFEST:
            continue
        if p.is_symlink():
            pins[rel.as_posix()]='symlink:'+os.readlink(p)
        elif p.is_file():
            pins[rel.as_posix()]=sha(p)
    return pins


def locations(base):
    app=base/'app'
    releases=(app/'releases').resolve(strict=True)
    current=app/'current'
    if not current.is_symlink():
        raise ValueError('current_must_be_release_symlink')
    previous=current.resolve(strict=True)
    if previous.parent!=releases:
        raise ValueError('release_outside_release_directory')
    return app,current,releases,previous


def stage(base,before,after):
    app,current,releases,previous=locations(base)
    if previous.name!=EXPECTED:
        raise ValueError('unexpected_live_release')
    release=releases/RELEASE
    if release.exists() or release.is_symlink():
        raise ValueError('immutable_release_exists')
    old,new=mapping_patch(before,after)
    if any((previous/p).is_symlink() for p in (TARGET.parent,TARGET.parent.parent)):
        raise ValueError('live_target_parent_must_be_regular_directory')
    if (previous/TARGET).is_symlink() or not (previous/TARGET).is_file():
        raise ValueError('live_target_must_be_regular_file')
    if sha(previous/TARGET)!=sha(before):
        raise ValueError('live_source_drift')
    initial=tree_pins(previous)
    shutil.copytree(previous,release,symlinks=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    if (release/TARGET).is_symlink():
        raise ValueError('target_must_be_regular_file')
    shutil.copyfile(after,release/TARGET)
    mapping_patch(previous/TARGET,release/TARGET)
    staged=tree_pins(release)
    desired={**initial,TARGET.as_posix():sha(after)}
    if staged!=desired or tree_pins(previous)!=initial:
        raise ValueError('release_tree_drift')
    # -B prevents smoke imports from mutating either release with bytecode.
    smoke=("import sys; from pathlib import Path; "
        "p=Path(sys.argv[1]); compile((p/'traffic_rag/runtime/citations.py').read_text(),str(p),'exec'); "
        "sys.path.insert(0,str(p)); from traffic_rag.runtime.citations import _PDF_KEYS; "
        "import json; assert _PDF_KEYS==json.loads(sys.argv[2])")
    subprocess.run([str(base/'venv/bin/python'),'-B','-c',smoke,str(release),json.dumps(new)],check=True,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if tree_pins(release)!=staged or tree_pins(previous)!=initial:
        raise ValueError('smoke_changed_release')
    manifest={'version':'pdf-map-only-v1','release':RELEASE,'previous':EXPECTED,
        'old_sha256':sha(before),'new_sha256':sha(after),'additions':ADDITIONS,
        'old_tree_pins':initial,'new_tree_pins':staged,'compile_import_smoke_pass':True,
        'quality_candidate_promoted':False,'mapping_only':True}
    with (release/MANIFEST).open('x',encoding='utf-8') as f:
        json.dump(manifest,f,ensure_ascii=False,indent=2)
    return {'staged':RELEASE,'current':previous.name,'manifest_sha256':sha(release/MANIFEST)}


def switch(base,manifest_sha256,rollback=False):
    app,current,releases,live=locations(base)
    release=releases/RELEASE
    if release.is_symlink() or release.resolve(strict=True).parent!=releases:
        raise ValueError('staged_release_not_regular_directory')
    if sha(release/MANIFEST)!=manifest_sha256:
        raise ValueError('manifest_drift')
    m=json.loads((release/MANIFEST).read_text(encoding='utf-8'))
    if m['release']!=RELEASE or m['previous']!=EXPECTED or m['additions']!=ADDITIONS or m['compile_import_smoke_pass'] is not True:
        raise ValueError('invalid_stage_manifest')
    old=releases/EXPECTED
    if old.is_symlink() or tree_pins(old)!=m['old_tree_pins'] or sha(old/TARGET)!=m['old_sha256']:
        raise ValueError('old_release_drift')
    if tree_pins(release)!=m['new_tree_pins'] or sha(release/TARGET)!=m['new_sha256']:
        raise ValueError('staged_release_drift')
    mapping_patch(old/TARGET,release/TARGET)
    expected=RELEASE if rollback else EXPECTED
    if live.name!=expected:
        raise ValueError('unexpected_current_for_switch')
    destination=old if rollback else release
    pending=app/(RELEASE+('-rollback-pending' if rollback else '-promote-pending'))
    if pending.exists() or pending.is_symlink():
        raise ValueError('pending_pointer_exists')
    pending.symlink_to(destination,target_is_directory=True)
    # Recheck current before the atomic replacement. Main supervises health afterward.
    if current.resolve(strict=True)!=live:
        raise ValueError('concurrent_pointer_change')
    pending.replace(current)
    result=subprocess.run(['pkill','-f','[u]vicorn traffic_rag.api.local_main:app'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    return {'previous':live.name,'current':destination.name,'restart_signal':result.returncode,
        'health_check_required':True,'no_release_deleted':True}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['stage','promote','rollback'])
    parser.add_argument('--base',type=Path,default=Path('/home/daytona/traffic-rag'))
    parser.add_argument('--before',type=Path)
    parser.add_argument('--after',type=Path)
    parser.add_argument('--manifest-sha256')
    args=parser.parse_args()
    if args.stage=='stage' and not all((args.before,args.after)):
        parser.error('stage requires --before and --after')
    if args.stage!='stage' and not args.manifest_sha256:
        parser.error('switch requires externally pinned --manifest-sha256')
    try:
        result=stage(args.base,args.before,args.after) if args.stage=='stage' else switch(args.base,args.manifest_sha256,args.stage=='rollback')
    except Exception:
        # Do not print interpreter stderr, source content, environment or credentials.
        raise SystemExit('PDF mapping operation failed; inspect the pinned stage/current state before retrying.')
    print(json.dumps(result))
