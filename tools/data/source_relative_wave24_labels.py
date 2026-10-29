"""Source-bound atomic revision and manually reviewed negative drafts for wave24."""
from __future__ import annotations
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path

from tools.data.amendment_train_labels import fact_revision
from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.source_relative_negative_wave import H, TOKENIZER_SHA, pair_visible, validate_negative


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p): return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]


def atomic_facts(number,facts,source):
    if number==9:
        quotes=['cá nhân chụp ảnh trực tiếp tại nơi tiếp nhận hồ sơ',
                'phải hoàn thành nghĩa vụ nộp lệ phí khi được tiếp nhận hồ sơ']
        values=['Cá nhân chụp ảnh trực tiếp tại nơi tiếp nhận hồ sơ.',
                'Cá nhân phải hoàn thành nghĩa vụ nộp lệ phí khi được tiếp nhận hồ sơ.']
    elif number==24:
        quotes=['giá trị tài sản tính lệ phí trước bạ','số tiền lệ phí trước bạ']
        values=['Thông tin có giá trị tài sản tính lệ phí trước bạ.',
                'Thông tin có số tiền lệ phí trước bạ.']
    else:
        return copy.deepcopy(facts)
    if any(q not in source for q in quotes):raise ValueError('atomic_quote_not_exact')
    return [{'fact':v,'quote':q} for v,q in zip(values,quotes,strict=True)]


def validate_draft_negative(candidate,facts,revision):
    if any(type(v) is not bool for v in candidate.get('facts_supported',[])):
        raise ValueError('support_boolean_invalid')
    if errors:=validate_negative(candidate,facts,revision):raise ValueError(errors)


def build(root,output,tokenizer_path):
    if output.exists():raise FileExistsError(output)
    h=root/H;draft=h/'source-relative-question-wave24-draft-v1';scope=h/'source-relative-authoring-eligibility-v2'
    independent=h/'source-relative-wave24-independent-v1';accepted=h/'source-relative-wave24-acceptance-v1'
    for folder in (draft,scope,independent,accepted):
        if errors:=_verify_manifest(root,folder):raise ValueError(errors)
    if sha(tokenizer_path)!=TOKENIZER_SHA:raise ValueError('tokenizer_mismatch')
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(tokenizer_path));tokenizer.enable_truncation(max_length=384,strategy='longest_first')
    original=rows(draft/'questions.jsonl');questions=copy.deepcopy(original)
    eligpath=scope/'eligible-authoring-families.jsonl'
    eligibility={r['canonical_family']:r for r in rows(eligpath)}
    specs_path=root/'tools/data/fixtures/wave24_negative_specs_v1.json'
    specs=json.loads(specs_path.read_text(encoding='utf-8'))
    if len(questions)!=24 or len(specs)!=48:raise ValueError('wave_scope_changed')
    changes=[]
    for number,q in enumerate(questions,1):
        old=q['case']['required_facts'];new=atomic_facts(number,old,q['packet']['source']['passage'])
        q['case']['required_facts']=new
        q['fact_revision_sha256']=fact_revision(new)
        q['source_question_revision']='source-relative-wave24-labels-v1'
        q['semantic_review']='pending_independent_review_of_current_fact_revision'
        if old!=new:
            q['prior_verdict_invalidated']=True
            changes.append({'id':q['case']['id'],'old_fact_revision':fact_revision(old),
                            'new_fact_revision':fact_revision(new),'old_facts':old,'new_facts':new,
                            'reason':'split composite fact into one independently judgeable proposition per fact',
                            'old_verdict_invalidated':True})
    def source_candidate(packet):
        source=packet['source'];family=packet['canonical_family'];allowed=eligibility.get(family)
        if not allowed:raise ValueError('candidate_not_eligible')
        bound=[b for b in allowed['accepted_source_files'] if b['sha256']==source['source_revision_sha256']]
        if not bound or not any(sha(root/b['path'])==b['sha256'] and
             ' '.join(source['passage'].split()) in ' '.join((root/b['path']).read_text(encoding='utf-8').split()) for b in bound):
            raise ValueError('source_bytes_or_contiguous_passage_mismatch')
        return {**source,'canonical_family':family,'source_group':allowed.get('relation_component') or allowed['doc_id'],
                'source_group_basis':'authoring_scope_only_final_split_pending',
                'candidate_split':'quarantine_authoring_eligible','source_relative_only':True}
    reviewed=[];verdicts=[]
    for number,q in enumerate(questions,1):
        case=q['case'];facts=case['required_facts'];revision=fact_revision(facts)
        positive=source_candidate(q['packet']);visible,tokens=pair_visible(tokenizer,case['query'],positive['passage'])
        if any(f['quote'] not in visible for f in facts):raise ValueError('positive_quote_not_visible')
        q['source_visible']=visible
        positive.update(label='positive',verified=True,uncertain=False,supported_fact_indexes=list(range(len(facts))),
            facts_supported=[True]*len(facts),fact_revision_sha256=revision,fact_strings=[f['fact'] for f in facts],
            query=case['query'],candidate_passage_visible=visible,pair_tokens=tokens,
            reason='Codex author read source; current facts have exact visible quotes; independent review pending.',
            review_provenance={'reviewer':'Codex','reviewer_agent':'/root/wave24_labels','method':'author_label_draft_not_independent_review'})
        cs=[positive]
        for target,other,difficulty,reason in [s for s in specs if s[0]==number]:
            negative=source_candidate(questions[other-1]['packet'])
            visible,tokens=pair_visible(tokenizer,case['query'],negative['passage'])
            negative.update(label='negative',verified=True,verified_negative=True,uncertain=False,
                supported_fact_indexes=[],facts_supported=[False]*len(facts),fact_revision_sha256=revision,
                fact_strings=[f['fact'] for f in facts],query=case['query'],candidate_passage_visible=visible,pair_tokens=tokens,
                reason=reason,difficulty=difficulty,mining_method='manual_topic_contrast_not_production_retrieval',
                per_fact_reasons=[{'fact':f['fact'],'supported':False,'reason':reason} for f in facts],
                review_provenance={'reviewer':'Codex','reviewer_agent':'/root/wave24_labels',
                    'method':'manual_full_passage_current_fact_draft_review','fixture_sha256':sha(specs_path)})
            validate_draft_negative(negative,facts,revision);cs.append(negative)
            verdicts.append({'query_id':case['id'],'query':case['query'],'required_facts':facts,
                             'fact_revision_sha256':revision,'candidate':negative,'train_admitted':False})
        if len(cs)!=3 or len({' '.join(c['candidate_passage_visible'].casefold().split()) for c in cs[1:]})!=2:
            raise ValueError('negative_content_deficit')
        reviewed.append({'id':case['id'],'query_id':case['id'],'query':case['query'],'required_facts':facts,
            'fact_revision_sha256':revision,'canonical_family':q['packet']['canonical_family'],'topic':q['packet']['topic'],
            'intent':'source_relative_answer','style':'source_bound_natural_question','candidates':cs,
            'author':'Codex','reviewer':'Codex','review_provenance':{'reviewer_agent':'/root/wave24_labels','method':'draft_label_review'},
            'prior_verdict_invalidated':True,'tokenizer_sha256':TOKENIZER_SHA,'pair_mode':'query_passage','max_length':384,
            'split':'quarantine_authoring_eligible','train_admitted':False,'current_law_certified':False,
            'independent_review_pending':True})
    output.mkdir(parents=True)
    def save_rows(name,data):(output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    save_rows('questions.jsonl',questions);save_rows('reviewed-rows.jsonl',reviewed);save_rows('negative-verdicts.jsonl',verdicts)
    (output/'fact-revisions.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    summary={'gate':'PASS_WAVE24_LABEL_DRAFT','questions':24,'positive_candidates':24,'negative_candidates':48,
        'pair384_candidates':72,'changed_fact_revisions':[x['id'] for x in changes],
        'independent_review_pending':True,'train_admitted':False,'negative_difficulty':dict(Counter(v['candidate']['difficulty'] for v in verdicts))}
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    inputs=[draft/'manifest.json',draft/'questions.jsonl',scope/'manifest.json',eligpath,independent/'manifest.json',accepted/'manifest.json',specs_path,tokenizer_path,Path(__file__)]
    manifest={'inputs':{str(p.resolve()):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--tokenizer',type=Path,required=True);a=p.parse_args()
    print(json.dumps(build(Path(__file__).resolve().parents[2],a.output.resolve(),a.tokenizer.resolve())))
