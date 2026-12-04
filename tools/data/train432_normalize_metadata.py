"""Add a reversible metadata envelope; never infer semantic correctness from admission."""
from __future__ import annotations
import copy
import json
from collections import Counter
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage

SOURCE = ROOT/'reports/train432-missing12-source-relative-v1'
OUTPUT = ROOT/'reports/train432-pretrain-v1/01-normalized'
TAXONOMY = {
    'schema':'train432-declared-topic-aliases-v1',
    'basis':'Metadata aliases only; every topic still needs content review.',
    'aliases':{'infrastructure_safety':'road_infrastructure',
               'road_infrastructure':'road_infrastructure',
               **{x:x for x in ('licensing_training','procedures_documents','traffic_rules',
                   'transport_business','other_normative','fees_finance','state_management',
                   'validity_amendment','inspection_technical','vehicle_registration',
                   'traffic_sanctions','licence_point_recovery','insurance_motor_liability')}}}


def digest(value: object) -> str:
    return sha_bytes(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8'))


def original_record(record: dict) -> dict:
    return {k:copy.deepcopy(v) for k,v in record.items() if k!='_pretrain'}


def normalize_record(record: dict, taxonomy: dict) -> tuple[dict,list[dict]]:
    if '_pretrain' in record: raise ValueError('normalization_envelope_already_exists')
    if not record.get('id') or not str(record.get('query','')).strip(): raise ValueError('missing_identity_or_query')
    declared=record.get('topic');topic=taxonomy['aliases'].get(declared,'unknown')
    candidates=[]
    for i,c in enumerate(record.get('candidates',[])):
        declared_kind=c.get('mining_kind')
        candidates.append({'candidate_index':i,'original_sha256':digest(c),
            'declared_mining_kind':declared_kind,'hardness':'easy' if declared_kind in {
                'deterministic_cross_topic_easy_negative','reviewed_cross_topic_easy_negative',
                'independently_reviewed_cross_topic_easy_negative','easy_diagnostic'} else 'unknown',
            'review_status':'NOT_REVIEWED_IN_THIS_REVISION'})
    envelope={'schema':'train432-normalization-envelope-v1','original_sha256':digest(record),
        'instrument_id':record.get('instrument_id') or str(record.get('canonical_family','')).split('::')[0],
        'declared_topic':declared,'topic':topic,
        'topic_review_status':'DECLARED_ALIAS_ONLY' if topic!='unknown' else 'NEEDS_CONTENT_REVIEW',
        'validity_status':'source_relative','current_law_certified':False,
        'semantic_review_status':'NOT_REVIEWED_IN_THIS_REVISION',
        'tokenizer_policy':'Use pinned tokenizer for actual query/passage pairs; legacy hashes retain their original meaning.',
        'candidates':candidates}
    result=copy.deepcopy(record);result['_pretrain']=envelope
    return result,[{'query_id':record['id'],'operation':'add_metadata_envelope',
                    'original_sha256':digest(record),'envelope_sha256':digest(envelope)}]


def validate_records(originals: list[dict], normalized: list[dict], old_pairs: list[dict], pairs: list[dict]) -> list[str]:
    errors=[]
    if len(originals)!=len(normalized): errors.append('question_count_changed')
    if len({q.get('id') for q in originals})!=len(originals): errors.append('duplicate_original_id')
    if len({q.get('id') for q in normalized})!=len(normalized): errors.append('duplicate_normalized_id')
    for old,new in zip(originals,normalized):
        if original_record(new)!=old:errors.append('original_record_changed:'+str(old.get('id')))
        expected,_=normalize_record(old,TAXONOMY)
        if new.get('_pretrain')!=expected['_pretrain']:errors.append('metadata_envelope_changed:'+str(old.get('id')))
    if old_pairs!=pairs:errors.append('pair_content_changed')
    return errors


def main() -> None:
    from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
    errors=_verify_stage_manifest(SOURCE)
    if errors:raise ValueError(errors)
    qs=load_jsonl(SOURCE/'train.jsonl');pairs=load_jsonl(SOURCE/'training-pairs.jsonl')
    if len(qs)!=432 or len(pairs)!=1341 or Counter(p['label'] for p in pairs)!={1.0:432,0.0:909}:
        raise ValueError('source432_counts_or_labels_changed')
    normalized=[];ledger=[]
    for q in qs:
        row,changes=normalize_record(q,TAXONOMY);normalized.append(row);ledger.extend(changes)
    errors=validate_records(qs,normalized,pairs,pairs)
    if errors:raise ValueError(errors)
    summary={'gate':'PASS_METADATA_NORMALIZED','questions':432,'pairs':1341,
        'unknown_topics':sum(q['_pretrain']['topic']=='unknown' for q in normalized),
        'topics_content_reviewed':0,'semantic_reviews_in_this_revision':0,
        'topic_counts':dict(Counter(q['_pretrain']['topic'] for q in normalized)),
        'ready_to_train':False,'provider_calls':0,'original_content_preserved':True}
    write_stage(OUTPUT,{'questions.jsonl':normalized,'pairs.jsonl':pairs,'topic-taxonomy.json':TAXONOMY,
        'normalization-ledger.jsonl':ledger,'summary.json':summary},schema='train432-normalized-v1',
        inputs=[SOURCE/'manifest.json',SOURCE/'train.jsonl',SOURCE/'training-pairs.jsonl',Path(__file__)],passed=True)
    print(json.dumps(summary,ensure_ascii=True,indent=2))


if __name__=='__main__':main()
