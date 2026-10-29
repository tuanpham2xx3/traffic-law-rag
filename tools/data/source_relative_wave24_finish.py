"""Root independent review and source-bound incremental wave admission.

Semantic reasons below were recorded after reading all24 questions/positives
and all48 actual negative passages. This records that review, not an LLM judge.
"""
import hashlib
import json
from pathlib import Path

from tools.data.source_relative_admission import audit_rows, rows, load, sha
from tools.data.source_relative_split_audit import H, audit_scope, graph_components, base_doc
from tools.data.source_relative_negative_wave import pair_visible, validate_negative, TOKENIZER_SHA
from tools.data.amendment_train_labels import fact_revision

REASONS=[
 'Written refusal reasons for certificate reissue are supported; vehicle insurance termination and premium adjustment do not address certificate refusal.',
 'One working day begins on receipt of a valid GMS extension dossier; two-day certificate reissue and ten-day learner review support neither this duration nor this process.',
 'Transfer of vehicle ownership during coverage gives the former owner termination rights; premium adjustment and indemnity deductions do not create that right.',
 'Ten days runs from withdrawal taking effect for learner review and arrangements; certificate reissue and GMS extension concern other acts and durations.',
 'Question expressly asks only length ratio1.1; both negatives concern mass45tonnes or axle load11tonnes and no length ratio.',
 'Question restricts itself to pointa braking effectiveness; length/loading and axle-weight rules say nothing about braking of the specified nonmotor vehicles.',
 'TypeE passenger permit expressly allows repeated journeys within a year; extending GMS circulation or insurance termination does not state that right.',
 'Question includes one axlecluster and distance>=3.7m;45tonnes is supported. Cargo length and11tonne axleload do not establish whole-combination mass.',
 'Revised two atomic facts retain the whole asked branch: photo at reception and fee payment upon acceptance. Transitional governing law and transport dossier correction give neither obligation.',
 'Premium adjustment cap15percent is distinct from5percent indemnity reduction or policy termination; subject and basis remain clear.',
 'Transitional dossiers use law at time of acceptance; GMS extension deadline and learner review period do not establish that governing-law reference time.',
 'Written reasons on denial of China vehicle extension are explicit; insurance termination and learner protection/reporting do not state this refusal obligation.',
 'Compliance from01January2026 is explicit for previouslylicensed operators; transitional dossier rule and repealing circular35 state no such compliance date.',
 'Repealed instrument35/2024/TT-BGTVT is explicit; certificate reissue and course completion rules contain no repeal or this symbol.',
 'Synchronization destination is road traffic order/safety database; circulation extension and dossier correction do not identify such database or synchronization duty.',
 'Cargo must not shift or spill during transport; cargo-length limits and combination mass state neither securing outcome.',
 'Question confines itself to failure to notify accident; property-indemnity reduction cap5percent is explicit.15percent premium adjustment and termination do not support this cap.',
 'Twin axle distance<1m has11tonne loadcap; whole-combination45tonne cap and cargo-length limits concern different quantities.',
 'Question asks theory attendance only; minimum70percent is explicit. Retaining passed tests and handling learners after withdrawal state no attendance percentage.',
 'Prior absent/failed candidates retain passed components for later tests; training completion conditions and learner withdrawal arrangements do not establish this retention.',
 'Traffic-law compliance becomes a conduct assessment/classification criterion for students; driver-course testing and nonmotor braking conditions state no student conduct criterion.',
 'Returned permit is Cambodia-Vietnam intermodal permit; GMS TAD book and Vietnam-China permit are expressly different documents, not supporting the asked permit.',
 'Correction notice deadline is one working day after receipt; two-day certificate reissue and ten-day withdrawal actions do not support this notice deadline.',
 'Revised two atomic facts list taxable asset value and registration fee amount; insurance premiums and termination list neither registration-fee data field.'
]


def combine_rows(prior,new):
    if any(r.get('train_admitted') is not True for r in prior):raise ValueError('prior_not_admitted')
    result=list(prior);seen={r['id'] for r in prior}
    if len(seen)!=len(prior):raise ValueError('duplicate_query')
    for r in new:
        if r['id'] in seen:raise ValueError('duplicate_query')
        seen.add(r['id']);cs=r['candidates'];ps=[c for c in cs if c['label']=='positive'];ns=[c for c in cs if c['label']=='negative']
        if len(ps)!=1 or len(ns)<2:raise ValueError('label_count')
        result.append({**r,'positive':ps[0],'verified_negatives':ns,'train_admitted':True,
                       'split':'train','current_split':'train','package_origin':r.get('package_origin','source-relative-wave24'),
                       'original_label_row':r})
    return result


def run(root,output):
    if output.exists():raise FileExistsError(output)
    from tokenizers import Tokenizer
    from tools.data.amendment_train_promotion import _verify_manifest
    from tools.data.audit_source_relative_question_pilot import audit as question_audit
    h=root/H;labeldir=h/'source-relative-wave24-labels-v1';eligdir=h/'source-relative-authoring-eligibility-v2'
    prior12=h/'source-relative-train-admission-v2';prior96=h/'train-package-v3'
    for d in (labeldir,eligdir,prior12,prior96,h/'eval-rebind-v8'):
        if errors:=_verify_manifest(root,d):raise ValueError(errors)
    p1=root/'reports/reranker-balanced-v1/P1-split-v3'
    if errors:=_verify_manifest(root,p1):raise ValueError(errors)
    qp=labeldir/'questions.jsonl';rp=labeldir/'reviewed-rows.jsonl'
    originals=rows(qp);reviewed=rows(rp)
    eligible=rows(eligdir/'eligible-authoring-families.jsonl');ef={r['canonical_family']:r for r in eligible}
    if len(originals)!=24 or len(reviewed)!=24:raise ValueError('wave_count')
    if errors:=audit_rows(reviewed,originals,set(ef)):raise ValueError(errors)
    tp=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
    if sha(tp)!=TOKENIZER_SHA:raise ValueError('tokenizer_changed')
    tok=Tokenizer.from_file(str(tp));tok.enable_truncation(max_length=384,strategy='longest_first')
    question_reviews=[];negative_reviews=[];scope_questions=[]
    for index,(raw,q,r) in enumerate(zip(qp.read_bytes().splitlines(),originals,reviewed,strict=True)):
        if q['case']['id']!=f'amendment-wave-{index+1:03d}' or r['id']!=q['case']['id']:raise ValueError('review_order')
        revision=fact_revision(r['required_facts']);visible,unused=pair_visible(tok,r['query'],q['packet']['source']['passage'])
        if any(f['quote'] not in visible for f in r['required_facts']):raise ValueError('positive_fact_truncated')
        question_reviews.append({'id':r['id'],'raw_row_sha256':hashlib.sha256(raw).hexdigest(),
          'fact_sha256':revision,'source_passage_sha256':hashlib.sha256(visible.encode()).hexdigest(),
          'verdict':'PASS','reviewer':'Codex','reviewer_agent':'/root',
          'review_method':'independent_manual_review_of_worker_authored_atomic_labels','reasons':[REASONS[index]]})
        for c in r['candidates']:
            supports=c.get('supported_fact_indexes');flags=c.get('facts_supported')
            if any(type(i)is not int for i in supports) or any(type(v)is not bool for v in flags):raise ValueError('boolean_contract')
            v,n=pair_visible(tok,r['query'],c['passage'])
            if v!=c['candidate_passage_visible'] or n!=c['pair_tokens']:raise ValueError('pair_capture_changed')
            bindings=[b for b in ef[c['canonical_family']]['accepted_source_files'] if b['sha256']==c['source_revision_sha256']]
            if not bindings or not any(sha(root/b['path'])==b['sha256'] and ' '.join(c['passage'].split()) in ' '.join((root/b['path']).read_text(encoding='utf-8').split()) for b in bindings):raise ValueError('candidate_source_changed')
            if c['label']=='negative':
                if errors:=validate_negative(c,r['required_facts'],revision):raise ValueError(errors)
                negative_reviews.append({'query_id':r['id'],'chunk_id':c['chunk_id'],'fact_revision_sha256':revision,
                  'candidate_sha256':hashlib.sha256(json.dumps(c,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                  'verdict':'PASS_ZERO_FACT_NEGATIVE','reviewer':'Codex','reviewer_agent':'/root',
                  'facts_supported':[False]*len(r['required_facts']),'reasons':[REASONS[index]],
                  'method':'independent_manual_reading_of_exact_visible_candidate_against_all_atomic_facts'})
            scope_questions.append({'packet':{'canonical_family':c['canonical_family'],'source':{'passage':c['passage']}},'case':{'id':r['id']+'::'+c['chunk_id']}})
    # The existing helper accepts honest Codex root reviews as well as subagent reviews.
    qa=question_audit(qp.read_bytes().splitlines(),question_reviews,set(ef),tok)
    if not qa['passed']:raise ValueError(qa)
    old=load(p1/'split-decisions.json');expansion=[r for r in load(prior12/'split-decisions.json') if r['chunk_id'] not in {x['chunk_id'] for x in old}]
    edges=load(h/'final-acceptance-v13/all-edge-dispositions.json');blocked=rows(eligdir/'blocked-families.jsonl')
    evalpath=h/'eval-rebind-v8/candidate-pairs.jsonl';corepath=root/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
    scope=audit_scope(questions=scope_questions,old_split=old,old_components=load(p1/'component-registry.json'),
      expansion_split=expansion,eligible=eligible,blocked=blocked,edges=edges,evaluation=rows(evalpath),core=rows(corepath))
    if not scope['passed']:raise ValueError(scope['issues'])
    owners,groups=graph_components(edges);promoted={c['canonical_family'] for r in reviewed for c in r['candidates']}
    revised=[]
    for r in expansion:
        r=dict(r);f=r.get('canonical_family')
        if f:r['source_group_id']=owners.get(base_doc(f.split('::')[0]),'source-doc-group::'+base_doc(f.split('::')[0]))
        if f in promoted:r.update(split='train',train_admitted=True,admission_revision=output.name)
        revised.append(r)
    new=[]
    for r in reviewed:
        cs=[{**c,'candidate_split':'train','source_group':owners.get(base_doc(c['canonical_family'].split('::')[0]),'source-doc-group::'+base_doc(c['canonical_family'].split('::')[0]))} for c in r['candidates']]
        new.append({**r,'candidates':cs,'train_admitted':True,'split':'train','independent_review_pending':False,'admission_revision':output.name})
    pilot12=combine_rows([],[{**r,'package_origin':'source-relative-pilot12'} for r in rows(prior12/'train-rows.jsonl')])
    combined=combine_rows(rows(prior96/'train.jsonl'),pilot12+new)
    if len(combined)!=132:raise ValueError('combined_count')
    pairs=[]
    for r in combined:
        ps=r['positive'];passage=ps.get('passage') or ps.get('candidate_passage_visible')
        pairs.append({'query_id':r['id'],'query':r['query'],'passage':passage,'label':1.0})
        negatives=r['verified_negatives']
        if len({' '.join((c.get('candidate_passage_visible') or c.get('passage','')).split()).casefold() for c in negatives})<2:raise ValueError('negative_deficit')
        for c in negatives:pairs.append({'query_id':r['id'],'query':r['query'],'passage':c.get('candidate_passage_visible') or c.get('passage'),'label':0.0})
    output.mkdir(parents=True)
    save=lambda name,value:(output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    save_rows=lambda name,value:(output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in value),encoding='utf-8')
    save_rows('question-independent-reviews.jsonl',question_reviews);save_rows('negative-independent-reviews.jsonl',negative_reviews)
    save_rows('new-train-rows.jsonl',new);save_rows('train.jsonl',combined);save_rows('training-pairs.jsonl',pairs)
    save('split-decisions.json',old+revised);save('protected-scope-audit.json',scope)
    save('component-registry.json',[{'component_id':k,'documents':sorted(v)} for k,v in groups.items()])
    summary={'gate':'PASS_WAVE24_TRAIN_ADMISSION','passed':True,'new_train_queries':24,'prior_queries_preserved':108,
      'physical_train_queries':len(combined),'training_pairs':len(pairs),'new_verified_negatives':len(negative_reviews),
      'pair384_new_candidates':sum(len(r['candidates']) for r in reviewed),'protected_overlap':0,'blocked_family_promoted':0,
      'train_admitted':True,'model_trained':False,'reviewer':'Codex root independently reviewing worker labels'}
    save('summary.json',summary)
    inputs=[qp,rp,labeldir/'manifest.json',prior12/'manifest.json',prior12/'train-rows.jsonl',prior12/'split-decisions.json',prior96/'manifest.json',prior96/'train.jsonl',eligdir/'manifest.json',p1/'manifest.json',evalpath,corepath,tp,Path(__file__)]
    save('manifest.json',{'inputs':{str(p.resolve()):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'train_admitted':True})
    return summary


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    print(json.dumps(run(Path(__file__).resolve().parents[2],a.output.resolve())))
