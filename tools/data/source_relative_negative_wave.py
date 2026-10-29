"""Record manually selected and reviewed zero-fact negatives for the pilot12."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tools.data.amendment_train_labels import fact_revision
from tools.data.amendment_train_promotion import _verify_manifest

H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
TOKENIZER_SHA='344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7'
# Manual review scope: every atomic fact in each current pilot question was read.
# These explicit counts prevent silently inheriting a zero-support verdict after
# the source question gains or loses facts.
MANUALLY_REVIEWED_FACT_COUNTS={1:1,2:2,3:3,4:1,5:2,6:1,7:1,8:1,9:3,10:1,11:3,12:3}


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
def key(text):return ' '.join(text.casefold().split())


def pair_visible(tokenizer,query,passage):
    encoded=tokenizer.encode(query,passage)
    indexes=[i for i,s in enumerate(encoded.sequence_ids) if s==1]
    if not indexes or len(encoded.ids)>384:raise ValueError('invalid_pair384')
    end=max(encoded.offsets[i][1] for i in indexes)
    return passage[:end],len(encoded.ids)


def validate_negative(candidate,facts,revision):
    errors=[]
    if candidate.get('label')!='negative' or candidate.get('verified') is not True or candidate.get('uncertain') is not False:
        errors.append('negative_semantics_invalid')
    if candidate.get('supported_fact_indexes')!=[] or candidate.get('facts_supported')!=[False]*len(facts):
        errors.append('nonzero_or_incomplete_fact_support')
    if candidate.get('fact_revision_sha256')!=revision or candidate.get('fact_strings')!=[f['fact'] for f in facts]:
        errors.append('fact_revision_mismatch')
    if any(f['quote'] in candidate.get('candidate_passage_visible','') for f in facts):
        errors.append('required_quote_in_negative')
    if not candidate.get('reason') or len(candidate.get('per_fact_reasons') or [])!=len(facts):
        errors.append('review_reason_missing')
    if not candidate.get('candidate_passage_visible') or not 0<candidate.get('pair_tokens',0)<=384:
        errors.append('pair_visibility_invalid')
    return errors


def build(root,output,tokenizer_path):
    if output.exists():raise FileExistsError(output)
    folders=[root/H/d for d in ('source-relative-question-codex-v1',
        'source-relative-question-independent-review-v1','source-relative-question-acceptance-v1',
        'source-relative-authoring-eligibility-v2','train-chunk-revision-v2')]
    for folder in folders:
        errors=_verify_manifest(root,folder)
        if errors:raise ValueError(errors)
    if sha(tokenizer_path)!=TOKENIZER_SHA:raise ValueError('tokenizer_hash_mismatch')
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(tokenizer_path));tokenizer.enable_truncation(max_length=384,strategy='longest_first')
    pilot_path=root/H/'source-relative-question-codex-v1/questions.jsonl'
    pilot=rows(pilot_path)
    eligible_path=root/H/'source-relative-authoring-eligibility-v2/eligible-authoring-families.jsonl'
    eligibility={r['canonical_family']:r for r in rows(eligible_path)}
    chunks_path=root/H/'train-chunk-revision-v2/chunks.jsonl'
    chunks={r['chunk_id']:r for r in rows(chunks_path)}
    fixture=root/'tools/data/fixtures/source_relative_negative_wave_v1.json'
    specs=json.loads(fixture.read_text(encoding='utf-8'))
    if len(pilot)!=12 or len(specs)!=24:raise ValueError('pilot_or_review_count_changed')
    def source_candidate(source,family):
        allowed=eligibility.get(family)
        if not allowed:raise ValueError('candidate_family_not_authoring_eligible:'+family)
        matching=[b for b in allowed['accepted_source_files'] if b['sha256']==source['source_revision_sha256']]
        if not matching:raise ValueError('unbound_source_revision')
        for binding in matching:
            if sha(root/binding['path'])!=binding['sha256']:raise ValueError('source_hash_mismatch')
        if not any(' '.join(source['passage'].split()) in ' '.join((root/b['path']).read_text(encoding='utf-8').split()) for b in matching):
            raise ValueError('source_passage_not_exact_contiguous')
        return {**source,'canonical_family':family,
            'source_group':allowed.get('relation_component') or allowed['doc_id'],
            'source_group_basis':'authoring_eligibility_document_relation_component',
            'candidate_split':'quarantine_authoring_eligible','source_relative_only':True}
    reviewed=[];verdicts=[]
    for number,p in enumerate(pilot,1):
        case=p['case'];facts=case['required_facts'];revision=fact_revision(facts)
        if len(facts)!=MANUALLY_REVIEWED_FACT_COUNTS[number]:raise ValueError('manual_fact_scope_changed')
        positive=source_candidate(p['packet']['source'],p['packet']['canonical_family'])
        visible,tokens=pair_visible(tokenizer,case['query'],positive['passage'])
        if any(f['quote'] not in visible for f in facts):raise ValueError('positive_quote_not_visible')
        positive.update(label='positive',verified=True,uncertain=False,
            supported_fact_indexes=list(range(len(facts))),facts_supported=[True]*len(facts),
            candidate_passage_visible=visible,pair_tokens=tokens,fact_revision_sha256=revision,
            fact_strings=[f['fact'] for f in facts],query=case['query'],
            reason='All required facts have exact visible quotes and independent semantic review in the pinned pilot acceptance.',
            review_provenance={'reviewer':'Codex subagent','revision':'source-relative-question-independent-review-v1'})
        candidates=[positive]
        for spec in [s for s in specs if s['query']==number]:
            if 'candidate_query' in spec:
                other=pilot[spec['candidate_query']-1]['packet'];source=other['source'];family=other['canonical_family']
            else:
                c=chunks[spec['candidate_chunk_id']];source={k:c.get(k) for k in
                    ('chunk_id','source_revision_sha256','source_edition','source_md','page_start','page_end','article_path')}
                source['passage']=c['text'];source['passage_sha256']=hashlib.sha256(c['text'].encode()).hexdigest()
                family='::'.join(c['chunk_id'].split('::')[:2])
            neg=source_candidate(source,family);visible,tokens=pair_visible(tokenizer,case['query'],neg['passage'])
            neg.update(label='negative',verified=True,verified_negative=True,uncertain=False,
                supported_fact_indexes=[],facts_supported=[False]*len(facts),
                candidate_passage_visible=visible,pair_tokens=tokens,query=case['query'],
                fact_revision_sha256=revision,fact_strings=[f['fact'] for f in facts],
                reason=spec['reason'],difficulty=spec['difficulty'],
                mining_method='manual_topic_contrast_selection_not_production_retrieval',
                per_fact_reasons=[{'fact':f['fact'],'supported':False,'reason':spec['reason']} for f in facts],
                review_provenance={'reviewer':'Codex subagent','reviewer_agent':'/root/pilot_negative_labels',
                    'method':'manual_full_passage_and_current_required_fact_review','fixture_sha256':sha(fixture)})
            errors=validate_negative(neg,facts,revision)
            if errors:raise ValueError((case['id'],errors))
            candidates.append(neg)
            verdicts.append({'query_id':case['id'],'query':case['query'],'required_facts':facts,
                'fact_revision_sha256':revision,'candidate':neg,'train_admitted':False})
        if len(candidates)!=3 or len({key(c['candidate_passage_visible']) for c in candidates[1:]})!=2:
            raise ValueError('negative_content_deficit')
        reviewed.append({'id':case['id'],'query_id':case['id'],'query':case['query'],
            'required_facts':facts,'fact_revision_sha256':revision,
            'canonical_family':p['packet']['canonical_family'],'topic':p['packet']['topic'],
            'intent':'source_relative_answer','style':'source_bound_natural_question',
            'candidates':candidates,'verdict':'pass','reviewer':'Codex subagent',
            'review_provenance':{'reviewer_agent':'/root/pilot_negative_labels','method':'manual_label_review'},
            'prior_verdict_invalidated':True,'tokenizer_sha256':TOKENIZER_SHA,
            'pair_mode':'query_passage','max_length':384,'split':'quarantine_authoring_eligible',
            'train_admitted':False,'current_law_certified':False})
    output.mkdir(parents=True)
    for name,data in [('reviewed-rows.jsonl',reviewed),('negative-verdicts.jsonl',verdicts)]:
        (output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    summary={'gate':'PASS_SOURCE_RELATIVE_NEGATIVE_DRAFT','passed':True,'queries':len(reviewed),
        'verified_negatives':len(verdicts),'minimum_distinct_negatives_per_query':2,
        'difficulty':dict(Counter(r['candidate']['difficulty'] for r in verdicts)),
        'pair384_negatives':len(verdicts),'train_admitted':False,'authoritative_split_pending':True,
        'limitations':['Manual topic contrast selection; no production-retrieval hardness claim.',
                       'Authoring eligibility is not final TRAIN split admission.']}
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    inputs=[pilot_path,eligible_path,chunks_path,fixture,tokenizer_path,*[p/'manifest.json' for p in folders]]
    manifest={'inputs':{str(p.resolve()):sha(p) for p in inputs},
        'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument('--output',type=Path,required=True);p.add_argument('--tokenizer',type=Path,required=True)
    a=p.parse_args();print(json.dumps(build(a.root.resolve(),a.output.resolve(),a.tokenizer.resolve())))
