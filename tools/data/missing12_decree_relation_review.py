"""Bind decree amendment ARTICLE scopes, without certifying clause-level effects."""
import json
import re
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage

ND241={1:['4'],2:['5'],3:['7'],4:['8'],5:['10'],6:['11'],7:['17'],8:['18'],9:['20'],10:['21'],
       11:['24'],12:['26'],13:['27'],14:['28'],15:['29'],16:['30'],17:['31'],18:['32'],19:['46'],20:['47'],
       21:['52'],22:['56'],23:['58'],24:['64'],25:['6','9','17','20','26','28','58','60','61','62','69']}
ND238={1:['3'],2:['6'],3:['13'],4:['14'],5:['17'],6:['18'],7:['20'],8:['21'],9:['26'],10:['29'],11:['32'],
       12:['41'],13:['42'],14:['43'],15:['44'],16:['46'],17:['50'],18:['53'],
       19:['3','6','7','8','13','14','18','20','21','26','32','40','47','48','53','55']}


def main():
    parent=ROOT/'reports/missing12-relation-scopes-v1'
    scopes=load_jsonl(parent/'source-scopes.jsonl')
    units=load_jsonl(ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units/answer-units.jsonl')
    byfamily={u['family'] for u in units}
    reviews=[]
    for source,mapping,target in [('ND-241-2026',ND241,'ND-165-2024'),('ND-238-2026',ND238,'ND-168-2024')]:
        for scope in scopes:
            article=int(scope['outer_article'])
            if scope['instrument_id']!=source or article not in mapping:continue
            targets=mapping[article]
            issues=[]
            if article not in (25,19) or (source=='ND-241-2026' and article==19):
                # Explicit target belongs to the source heading, rather than a
                # cross-reference inside the newly quoted operative rule.
                heading_refs=re.findall(r'Điều\s+(\d+[a-zđ]?)',scope['outer_heading'],re.I)[1:]
                for t in targets:
                    if t not in heading_refs:issues.append('target_not_explicit_in_heading:'+t)
            for t in targets:
                if target+'::dieu_'+t not in byfamily:issues.append('target_article_family_missing:'+t)
            forms=[]
            if source=='ND-241-2026' and article==25:
                forms=['Phụ lục I','Phụ lục III','Phụ lục IV','Phụ lục V','Phụ lục VI','Phụ lục X']
                issues.append('appendix_and_form_effects_need_separate_exact_localization')
            if source=='ND-241-2026' and article==21:
                issues.append('new_article_52a_parent52_only_not_new_article_quote')
            record={'scope_id':scope['scope_id'],'source_id':scope['source_id'],'source_md':scope['source_md'],
                    'source_sha256':scope['source_sha256'],'source_char_start':scope['source_char_start'],
                    'source_char_end':scope['source_char_end'],'source_quote_sha256':scope['source_quote_sha256'],
                    'source_outer_article':scope['outer_article'],'target_instrument':target,'target_article_scopes':targets,
                    'target_families':[target+'::dieu_'+t for t in targets],
                    'appendix_form_scopes':forms,'reviewer':'Codex /root','independent_review':False,
                    'verdict':'ARTICLE_SCOPES_BOUND_SUBEFFECT_REVIEW_PENDING' if not issues else 'HOLD_SPECIFIC_SCOPE_REVIEW',
                    'issues':issues,'operation_scope':'conservative whole target article; does not certify clause/point mapping',
                    'localization_complete':False,'authoring_authorized':False,'train_admitted':False}
            reviews.append(record)
    summary={'gate':'PARTIAL_ARTICLE_BINDING_NO_AUTHORING','reviewed_source_article_scopes':len(reviews),
             'target_article_bindings':sum(len(r['target_article_scopes']) for r in reviews),
             'unresolved_special_scopes':[r['scope_id'] for r in reviews if r['issues']],
             'declaration_pairs_certified_complete':0,'authoring_slots':0,'questions_authored':0}
    write_stage(ROOT/'reports/missing12-decree-relation-review-v1',{'article-scope-reviews.jsonl':reviews,'summary.json':summary},
                schema='missing12-decree-article-scope-review-v1',inputs=[parent/'manifest.json',Path(__file__)],passed=False)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
