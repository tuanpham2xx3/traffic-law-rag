"""Read-only verification of the reversible TRAIN432 metadata derivative."""
import json
from tools.data.all33_answer_units import load_jsonl
from tools.data.train432_normalize_metadata import SOURCE, OUTPUT, TAXONOMY, normalize_record, validate_records
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def verify() -> dict:
    errors=[]
    for stage in (SOURCE,OUTPUT):
        if not (stage/'manifest.json').is_file():errors.append('missing_manifest:'+str(stage))
        else:errors.extend(_verify_stage_manifest(stage))
    if errors:return {'gate':'HOLD_METADATA','errors':errors,'ready_to_train':False}
    original=load_jsonl(SOURCE/'train.jsonl');rows=load_jsonl(OUTPUT/'questions.jsonl')
    errors+=validate_records(original,rows,load_jsonl(SOURCE/'training-pairs.jsonl'),load_jsonl(OUTPUT/'pairs.jsonl'))
    expected=[change for q in original for change in normalize_record(q,TAXONOMY)[1]]
    if expected!=load_jsonl(OUTPUT/'normalization-ledger.jsonl'):errors.append('normalization_ledger_changed')
    if json.loads((OUTPUT/'topic-taxonomy.json').read_text(encoding='utf8'))!=TAXONOMY:errors.append('taxonomy_changed')
    return {'gate':'PASS_METADATA_NORMALIZED' if not errors else 'HOLD_METADATA','errors':sorted(set(errors)),
        'questions':len(rows),'original_content_preserved':not errors,'ready_to_train':False}


if __name__=='__main__':
    result=verify();print(json.dumps(result,ensure_ascii=True,indent=2));raise SystemExit(bool(result['errors']))
