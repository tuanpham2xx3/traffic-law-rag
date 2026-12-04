"""Read-only pre-training stop gate and immutable audited-data handoff.

This executable does not implement evaluation authoring or training. Missing stages
are named as blockers instead of being synthesized from successful data admission.
"""
from __future__ import annotations
import argparse
import json
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data.train432_normalize_metadata import SOURCE,digest
from tools.data.build_train432_positive_review import OUT as PACKETS,make_packet,passage
from tools.data.verify_train432_positives import validate_reviews,verify
from tools.data.repair_train432_semantics import OUT as REPAIRS,QUARANTINE

OUT=ROOT/'reports/train432-pretrain-v1/07-audited-stop-handoff'
EVAL=ROOT/'reports/train432-pretrain-v1/04-evaluation-feasibility'


def decide(*, data_errors: list[str], evaluation: dict) -> dict:
    result={'errors':sorted(set(data_errors)),'model_training_authorized':False,
        'model_trained':False,'production_promoted':False,
        'validation_shortfall':max(0,70-evaluation.get('current_certified_validation_questions',0)),
        'test_shortfall':max(0,100-evaluation.get('current_certified_test_questions',0))}
    if result['errors']:result['gate']='HOLD_DATA'
    elif result['validation_shortfall'] or result['test_shortfall'] or not evaluation.get('new_split_frozen'):
        result['gate']='STOP_EVALUATION_CAPACITY'
    else:
        # Final bundle verifier belongs to Task6; absent implementation cannot grant READY.
        result['gate']='HOLD_DATA';result['errors']=['reproducible_bundle_missing']
    return result


def unresolved_negative_holds(result: dict, dispositioned_queries: set[str]) -> list[str]:
    return ['unresolved_negative_hold:'+h['query_id']+':'+str(h['candidate_index'])
            for h in result.get('negative_holds',[]) if h['query_id'] not in dispositioned_queries]


def audit() -> tuple[dict,list[dict],list[dict],list[Path]]:
    result=verify();errors=list(result['errors']);inputs=[]
    for stage in (REPAIRS,EVAL):
        if not (stage/'manifest.json').is_file():errors.append('stage_manifest_missing:'+str(stage))
        else:errors+=_verify_stage_manifest(stage);inputs.append(stage/'manifest.json')
    review_path=ROOT/'reports/train432-pretrain-v1/reviews/repair-review.jsonl'
    if not review_path.is_file():
        errors.append('repair_independent_review_missing')
        return decide(data_errors=errors,evaluation={}),[],[],inputs
    packets=load_jsonl(REPAIRS/'repair-review-packets.jsonl');reviews=load_jsonl(review_path)
    checked=validate_reviews(packets,reviews);errors+=checked['errors']
    if checked['positive_holds'] or checked['negative_holds']:errors.append('repair_review_holds')
    originals=load_jsonl(SOURCE/'train.jsonl');original_byid={q['id']:q for q in originals}
    repaired={p['query_id']:p['proposed_record'] for p in packets}
    accounted=set(repaired)|set(QUARANTINE)
    errors+=unresolved_negative_holds(result,accounted)
    if accounted!=set(result['positive_holds']):errors.append('initial_hold_dispositions_incomplete')
    contexts=[]
    for qid,q in repaired.items():
        if q.get('prior_record_sha256')!=digest(original_byid[qid]):errors.append('stale_repair_parent:'+qid)
        if make_packet(q)['record_sha256']!=next(p['record_sha256'] for p in packets if p['query_id']==qid):errors.append('stale_repair_packet:'+qid)
        if q['canonical_family']!=original_byid[qid]['canonical_family']:errors.append('unauthorized_family_change:'+qid)
        for w in q['source_context_witnesses']:
            path=Path(w['path']);raw=path.read_bytes();text=raw.decode('utf-8-sig');contexts.append(path)
            if sha_bytes(raw)!=w['source_sha256'] or text[w['char_start']:w['char_end']]!=w['quote']:
                errors.append('source_witness_changed:'+qid)
            if sha_bytes(w['quote'].encode('utf8'))!=w['quote_sha256']:errors.append('source_quote_digest:'+qid)
    accepted=[];pairs=[];tok=Tokenizer.from_file(str(ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'));tok.no_truncation();tok.no_padding()
    for old in originals:
        if old['id'] in QUARANTINE:continue
        q=repaired.get(old['id'],old);accepted.append(q)
        pos=q.get('positive') or q['candidates'][0]
        for i,c in enumerate(q['candidates']):
            label=1.0 if c.get('label')=='positive' or c==pos else 0.0
            if c.get('label') not in {'positive','negative',None}:errors.append('unknown_candidate_label:'+q['id'])
            text=passage(c)
            if not text or len(tok.encode(q['query'],text).ids)>384:errors.append('pair384:'+q['id']+':'+str(i))
            pairs.append({'query_id':q['id'],'query':q['query'],'passage':text,'label':label})
    if len(accepted)!=431 or len(pairs)!=1338:errors.append('audited_handoff_counts_changed')
    if Counter(p['label'] for p in pairs)!={1.0:431,0.0:907}:errors.append('audited_labels_changed')
    evaluation=json.loads((EVAL/'summary.json').read_text(encoding='utf8')) if (EVAL/'summary.json').is_file() else {}
    summary=decide(data_errors=errors,evaluation=evaluation)
    summary.update({'input_questions':432,'content_reviewed_questions':432,
        'input_negatives_reviewed':909,'initial_positive_pass':419,'initial_positive_holds':13,
        'independently_repaired_questions':len(repaired),'quarantined_questions':len(QUARANTINE),
        'accepted_content_review_questions':len(accepted),'accepted_content_review_pairs':len(pairs),
        'input_dataset_mutated':False,'new_train_admissions':0,'provider_calls':0,
        'semantic_review_limit':'Passage consistency plus pinned source receipts and eight exact parent contexts; not fresh PDF or exhaustive novelty certification.',
        'remaining_work':['Resolve legacy appendix mappings and unreviewed component/effect scopes before new split freeze.',
            'Review and adjudicate semantic overlap suspects; report distinct fact coverage separately from query count.',
            'Mine reviewed hard negatives after a viable evaluation design is locked; current negatives are not uniformly hard.',
            'Author and independently review new validation70/test100 on isolated components; build fixed pools >=50.',
            'Freeze reproducible training bundle only after all prerequisite gates pass.']})
    inputs += [SOURCE/'manifest.json',SOURCE/'train.jsonl',PACKETS/'manifest.json',review_path,Path(__file__),
        *[ROOT/f'reports/train432-pretrain-v1/reviews/reviewer-{i}.jsonl' for i in (1,2,3)],*sorted(set(contexts))]
    return summary,accepted,pairs,inputs


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--export-handoff',action='store_true');args=parser.parse_args()
    summary,accepted,pairs,inputs=audit()
    if args.export_handoff:
        if summary['errors']:raise ValueError(summary['errors'])
        write_stage(OUT,{'questions-content-reviewed.jsonl':accepted,'pairs-content-reviewed.jsonl':pairs,
            'quarantine.jsonl':[{'query_id':q,'reason':r} for q,r in QUARANTINE.items()],
            'STATUS.json':summary},schema='train432-audited-stop-handoff-v1',inputs=inputs,passed=False)
    print(json.dumps(summary,ensure_ascii=True,indent=2))
    raise SystemExit(0 if summary['gate']=='READY_TO_TRAIN' else 2)


if __name__=='__main__':main()
