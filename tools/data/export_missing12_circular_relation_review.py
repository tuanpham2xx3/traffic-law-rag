"""Export manually read circular target-scope receipts without authoring permission."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
INPUT=ROOT/'reports/missing12-relation-scopes-v1/source-scopes.jsonl'
SOURCE=ROOT/'data/laws/unified37/v1'
OUT=ROOT/'reports/missing12-circular-relation-review-v1'
AGENT='/root/review_r26_train_labels'

def target(doc,articles,operations,attachments=None):
    return {'target_instrument':doc,'conservative_target_articles':[str(x) for x in articles],
            'operative_effects':operations,'appendix_form_effects':attachments or [],
            'target_quote_binding_verified':False}

PLANS={
 ('TT-105-2026-BCA','1'):{'targets':[target('TT-65-2024-BCA',[6],['Replace/amend entire Article6; quoted Article6 is the target text, not another outer source article.'])],
     'non_target_references':['Article7 clause8 and source Article2 are cross-references inside the new rule, not additional amendment targets of this scope.']},
 ('TT-105-2026-BCA','2'):{'targets':[target('TT-65-2024-BCA',[7],['Replace/amend entire Article7.'],['New-rule references to application Form01 and record Form02 in the appendix attached to the amending circular; reference alone is not an additional repeal effect.'])],
     'non_target_references':['References to clause1 of this Article7 refer to the new rule itself.']},
 ('TT-105-2026-BCA','3'):{'targets':[target('TT-65-2024-BCA',[8],['Amend clause4 Article8: monthly advance notice for the following month.'],['Reference to application Form01 in the attached appendix.'])],
     'non_target_references':[]},
 ('TT-105-2026-BCA','4'):{'targets':[target('TT-65-2024-BCA',[4],['Source clause1 replaces the provincial traffic-police organizational phrase at target clause2 Article4.'],['Source clause2 repeals the old appendix and old Forms01 and02 used for licence-point-restoration knowledge checks.',
           'The unheaded sentence after the physical-page5 marker issues new Forms01 and02 attached to TT105; its outer Article assignment is uncertain because no Article5 heading is present.'])],
     'uncertainty':['Article5 heading is absent from the supplied Markdown. Do not infer whether the new-appendix issuance sentence belongs to Article4 or a lost Article5.'],
     'non_target_references':[]},
 ('TT-105-2026-BCA','6'):{'targets':[
     target('TT-65-2024-BCA',[6],[
         'Source clause2 terminates simulation-test provisions: point b clause2, clause4 and point b clause5 Article6 from TT105 commencement.',
         'Source clause3(b) continues point a clause2, clause3 and point a clause5 Article6 through30June2027.',
         'Source clause5 grants automobile licence-point restoration on the theory-test passing results at points c,d,đ,e clause3 Article6.',
         'Source clause6 delays effectiveness of new Article6 clauses1,2,3 introduced by source Article1 until01July2027.']),
     target('TT-13-2025-BCA',[6],[
         'Source clause2 ends simulation check point b clause1 Article6 of TT65 as amended by TT13 Article6.',
         'Source clause3(a) continues theory check point a clause1 Article6 of TT65 as amended by TT13 Article6 through30June2027.'])],
     'non_target_references':['Source Article6 clause1 establishes TT105 general commencement01July2026; source clause6 is the01July2027 exception.',
                              'Source clause4 sets pending-registration transition without identifying another target article.'],
     'uncertainty':['Cross-version temporal binding is required: TT65 Article6, TT13 Article6 and the new TT105 Article1 amendment are not interchangeable editions.']},
 ('TT-105-2026-BCA','7'):{'targets':[],'non_target_references':['Implementation responsibilities for TT105 itself; no operative amendment to another named article in this scope.']},
 ('TT-51-2025-BCA','1'):{'targets':[target('TT-79-2024-BCA',[3,4,37,40],[
     'Source clause1(a,b) amends target Article3 clauses8 and9.',
     'Source clause2(a,b,c) amends target Article4 clauses2,4,5.',
     'Source clause3 replaces a phrase at point a clause5 Article37.',
     'Source clause5 deletes the central-government qualifier at clause2 Article40.'],[
     'Source clause3 also replaces the phrase at point2.1.2 Appendix04.',
     'Source clause4 replaces Appendix02 with the new Appendix02 attached to TT51.',
     'Source clause6 deletes the stated central-government qualifiers in FormsĐKX07/79,ĐKX08/79,ĐKX09/79.'])],
     'non_target_references':['TT13 is named as the prior amendment edition of TT79, not a separate target provision altered by source Article1.',
                              'Article4 clause4 in quoted Article3 clause9 is an application cross-reference within an already listed target.']},
 ('TT-51-2025-BCA','2'):{'targets':[],'non_target_references':['Implementation responsibilities for TT51; no external article amendment.']},
 ('TT-51-2025-BCA','3'):{'targets':[],'non_target_references':['TT51 commencement01July2025 and implementation feedback; no external article amendment.']},
 ('TT-13-2025-BCA','6'):{'targets':[target('TT-65-2024-BCA',[6],['Amend target clause1 Article6, comprising theory checks at point a and computer simulation at point b.'])],
     'non_target_references':['Source outer Article6 and target Article6 have the same number; instrument identity must distinguish them.']},
 ('TT-13-2025-BCA','11'):{'targets':[target('TT-73-2024-BCA',[6,7,10,24,25,29,30],[
     'Source clause1 amends points b,c clause1 Article24.',
     'Source clause2 amends point b clause1 Article29.',
     'Source clauses3,4 amend point a clause1 and point c clause2 Article30.',
     'Source clause5 phrase replacements affect Article24 clauses2,3,4,5 and Article25 clause5; subclause glyphŠ in source clause5(d) remains uncertain.',
     'Source clause6 deletes phrases at Article6 clause4, Article7 point a clause3 and Article10 clauses3,4.',
     'Source clause7 repeals point c clause1 Article25 and point c clause1 Article29.'],[
     'Source clause8 replaces old Forms01,02,03,05 with new Forms01/73,02/73,03/73,05/73.',
     'Earlier quoted references to new Forms03/73 and01/73 support procedural use; the replacement effect is explicitly in source clause8.'])],
     'non_target_references':['ND135/2021 Article15 clause2 is cited for resolving a violation locally; it is not amended by this source scope.'],
     'uncertainty':['TT73 remains protected. No authoring or TRAIN permission is granted for this source or linked components.',
                    'Literal OCR glyphŠ at source clause5(d) makes the precise target clause uncertain; conservative target Article24 is still explicit.']},
 ('TT-13-2025-BCA','12'):{'targets':[target('TT-79-2024-BCA',[3,4,10,11,14,17,20,21,26,27,29,34],[
     'Source clauses1,2 amend Article3 clauses8,9.',
     'Source clauses3,4,5 amend Article4 point b clause2 and clauses4,5.',
     'Source clause6 amends point b clause3 Article11.',
     'Source clause7 amends point c clause1 Article14.',
     'Source clause8 amends point b clause2 Article27.',
     'Source clause9 amends clause3 Article34.',
     'Source clause10 deletes a phrase at Article10 clause1 and the public-benefit qualifier at Article3 clause6; Article14 point a clause1 and points a,d clause2; Article17 points c,d clause2; Article20 clause2; Article21 points a,b,c clause1 and point b clause2; Article26 point a clause1; Article29 point d clause1.',
     'Source clause11 repeals clause3 Article4.'],[
     'Source clause12 replaces old FormsĐKX01,02,03,05,06,07,08,09,10 with corresponding new /79 forms; Form04 is not in this replacement list.',
     'Source clause9 refers to form categories at points a,b,c,đ,e,q,r clause2 Article34; these are references inside the new Article34 clause3, not separate amendments to clause2.'])],
     'non_target_references':['Quoted Article4 clauses1,2 exclusion references are inside the already targeted Article4.',
                              'The source outer Article12 is not an amendment target Article12 of TT79.']},
}


def main():
    if OUT.exists():raise ValueError('immutable_output_exists')
    source_rows=[json.loads(x) for x in INPUT.read_text(encoding='utf-8').splitlines() if x]
    selected=[r for r in source_rows if (r['instrument_id'],r['outer_article']) in PLANS]
    if len(selected)!=12:raise ValueError('expected_twelve_scopes')
    receipts=[]; source_pins=set()
    for row in selected:
        path=SOURCE/row['source_md'];raw=path.read_bytes();text=raw.decode('utf-8-sig')
        quote=text[row['source_char_start']:row['source_char_end']]
        if hashlib.sha256(raw).hexdigest()!=row['source_sha256'] or quote!=row['exact_source_scope'] or hashlib.sha256(quote.encode()).hexdigest()!=row['source_quote_sha256']:
            raise ValueError('source_scope_changed:'+row['scope_id'])
        plan=PLANS[(row['instrument_id'],row['outer_article'])]
        targets=[]
        for target_row in plan['targets']:
            target_path=SOURCE/'sources/markdown'/(target_row['target_instrument']+'.md')
            if target_row['target_instrument']=='TT-13-2025-BCA':target_path=SOURCE/'sources/markdown/TT-13-2025-BCA-P1.md'
            targets.append({**target_row,'target_source_present':target_path.is_file(),
                            'target_markdown_path':str(target_path.relative_to(SOURCE)),
                            'target_source_sha256':hashlib.sha256(target_path.read_bytes()).hexdigest() if target_path.is_file() else None})
        uncertainty=list(plan.get('uncertainty',[]))
        if row['instrument_id']=='TT-105-2026-BCA':uncertainty.append('Whole-document completeness is blocked by absent Article5 heading; literal selected-scope target enumeration does not repair the source.')
        receipts.append({'receipt_id':'circular-scope-review::'+row['scope_id'],'source_scope_id':row['scope_id'],
            'source_instrument':row['instrument_id'],'source_id':row['source_id'],'outer_article':row['outer_article'],
            'source_md':row['source_md'],'source_sha256':row['source_sha256'],
            'source_char_start':row['source_char_start'],'source_char_end':row['source_char_end'],
            'exact_source_scope':quote,'source_quote_sha256':row['source_quote_sha256'],
            'source_hash_offset_quote_verified':True,'reviewer_agent':AGENT,'semantic_scope_read':True,
            'review_verdict':'OPERATIVE_TARGET_SCOPE_REVIEWED_SOURCE_RELATIVE',
            'target_articles_complete_for_literal_supplied_scope':True,'targets':targets,
            'non_target_references':plan['non_target_references'],'uncertainty':uncertainty,
            'full_document_relation_localization_complete':False,'target_edition_alignment_complete':False,
            'authoring_authorized':False,'train_admitted':False})
        source_pins.add(path)
    tt13=SOURCE/'sources/markdown/TT-13-2025-BCA-P1.md';txt=tt13.read_bytes().decode('utf-8-sig')
    boundaries=[]
    for offset,expected,owner in [(22080,'Điều 10.',1),(22516,'Điều 14.',1),(27473,'“Điều 10.',2),(58447,'## Điều 14.',14)]:
        if not txt[offset:].startswith(expected):raise ValueError('boundary_witness_changed:'+str(offset))
        owner_scope=next(r for r in source_rows if r['scope_id']==f'TT-13-2025-BCA::outer_article_{owner}')
        if not owner_scope['source_char_start']<=offset<owner_scope['source_char_end']:raise ValueError('wrong_root_owner')
        end=txt.find('\n',offset)
        boundaries.append({'source_md':'sources/markdown/TT-13-2025-BCA-P1.md','source_sha256':hashlib.sha256(tt13.read_bytes()).hexdigest(),
                           'source_char_start':offset,'source_char_end':end,'exact_line':txt[offset:end],
                           'reviewed_root_owner':str(owner),'is_new_outer_root':owner==14,
                           'reason':'Bare wrapped reference / quoted replacement heading stays within its true source root; marked genuine implementation Article14 is retained.'})
    summary={'reviewed_scopes':len(receipts),'source_hash_offset_errors':0,'reviewed_circulars':3,
             'scope_counts':{'TT-105-2026-BCA':6,'TT-51-2025-BCA':3,'TT-13-2025-BCA':3},
             'boundary_witnesses':len(boundaries),'authoring_authorized':False,'train_admitted':False,
             'full_document_relation_localization_complete':False,
             'blockers':['TT105 source lacks an Article5 heading; inspect original PDF/source edition before full-document completeness.',
                         'TT13 Article11 touches protectedTT73 and contains unresolved OCRŠ in a target subclause.',
                         'Target article/appendix/form edition alignment and exact target binding remain required.',
                         'TT105 transitional effects require distinctTT65,TT13 andTT105 version/time binding.',
                         'Only TT13 roots6,11,12 are reviewed here; other TT13 roots remain outside this receipt scope.']}
    OUT.mkdir(parents=True)
    files=[]
    for name,obj in [('source-target-scope-receipts.jsonl',receipts),('boundary-review-receipts.jsonl',boundaries),('summary.json',summary)]:
        text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in obj) if name.endswith('.jsonl') else json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
        (OUT/name).write_text(text,encoding='utf-8');files.append({'path':name,'sha256':hashlib.sha256(text.encode()).hexdigest()})
    inputs=[INPUT,Path(__file__),*sorted(source_pins)]
    (OUT/'manifest.json').write_text(json.dumps({'schema':'missing12-circular-target-scope-review-v1','files':files,
       'inputs':[{'path':str(p.resolve()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in inputs],
       'authoring_authorized':False,'train_admitted':False},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
