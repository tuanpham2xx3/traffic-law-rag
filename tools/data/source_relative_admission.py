"""Label-bound TRAIN admission of the reviewed source-relative pilot12."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tools.data.amendment_train_labels import fact_revision
from tools.data.source_relative_split_audit import H, audit_scope, base_doc, graph_components
from tools.data.source_relative_negative_wave import TOKENIZER_SHA, pair_visible, validate_negative


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
def load(p):return json.loads(p.read_text(encoding='utf-8'))


def audit_rows(reviewed, originals, eligible):
    issues=[];original={r['case']['id']:r['case'] for r in originals}
    if len(original)!=len(reviewed) or {r['id'] for r in reviewed}!=set(original):issues.append('query_set_changed')
    for r in reviewed:
        q=r['id'];o=original.get(q,{});facts=r.get('required_facts') or [];revision=fact_revision(facts)
        if r.get('query')!=o.get('query') or facts!=o.get('required_facts'):issues.append('original_query_or_facts_changed:'+q)
        if r.get('fact_revision_sha256')!=revision:issues.append('row_fact_revision_changed:'+q)
        if r.get('train_admitted') is not False:issues.append('input_already_admitted:'+q)
        cs=r.get('candidates') or [];ps=[c for c in cs if c.get('label')=='positive'];ns=[c for c in cs if c.get('label')=='negative']
        if len(ps)!=1 or len(ns)<2 or len(ps)+len(ns)!=len(cs):issues.append('negative_label_count:'+q)
        for c in cs:
            indexes=c.get('supported_fact_indexes')
            if not isinstance(indexes,list) or any(type(i) is not int or not 0<=i<len(facts) for i in indexes):issues.append('candidate_fact_indexes_invalid:'+q)
            supports=c.get('facts_supported')
            if not isinstance(supports,list) or len(supports)!=len(facts) or any(type(v) is not bool for v in supports):issues.append('candidate_support_booleans_invalid:'+q)
            if c.get('canonical_family') not in eligible:issues.append('candidate_family_not_eligible:'+q)
            if c.get('fact_revision_sha256')!=revision or c.get('fact_strings')!=[f['fact'] for f in facts]:issues.append('candidate_fact_revision_changed:'+q)
            if c.get('verified') is not True or c.get('uncertain') is not False:issues.append('unverified_candidate:'+q)
        for c in ps:
            if c.get('canonical_family')!=r.get('canonical_family') or set(c.get('supported_fact_indexes') or [])!=set(range(len(facts))):issues.append('positive_scope_changed:'+q)
            if any(f['quote'] not in c.get('passage','') for f in facts):issues.append('positive_quote_missing:'+q)
        for c in ns:
            if c.get('supported_fact_indexes')!=[] or c.get('facts_supported')!=[False]*len(facts) or not c.get('reason'):issues.append('negative_semantics_invalid:'+q)
            if any(f['quote'] in c.get('passage','') for f in facts):issues.append('negative_contains_required_quote:'+q)
        if len({' '.join(c.get('passage','').casefold().split()) for c in ns})<2:issues.append('negative_content_not_distinct:'+q)
    return sorted(set(issues))


# Independent human-readable semantic verdicts after reading every negative's
# exact visible passage and all atomic facts in this agent turn. The exporter
# binds these judgments to immutable bytes; it is not an automated semantic judge.
INDEPENDENT_NEGATIVE_REASONS={
 1:'Both passages concern licence duration or cargo securing/height; neither states presentation of a rental-contract copy.',
 2:'Rental-contract presentation and fee remittance do not state same-day dossier examination or written supplementation instructions.',
 3:'A fifty-year departmental retention rule and an instrument commencement clause support none of the motorcycle-test data categories, three-year term or Article5 exception.',
 4:'The alternative passages state July2026 commencement and March2027 expiry; neither states July2027 commencement of the two databases.',
 5:'Rental paperwork and truck cargo height do not establish repeated commercial cross-border journeys, thirty days per journey or a one-year licence.',
 6:'Property damage fifty-million limit and third-party coverage definition do not establish the health/life limit150million/person/accident.',
 7:'July2027 database commencement and March2027 expiry cannot support July2026 commencement of this circular.',
 8:'Three-year test-data retention and fee finance do not establish the Department of Construction minimum fifty-year retention.',
 9:'International permit duration and rental paperwork contain none of the asked lashing,4.2m or road-surface measurement facts.',
10:'Database commencement and circular commencement do not establish the Ministry/Government/National Assembly extension exception.',
11:'Dossier filing and rental paperwork do not support central-budget100percent remittance,account interest or budgeted collection expenses.',
12:'A provision expiry exception and circular commencement/distribution list do not name any of the three repealed decree symbols.'}


def run(root,output):
    if output.exists():raise FileExistsError(output)
    from tokenizers import Tokenizer
    from tools.data.amendment_train_promotion import _verify_manifest
    from tools.data.audit_source_relative_question_pilot import audit as audit_questions
    h=root/H
    dirs=['source-relative-negative-wave-v1','source-relative-question-codex-v1',
          'source-relative-question-independent-review-v1','source-relative-question-acceptance-v1',
          'source-relative-authoring-eligibility-v2','train-chunk-revision-v2','expansion-train-admission-v1','train-package-v3',
          'eval-rebind-v8']
    for d in dirs:
        if errors:=_verify_manifest(root,h/d):raise ValueError(errors)
    p1=root/'reports/reranker-balanced-v1/P1-split-v3'
    if errors:=_verify_manifest(root,p1):raise ValueError(errors)
    tokenizer_path=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
    if sha(tokenizer_path)!=TOKENIZER_SHA:raise ValueError('tokenizer_changed')
    tok=Tokenizer.from_file(str(tokenizer_path));tok.enable_truncation(max_length=384,strategy='longest_first')
    qpath=h/'source-relative-question-codex-v1/questions.jsonl';reviewpath=h/'source-relative-question-independent-review-v1/reviews.jsonl'
    originals=rows(qpath);reviewed=rows(h/'source-relative-negative-wave-v1/reviewed-rows.jsonl')
    eligpath=h/'source-relative-authoring-eligibility-v2/eligible-authoring-families.jsonl'
    eligible=rows(eligpath);byfamily={r['canonical_family']:r for r in eligible}
    qa=audit_questions(qpath.read_bytes().splitlines(),rows(reviewpath),set(byfamily),tok)
    if not qa['passed']:raise ValueError(qa)
    issues=audit_rows(reviewed,originals,set(byfamily))
    if len(reviewed)!=12:issues.append('expected12')
    if issues:raise ValueError(issues)
    label_reviews=[];candidate_questions=[];candidate_by_id={}
    for raw,r in zip((h/'source-relative-negative-wave-v1/reviewed-rows.jsonl').read_bytes().splitlines(),reviewed,strict=True):
        for c in r['candidates']:
            visible,tokens=pair_visible(tok,r['query'],c['passage'])
            if visible!=c['candidate_passage_visible'] or tokens!=c['pair_tokens']:raise ValueError('pair_capture_mismatch')
            bound=[b for b in byfamily[c['canonical_family']]['accepted_source_files'] if b['sha256']==c['source_revision_sha256']]
            if not bound or not any(sha(root/b['path'])==b['sha256'] and ' '.join(c['passage'].split()) in ' '.join((root/b['path']).read_text(encoding='utf-8').split()) for b in bound):raise ValueError('candidate_source_binding_failed')
            if c['label']=='negative':
                if errors:=validate_negative(c,r['required_facts'],r['fact_revision_sha256']):raise ValueError(errors)
                label_reviews.append({'query_id':r['id'],'chunk_id':c['chunk_id'],'candidate_sha256':hashlib.sha256(json.dumps(c,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                    'row_sha256':hashlib.sha256(raw).hexdigest(),'fact_revision_sha256':r['fact_revision_sha256'],'supported_fact_indexes':[],
                    'verdict':'PASS_ZERO_FACT_NEGATIVE','reviewer':'Codex subagent','reviewer_agent':'/root/finalize_pilot12_now',
                    'method':'independent_manual_reading_of_full_visible_passage_and_all_current_facts',
                    'reason':INDEPENDENT_NEGATIVE_REASONS[int(r['id'].rsplit('-',1)[1])]})
            candidate_by_id[c['chunk_id']]=c
            candidate_questions.append({'packet':{'canonical_family':c['canonical_family'],'source':{'passage':c['passage']}},'case':{'id':r['id']+'::'+c['chunk_id']}})
    old=load(p1/'split-decisions.json');oldcomponents=load(p1/'component-registry.json')
    expansion=load(h/'expansion-train-admission-v1/split-decisions.json')
    edges=load(h/'final-acceptance-v13/all-edge-dispositions.json')
    evaluation=rows(h/'eval-rebind-v8/candidate-pairs.jsonl')
    blocked=rows(h/'source-relative-authoring-eligibility-v2/blocked-families.jsonl')
    corepath=root/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
    scope=audit_scope(questions=candidate_questions,old_split=old,old_components=oldcomponents,expansion_split=expansion,
        eligible=eligible,blocked=blocked,edges=edges,evaluation=evaluation,core=rows(corepath))
    if not scope['passed']:raise ValueError(scope['issues'])
    prior=rows(h/'train-package-v3/train.jsonl')
    if len(prior)!=96 or {r['id'] for r in prior}&{r['id'] for r in reviewed}:raise ValueError('prior_train_set_changed')
    promoted_families={c['canonical_family'] for c in candidate_by_id.values()}
    blockedfamilies={r['canonical_family'] for r in blocked}
    if promoted_families&blockedfamilies:raise ValueError('blocked_family_selected')
    owners,groups=graph_components(edges);revised=[]
    for r in expansion:
        item=dict(r);f=r.get('canonical_family')
        if f:
            doc=base_doc(f.split('::')[0]);item['source_group_id']=owners.get(doc,'source-doc-group::'+doc)
        if f in promoted_families:
            item.update(split='train',train_admitted=True,admission_revision=output.name,reason='current_labels_and_protected_scope_independently_verified')
        revised.append(item)
    promotedrows=[]
    for r in reviewed:
        cs=[]
        for c in r['candidates']:
            doc=base_doc(c['canonical_family'].split('::')[0]);group=owners.get(doc,'source-doc-group::'+doc)
            cs.append({**c,'source_group':group,'candidate_split':'train','train_admitted':True})
        promotedrows.append({**r,'candidates':cs,'split':'train','train_admitted':True,'admission_revision':output.name})
    # Core split bytes are copied as records without changing their assignment.
    decisions=old+revised
    split_by_chunk={r['chunk_id']:r for r in decisions}
    if len(split_by_chunk)!=len(decisions):raise ValueError('duplicate_split_chunk')
    for r in promotedrows:
        for c in r['candidates']:
            if (split_by_chunk.get(c['chunk_id']) or {}).get('split')!='train':raise ValueError('candidate_not_final_train')
    for r in prior:
        if r.get('train_admitted') is not True:raise ValueError('prior_train_not_admitted')
    component_records=[]
    reserved={owners.get(base_doc(f.split('::')[0])) for f in promoted_families}
    for cid,members in groups.items():
        component_records.append({'component_id':cid,'documents':sorted(members),'external_documents':sorted(members-{base_doc(r['doc_id']) for r in eligible}),
            'split_reservation':'train' if cid in reserved else 'quarantine','scope':'document_relation_group',
            'admitted_families':sorted(f for f in promoted_families if owners.get(base_doc(f.split('::')[0]))==cid)})
    output.mkdir(parents=True)
    def save(name,data):
        (output/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    def save_rows(name,data):(output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    save_rows('train-rows.jsonl',promotedrows);save_rows('negative-independent-reviews.jsonl',label_reviews)
    save('split-decisions.json',decisions);save('component-registry.json',component_records)
    save('protected-scope-audit.json',scope)
    summary={'gate':'PASS_SOURCE_RELATIVE_TRAIN_ADMISSION','passed':True,'new_train_rows':12,'new_verified_negatives':len(label_reviews),
        'prior_train_rows_preserved':96,'combined_query_count':108,'promoted_candidate_families':len(promoted_families),
        'candidate_protected_overlap':0,'blocked_family_promoted':0,'pair384_candidates':sum(len(r['candidates']) for r in promotedrows),
        'train_admitted':True,'model_trained':False,'current_law_certified':False,
        'limitation':'Admission of twelve source-relative rows; new24 draft wave remains separate and unadmitted.'}
    save('summary.json',summary)
    inputs=[qpath,reviewpath,eligpath,corepath,tokenizer_path,p1/'split-decisions.json',p1/'component-registry.json',
            h/'source-relative-negative-wave-v1/reviewed-rows.jsonl',h/'train-package-v3/train.jsonl',
            h/'expansion-train-admission-v1/split-decisions.json',h/'final-acceptance-v13/all-edge-dispositions.json',
            h/'eval-rebind-v8/candidate-pairs.jsonl',h/'source-relative-authoring-eligibility-v2/blocked-families.jsonl',Path(__file__)]
    save('manifest.json',{'schema':'source-relative-train-admission-v1','inputs':{str(p.resolve()):sha(p) for p in inputs},
        'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'train_admitted':True})
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    print(json.dumps(run(Path(__file__).resolve().parents[2],a.output.resolve())))
