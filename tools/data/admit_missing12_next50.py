"""Write a new TRAIN432 DATA revision only after every admission check passes."""
import json
from pathlib import Path
from collections import Counter
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data import verify_missing12_train_admission as gate


def main():
    result=gate.verify()
    if result['errors']:
        print(json.dumps(dict(gate='HOLD_NOT_TRAIN_READY',errors=result['errors']),ensure_ascii=True,indent=2));raise SystemExit(2)
    qs=result['questions'];ns=result['negatives'];old=load_jsonl(gate.PRIOR/'train.jsonl');oldpairs=load_jsonl(gate.PRIOR/'training-pairs.jsonl')
    out=ROOT/'reports/train432-missing12-source-relative-v1'
    new=[];pairs=[]
    for q in qs:
        candidates=[dict(chunk_id='missing12-source::'+q['unit_id'],passage=q['positive_passage'],label='positive',
                         source_sha256=q['source_sha256'],canonical_family=q['canonical_family'],current_split='train')]
        for n in ns:
            if n['query_id']==q['id']:
                candidates.append(dict(chunk_id='missing12-source::'+n['candidate_unit_id'],passage=n['candidate_passage'],
                    label='negative',source_sha256=n['candidate_source_sha256'],canonical_family=n['candidate_family'],
                    current_split='train',mining_kind='independently_reviewed_cross_topic_easy_negative'))
        new.append({**q,'candidates':candidates,'split':'train','train_admitted':True,'admission_revision':out.name})
        pairs.extend(dict(query_id=q['id'],query=q['query'],passage=c['passage'],label=1.0 if c['label']=='positive' else 0.0) for c in candidates)
    docs={q.get('instrument_id') or q['canonical_family'].split('::')[0] for q in old+new}
    summary=dict(gate='PASS_SOURCE_RELATIVE_TRAIN_DATA_ADMISSION',new_queries=50,new_positive_pairs=50,new_negative_pairs=100,
        combined_queries=432,combined_pairs=1341,prior_queries_preserved=382,prior_pairs_preserved=1191,
        represented_instruments=len(docs),instrument_denominator=33,
        remaining_unrepresented_instruments=['TT-11-2024-BGTVT','TT-73-2024-BCA'],
        new_queries_by_instrument=dict(Counter(q['instrument_id'] for q in qs)),
        new_queries_by_topic=dict(Counter(q['topic'] for q in qs)),new_negative_unique_units=50,new_negative_maxreuse=2,
        max_positive_pair_tokens=max(q['positive_pair_tokens'] for q in qs),max_negative_pair_tokens=max(n['pair_tokens'] for n in ns),
        provider_calls=0,model_training_authorized=False,model_trained=False,production_promoted=False,
        global_all33_declarations_certified=False,current_law_certified=False,
        evaluation_policy='72old evaluation families in this derivative are exposed regression; a new blind design is required before model experimentation.',
        limitations=['31/33 is instrument representation, not atomic-fact or whole-law coverage.',
                    'Only independently reviewed eligible fact contexts are cleared; all36 retained residual ranges stay nonauthorable.',
                    'Negatives are easy cross-topic, not production-mined hard negatives.',
                    'Novelty review is bounded nearest-neighbor/source review, not exhaustive semantic certification.'])
    if len(docs)!=31 or len(old+new)!=432 or len(oldpairs+pairs)!=1341:raise ValueError('admitted_denominator_mismatch')
    write_stage(out,{'new-train.jsonl':new,'train.jsonl':old+new,'training-pairs.jsonl':oldpairs+pairs,
        'new-training-pairs.jsonl':pairs,'new-negative-proposals.jsonl':ns,'summary.json':summary,
        'source-hashes.json':result['source_hashes'],
        'question-independent-reviews.jsonl':load_jsonl(gate.REVIEW/'question-reviews.jsonl'),
        'negative-independent-reviews.jsonl':load_jsonl(gate.REVIEW/'negative-reviews.jsonl')},
        schema='train432-missing12-source-relative-admission-v1',
        inputs=[gate.PRIOR/'train.jsonl',gate.PRIOR/'training-pairs.jsonl',gate.PROPOSAL/'manifest.json',gate.REVIEW/'manifest.json',
                gate.BASE/'05-allocation/manifest.json',gate.TOKENIZER,Path(gate.__file__),Path(__file__),
                *[Path(p) for p in sorted(result['source_hashes'])]],passed=True)
    # Physical prefix equality, not merely matching query/pair counts.
    if not (out/'train.jsonl').read_bytes().startswith((gate.PRIOR/'train.jsonl').read_bytes()):raise ValueError('prior_train_bytes_not_preserved')
    if not (out/'training-pairs.jsonl').read_bytes().startswith((gate.PRIOR/'training-pairs.jsonl').read_bytes()):raise ValueError('prior_pair_bytes_not_preserved')
    print(json.dumps(summary,ensure_ascii=True,indent=2))


if __name__=='__main__':main()
