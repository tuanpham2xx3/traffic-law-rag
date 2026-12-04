"""Read-only verification: exact witnesses do not authorize TRAIN authoring."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def verify_witness(row):
    path=Path(row['target_source_md'])
    if not path.is_absolute(): path=ROOT/'data/laws/unified37/v1'/path
    data=path.read_bytes(); text=data.decode('utf-8-sig')
    start=row['target_char_start']; end=row['target_char_end']
    errors=[]
    if not 0<=start<end<=len(text): errors.append('target_bounds_invalid')
    quote=text[start:end]
    if sha_bytes(data)!=row['target_source_sha256']: errors.append('target_source_hash_mismatch')
    if quote!=row['exact_target_article_scope']: errors.append('target_quote_mismatch')
    expected=row.get('target_quote_sha256',row.get('target_raw_quote_sha256'))
    if sha_bytes(quote.encode())!=expected: errors.append('target_quote_hash_mismatch')
    if row.get('authoring_authorized') is not False: errors.append('witness_must_not_grant_authoring')
    return errors


def main():
    errors=[]; total=0
    for name in ('missing12-decree-target-witnesses-v1','missing12-circular-target-witnesses-v1'):
        stage=ROOT/'reports'/name
        errors+=_verify_stage_manifest(stage)
        for row in load_jsonl(stage/'target-article-witnesses.jsonl'):
            total+=1
            errors += [name+':'+row['target_family']+':'+e for e in verify_witness(row)]
        summary=json.loads((stage/'summary.json').read_text(encoding='utf-8'))
        if summary['authoring_authorized']!=0 or summary['train_admissions']!=0:
            errors.append(name+':unexpected_admission')
    print(json.dumps(dict(gate='PASS_EXACT_WITNESSES_ONLY' if not errors else 'FAIL',
                         witnesses=total,errors=errors,authoring_authorized=0),ensure_ascii=True))
    raise SystemExit(bool(errors))


if __name__=='__main__':main()
