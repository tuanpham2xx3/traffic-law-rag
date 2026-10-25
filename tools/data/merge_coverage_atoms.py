"""Merge audited immutable Tier-A/B atoms without touching original scope files.

Any pending child blocks the union. A new Tier-B edition changes the locked
combined scope and therefore requires an explicit archived/replanned edition;
this command never silently changes a generation input manifest.
"""
import hashlib
import json
import re
from pathlib import Path

from tools.data import coverage_campaign as campaign
from tools.data.coverage_atoms import audit_artifacts


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def lines(path):return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def collect(root):
    root=Path(root);inventory=lines(root/'source-inventory.jsonl');byid={s['source_id']:s for s in inventory}
    if len(byid)!=len(inventory):raise ValueError('Duplicate canonical inventory IDs')
    children=sorted(p for p in root.iterdir() if p.is_dir() and re.fullmatch(r'tier-b-[0-9]{3}',p.name))
    scope_dirs=[root,*children];scopes=[];seen_sources=set();seen_atoms=set();all_atoms=[];parts=[]
    more=set();truncated=set();extracted=0;reviewed=0
    names=('atom-input.json','atom-prompts.json','atom-jobs.json','atom-state.json',
           'atoms.jsonl','atom-summary.json','atom-source-dispositions.json')
    for directory in scope_dirs:
        label='TierA' if directory==root else directory.name
        if any(not (directory/name).exists() for name in names):raise ValueError('Pending or incomplete atom scope: '+label)
        if read(directory/'atom-summary.json').get('gate')!='PASS_ATOM_SCOPE':raise ValueError('Atom scope not PASS: '+label)
        errors=audit_artifacts(directory)
        if errors:raise ValueError('Raw atom audit failed '+label+': '+','.join(errors))
        jobs=read(directory/'atom-jobs.json');ids=[j['id'] for j in jobs]
        if len(set(ids))!=len(ids) or seen_sources.intersection(ids):raise ValueError('Overlapping or duplicate source scope: '+label)
        for sid in ids:
            s=byid.get(sid,{})
            if s.get('status')!='structural_pending_semantic' or s.get('split')!='train':raise ValueError('Combined source is not canonical train: '+sid)
            if (directory==root and s.get('legacy_structural_pool') is not True) or (directory!=root and s.get('legacy_structural_pool') is not False):raise ValueError('Combined source belongs to wrong tier: '+sid)
        state=read(directory/'atom-state.json')
        if set(state['extracts'])!=set(ids) or set(state['reviews'])!=set(ids):raise ValueError('Incomplete cached source scope: '+label)
        atoms=lines(directory/'atoms.jsonl')
        for atom in atoms:
            if atom['atom_id'] in seen_atoms:raise ValueError('Duplicate atom ID: '+atom['atom_id'])
            if atom['source_id'] not in ids:raise ValueError('Atom outside its source scope')
            seen_atoms.add(atom['atom_id'])
        payload=(directory/'atoms.jsonl').read_bytes()
        if payload and not payload.endswith(b'\n'):raise ValueError('Atom JSONL must end with newline for exact append: '+label)
        parts.append(payload);all_atoms.extend(atoms);seen_sources.update(ids)
        extracted+=len(state['extracts']);reviewed+=len(state['reviews'])
        more.update(sid for sid,entry in state['extracts'].items() if entry['extraction']['more_atoms_possible'])
        truncated.update(j['id'] for j in jobs if j.get('passage_truncated'))
        scopes.append({'name':label,'source_ids':ids,'files':{name:sha(directory/name) for name in names}})
    broader={s['source_id'] for s in inventory if s.get('status')=='structural_pending_semantic'
             and s.get('split')=='train' and s.get('legacy_structural_pool') is False}
    scope={'format_version':1,'source_inventory_sha256':sha(root/'source-inventory.jsonl'),'scopes':scopes,
           'policy':'Exact TierA then sorted completedTierB JSONL append; no duplicate sources/atoms, no pending scope, original files immutable.'}
    summary={'gate':'PASS_ATOM_SCOPE','combined':True,'scope_sha256':campaign.digest(scope),
             'scopes':[s['name'] for s in scopes],'sources_in_scope':len(seen_sources),
             'extracted_sources':extracted,'reviewed_sources':reviewed,'atoms':len(all_atoms),
             'qualified_new':sum(a.get('qualified') is True and a.get('coverage')=='new' for a in all_atoms),
             'qualified_covered':sum(a.get('qualified') is True and a.get('coverage')=='covered' for a in all_atoms),
             'more_atoms_possible_sources':len(more),'preview_truncated_sources':len(truncated),
             'broader_sources_not_reviewed':len(broader-seen_sources),'broader_pending_source_ids':sorted(broader-seen_sources),
             'new_questions_generated':0,'train_ready':False,
             'limitations':['Union of audited source scopes only; no claim of complete corpus fact coverage.',
                            'More-atoms/capped and truncated previews remain incomplete inventories.',
                            'Semantic cross-scope duplicate facts still require slot/generation/final dedup gates.']}
    return scope,b''.join(parts),summary


def audit_combined(root=campaign.ROOT):
    """Pure offline re-audit of every source scope and exact combined exports."""
    root=Path(root);errors=[]
    try:
        scope,payload,summary=collect(root)
        if read(root/'combined-scope.json')!=scope:errors.append('combined_scope_revision_changed')
        if (root/'combined-atoms.jsonl').read_bytes()!=payload:errors.append('combined_atom_bytes_changed')
        if read(root/'combined-atom-summary.json')!=summary:errors.append('combined_summary_changed')
    except (KeyError,TypeError,ValueError,OSError,IndexError) as exc:
        errors.append('combined_artifact_invalid:'+str(exc))
    return errors


def merge(root=campaign.ROOT):
    root=Path(root);scope,payload,summary=collect(root)
    # All validation completes before the first write; lock scope before outputs.
    campaign.lock_json(root/'combined-scope.json',scope)
    path=root/'combined-atoms.jsonl'
    if path.exists() and path.read_bytes()!=payload:raise ValueError('Existing combined atom bytes changed; explicit revision required')
    campaign.lock_json(root/'combined-atom-summary.json',summary)
    if not path.exists():path.write_bytes(payload)
    errors=audit_combined(root)
    if errors:raise ValueError('Combined artifact audit failed: '+','.join(errors))
    return summary


def main():
    result=merge();print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
