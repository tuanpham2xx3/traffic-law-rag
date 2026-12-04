"""Bind corrected review provenance and exact supplementary context to frozen slots."""
from pathlib import Path
import json
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.train432_normalize_metadata import digest


def main():
    base=ROOT/'reports/train432-pretrain-v3/04-frozen-evaluation-allocation'
    oldpath=ROOT/'reports/train432-pretrain-v3/evaluation-alias-review/reviewer-extra2-context.jsonl'
    newpath=ROOT/'reports/train432-pretrain-v3/evaluation-alias-review/reviewer-extra2-context-v2.jsonl'
    old={r['scope_id']:r for r in load_jsonl(oldpath)};new={r['scope_id']:r for r in load_jsonl(newpath)}
    slots=load_jsonl(base/'evaluation-slots.jsonl');selected={s['scope_id'] for s in slots};changed=[]
    for sid,a in old.items():
        b=new[sid]
        if a['decision']!=b['decision'] or a['scope_digest']!=b['scope_digest']:raise ValueError('allocation_requires_recompute')
        if a.get('required_same_split_families')!=b.get('required_same_split_families'):
            if a['decision']!='HOLD_TRAIN_OVERLAP' or sid in selected:raise ValueError('selected_alias_changed')
            changed.append({'scope_id':sid,'old_aliases':a.get('required_same_split_families'),
                'corrected_aliases':b.get('required_same_split_families'),
                'disposition':'Both old and corrected review retain this whole source family outside evaluation.'})
    for slot in slots:
        r=new.get(slot['scope_id'])
        if not r:continue
        slot['review_receipt']=r
        slot['supplementary_source_witnesses']=r.get('supplementary_source_witnesses',[])
        for w in slot['supplementary_source_witnesses']:
            # Witnesses use one pinned source and raw UTF8 offsets, never normalized offsets.
            name=w.get('path') or w.get('source_md') or w.get('source_path') or slot['source_md']
            path=Path(name)
            if not path.is_absolute():path=(ROOT/path if (ROOT/path).is_file() else ROOT/'data/laws/unified37/v1'/path)
            raw=path.read_bytes();text=raw.decode('utf-8-sig');quote=w.get('raw_quote',w.get('quote',''))
            if text[w['char_start']:w['char_end']]!=quote:raise ValueError('supplementary_context_changed')
            if w.get('source_sha256') and sha_bytes(raw)!=w['source_sha256']:raise ValueError('supplementary_source_hash')
        slot['final_scope_content_digest']=digest({k:v for k,v in slot.items() if k!='final_scope_content_digest'})
    summary=json.loads((base/'summary.json').read_text(encoding='utf8'))
    summary.update({'gate':'PASS_FROZEN_EVALUATION_ALLOCATION_CONTEXT_BOUND',
        'review_alias_corrections':len(changed),'selected_scope_ids_changed':False,'questions_authored':0})
    write_stage(ROOT/'reports/train432-pretrain-v3/04-frozen-evaluation-final',
        {'evaluation-slots.jsonl':slots,'review-alias-correction-dispositions.jsonl':changed,'summary.json':summary},
        schema='train432-frozen-eval-context-bound-v1',inputs=[base/'manifest.json',oldpath,newpath,Path(__file__)],passed=True)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
