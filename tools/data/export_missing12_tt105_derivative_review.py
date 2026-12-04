"""Independently reviewed TT105 heading derivative and exact article witnesses."""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path

from tools.data.export_missing12_circular_relation_review import PLANS

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'data/laws/unified37/v1'
STAGE=ROOT/'reports/missing12-tt105-scopes-v2'
CORRECTION=ROOT/'reports/missing12-source-corrections-v1/TT-105-2026-BCA'
LEDGER=ROOT/'reports/all33-coverage-v2-r5/02-answer-units/answer-units.jsonl'
OUT=ROOT/'reports/missing12-tt105-derivative-review-v2'
AGENT='/root/review_r26_train_labels'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def read_rows(path):return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x]


def main():
    if OUT.exists():raise ValueError('immutable_review_exists')
    correction=json.loads((CORRECTION/'correction-receipt.json').read_text(encoding='utf-8'))
    old_path=Path(correction['source_path']);new_path=CORRECTION/'TT-105-2026-BCA.md'
    old_raw=old_path.read_bytes();new_raw=new_path.read_bytes()
    old=old_raw.decode('utf-8-sig');new=new_raw.decode('utf-8-sig')
    offset=correction['insert_at_decoded_char_offset'];insert=correction['inserted_text']
    if insert!='## Điều 5. Phụ lục biểu mẫu\r\n':raise ValueError('unexpected_heading_insertion')
    if new!=old[:offset]+insert+old[offset:]:raise ValueError('normative_body_changed')
    if sha(old_raw)!=correction['original_source_sha256'] or sha(new_raw)!=correction['new_source_sha256']:raise ValueError('source_pins_changed')
    image=ROOT/'tmp/pdfs/missing12-review/TT105-page5.png'
    if sha(image.read_bytes())!=correction['visual_review_image_sha256']:raise ValueError('snapshot_pin_changed')
    insert_receipt={'reviewer_agent':AGENT,'operation':'one_exact_heading_insertion_verified',
        'original_source_path':str(old_path),'original_source_sha256':sha(old_raw),
        'derived_source_path':str(new_path),'derived_source_sha256':sha(new_raw),
        'insert_at_char_offset':offset,'inserted_text':insert,'inserted_character_count':len(insert),
        'all_other_decoded_characters_identical':True,'normative_body_changed':False,
        'image_path':str(image),'image_sha256':sha(image.read_bytes()),'physical_pdf_page':5,
        'independent_visual_observation':'The snapshot visibly shows Điều 5. Phụ lục biểu mẫu immediately before Ban hành kèm theo... and then separate Điều6.',
        'authoring_authorized':False,'train_admitted':False}
    rows=read_rows(STAGE/'source-scopes.jsonl');units=read_rows(LEDGER)
    if [r['outer_article'] for r in rows]!=[str(i) for i in range(1,8)]:raise ValueError('expected_seven_roots')
    pins={old_path,new_path,image,LEDGER,STAGE/'source-scopes.jsonl',CORRECTION/'correction-receipt.json',Path(__file__)}
    witnesses=[]
    for doc,articles in [('TT-65-2024-BCA',[4,6,7,8]),('TT-13-2025-BCA',[6])]:
        for article in articles:
            matches=[u for u in units if u['instrument_id']==doc and u.get('article')==str(article)]
            if not matches:raise ValueError('missing_target_article:'+doc+':'+str(article))
            exact=[]
            for u in matches:
                path=SOURCE/u['source_md'];raw=path.read_bytes();text=raw.decode('utf-8-sig')
                span=text[u['char_start']:u['char_end']]
                if sha(raw)!=u['source_sha256'] or span!=u['raw_quote'] or sha(span.encode())!=u['quote_sha256']:raise ValueError('stale_target_unit:'+u['unit_id'])
                exact.append({k:u[k] for k in ['unit_id','source_id','source_md','source_sha256','char_start','char_end','quote_sha256','article','clause','point']})
                pins.add(path)
            witnesses.append({'target_instrument':doc,'target_article':str(article),
                'target_family':doc+'::dieu_'+str(article),'existing_exact_unit_count':len(exact),
                'exact_units':exact,'article_locator_verified':True,
                'clause_replacement_semantics_certified':False,
                'review_scope':'Pins existing target edition/article; does not infer clause replacements from article heading.'})
    reviewed=[]
    for row in rows:
        quote=new[row['source_char_start']:row['source_char_end']]
        if quote!=row['exact_source_scope'] or sha(quote.encode())!=row['source_quote_sha256'] or row['source_sha256']!=sha(new_raw):raise ValueError('derived_scope_binding_failed')
        article=row['outer_article']
        if article=='5':
            plan={'targets':[{'target_instrument':'TT-105-2026-BCA','conservative_target_articles':[],
                  'operative_effects':['Issue the new appendix containing Forms01,02 with TT105.'],
                  'appendix_form_effects':['New Forms01,02 issued here; exact form-body units are absent from the normative ledger.'],
                  'target_quote_binding_verified':False}],
                  'non_target_references':['This is issuance of the new TT105 appendix, not a second repeal of TT65; repeal is in source Article4.']}
        else:plan=copy.deepcopy(PLANS[('TT-105-2026-BCA',article)])
        if article=='4':
            plan['targets'][0]['appendix_form_effects']=['Repeal old TT65 appendix and Forms01,02. New TT105 forms are issued separately in restored source Article5.']
            plan['uncertainty']=[]
        for target in plan['targets']:
            target['article_locator_witness_refs']=[w['target_family'] for w in witnesses if w['target_instrument']==target['target_instrument'] and w['target_article'] in target['conservative_target_articles']]
        reviewed.append({'source_scope_id':row['scope_id'],'source_instrument':'TT-105-2026-BCA','source_id':row['source_id'],
            'source_md':row['source_md'],'source_sha256':row['source_sha256'],'source_char_start':row['source_char_start'],
            'source_char_end':row['source_char_end'],'exact_source_scope':quote,'source_quote_sha256':row['source_quote_sha256'],
            'source_hash_offset_verified':True,'outer_article':article,'reviewer_agent':AGENT,
            'targets':plan['targets'],'non_target_references':plan['non_target_references'],
            'uncertainty':plan.get('uncertainty',[]),
            'target_articles_complete_for_literal_supplied_scope':True,'full_relation_localization_complete':False,
            'authoring_authorized':False,'train_admitted':False})
    forms=[{'instrument_id':doc,'form_ids':['01','02'],'verified_form_body_unit_count':0,
            'status':'MISSING_EXACT_FORM_BODY_WITNESSES_IN_NORMATIVE_LEDGER',
            'reason':'No appendix/form family exists for this instrument in the current answer-unit ledger; article/form-name mentions alone cannot bind a form body.',
            'authoring_authorized':False} for doc in ['TT-65-2024-BCA','TT-105-2026-BCA']]
    if any(u['instrument_id'] in {'TT-65-2024-BCA','TT-105-2026-BCA'} and u.get('appendix') for u in units):raise ValueError('form_inventory_changed_requires_review')
    gaps=[{'target_instrument':'TT-65-2024-BCA','article':'6','clause':'4',
           'status':'MISSING_SEPARATE_CLAUSE_LOCATOR_WITNESS',
           'reason':'Ledger has Article6 clauses1,2,3,5, but no clause4. Simulation-test text is folded into point e clause3 in the current source; source Article6 transition explicitly references clause4. Article-level witness does not repair this locator.',
           'authoring_authorized':False}]
    if any(u['instrument_id']=='TT-65-2024-BCA' and u.get('article')=='6' and u.get('clause')=='4' for u in units):raise ValueError('clause4_inventory_changed_requires_review')
    summary={'source_revision_one_heading_insertion_verified':True,'normative_body_changed':False,
       'seven_root_scope_bindings_verified':True,'target_article_locator_witnesses':len(witnesses),
       'missing_form_instrument_groups':2,'missing_precise_clause_locator_groups':1,
       'prior_missing_Article5_uncertainty_resolved_for_this_derivative':True,
       'blockers':['Bind TT65/TT105 old/newForms01,02 exact form bodies separately.',
                   'Resolve TT65 Article6 clause4 missing marker/ledger witness from pinned PDF before precise clause closure.',
                   'Bind transition effects to distinct TT65,TT13,TT105 editions and dates.'],
       'full_relation_localization_complete':False,'authoring_authorized':False,'train_admitted':False}
    payload={'heading-correction-independent-receipt.json':insert_receipt,
             'source-target-scope-receipts.jsonl':reviewed,'target-article-locator-witnesses.jsonl':witnesses,
             'missing-form-witnesses.jsonl':forms,'missing-clause-witnesses.jsonl':gaps,'summary.json':summary}
    OUT.mkdir(parents=True);files=[]
    for name,obj in payload.items():
        text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in obj) if name.endswith('.jsonl') else json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
        path=OUT/name;path.write_bytes(text.encode())
        files.append({'path':name,'sha256':sha(path.read_bytes()),'size_bytes':path.stat().st_size})
    manifest={'schema':'missing12-tt105-independent-derivative-review-v2','files':files,
              'inputs':[{'path':str(p.resolve()),'sha256':sha(p.read_bytes())} for p in sorted(pins)],
              'authoring_authorized':False,'train_admitted':False}
    (OUT/'manifest.json').write_bytes((json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
