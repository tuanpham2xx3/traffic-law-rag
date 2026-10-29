"""Create-only 58+38 TRAIN-target candidate package; promotion remains locked."""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path
from typing import Any
from tokenizers import Tokenizer
from tools.data.amendment_train_labels import fact_revision

def _key(v):return " ".join(v.casefold().split()) if isinstance(v,str) else ""
def _sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def _jsonl(p):return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]

def merge_train_candidate_rows(prior_rows:list[dict[str,Any]],expansion_rows:list[dict[str,Any]],*,
                               prior_family_by_query:dict[str,str],expected_prior:int=58,
                               expected_expansion:int=38,tokenizer_sha256:str)->dict[str,Any]:
    issues=[]
    if len(prior_rows)!=expected_prior:issues.append('prior_row_count_mismatch')
    if len(expansion_rows)!=expected_expansion:issues.append('expansion_row_count_mismatch')
    prior_ids={r.get('id') for r in prior_rows};expansion_ids={r.get('id') for r in expansion_rows}
    if prior_ids&expansion_ids:issues.append('duplicate_query_id_across_sets')
    if len(prior_ids)!=len(prior_rows) or len(expansion_ids)!=len(expansion_rows):issues.append('duplicate_query_id_within_set')
    prior_families=set(prior_family_by_query.values());expansion_families={r.get('canonical_family') for r in expansion_rows}
    if prior_families&expansion_families:issues.append('cross_set_family_overlap')
    rows=[]
    for row in prior_rows:
        qid=row.get('id');negatives=row.get('verified_negatives') or [];keys=set()
        if row.get('split')!='train' or row.get('train_admitted') is not False:issues.append('prior_split_or_admission_invalid:'+str(qid))
        for n in negatives:
            if (n.get('verified_negative') is True and n.get('label')=='negative' and n.get('candidate_split')=='train'
                    and n.get('fact_revision_sha256')==row.get('fact_revision_sha256') and isinstance(n.get('pair_tokens'),int) and n['pair_tokens']<=384):
                keys.add(_key(n.get('candidate_passage_visible')))
        if len(keys)<2:issues.append('prior_negative_contract_failed:'+str(qid))
        rows.append({**row,'schema':'amendment-merged-train-candidate-row-v2','canonical_family':prior_family_by_query.get(qid),
                     'current_split':'train','target_split':'train','promotion_status':'previously_split_train_unadmitted',
                     'package_origin':'train-package-v1','train_admitted':False})
    for row in expansion_rows:
        qid=row.get('id');facts=row.get('required_facts') or []
        if row.get('fact_revision_sha256')!=fact_revision(facts):issues.append('expansion_fact_revision_mismatch:'+str(qid))
        positives=[c for c in row.get('candidates') or [] if c.get('label')=='positive']
        negatives=[c for c in row.get('candidates') or [] if c.get('label')=='negative'];keys=set()
        if len(positives)!=1:issues.append('expansion_positive_count_invalid:'+str(qid))
        for c in negatives:
            if (c.get('verified') is True and c.get('uncertain') is False and c.get('supported_fact_indexes')==[]
                    and c.get('authoring_eligible') is True and isinstance(c.get('pair_tokens'),int) and c['pair_tokens']<=384):
                keys.add(_key(c.get('passage')))
        if len(keys)<2:issues.append('expansion_negative_contract_failed:'+str(qid))
        rows.append({'schema':'amendment-merged-train-candidate-row-v2','id':qid,'query':row.get('query'),
                     'intent':row.get('intent'),'topic':row.get('topic'),'style':row.get('style'),
                     'required_facts':facts,'fact_revision_sha256':row.get('fact_revision_sha256'),
                     'canonical_family':row.get('canonical_family'),'positive':positives[0] if len(positives)==1 else None,
                     'verified_negatives':negatives,'tokenizer_sha256':tokenizer_sha256,'max_length':384,
                     'pair_mode':'query_passage','current_split':'quarantine','target_split':'train',
                     'promotion_status':'pending_independent_acceptance_and_split','package_origin':'expansion-authoring-reviewed',
                     'author':row.get('author'),'reviewer':row.get('reviewer'),'train_admitted':False})
    if any(r.get('train_admitted') is not False for r in rows):issues.append('premature_train_admission')
    passed=not issues and len(rows)==expected_prior+expected_expansion
    return {'schema':'amendment-merged-train-package-audit-v2','gate':'PASS_MERGED_TRAIN_PACKAGE_BUILD' if passed else 'STOP_NOT_MET_MERGED_TRAIN_PACKAGE_BUILD',
            'passed':passed,'rows':rows,'issues':sorted(set(issues)),'metrics':{'prior_rows':len(prior_rows),'expansion_rows':len(expansion_rows),
            'total_rows':len(rows),'unique_queries':len({r.get('id') for r in rows}),'prior_family_count':len(prior_families),
            'expansion_family_count':len(expansion_families),'cross_set_family_overlap':len(prior_families&expansion_families)},
            'admission_blockers':['independent_expansion_acceptance','authoritative_expansion_split_artifact'],
            'train_admitted':False}

def _enrich_pairs(rows,tokenizer):
    for row in rows:
        for c in row.get('candidates') or []:
            enc=tokenizer.encode(row['query'],c['passage']);c['pair_tokens']=len(enc.ids);c['max_length']=384;c['pair_mode']='query_passage'
    return rows

def export_package(*,root:Path,output:Path):
    if output.exists():raise FileExistsError('create_only_output_exists:'+str(output))
    h=root/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1';prior_dir=h/'train-package-v1'
    prior=_jsonl(prior_dir/'train.jsonl');pilot=_jsonl(h/'expansion-authoring-pilot-v3/reviewed-rows.jsonl');wave=_jsonl(h/'expansion-authoring-wave-v1/reviewed-rows.jsonl')
    split={r['chunk_id']:r for r in json.loads((root/'reports/reranker-balanced-v1/P1-split-v3/split-decisions.json').read_text(encoding='utf-8'))}
    family_by_query={r['id']:split[r['positive']['positive_chunk_id']]['canonical_family'] for r in prior}
    tok_path=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json');tok_hash=_sha(tok_path);tok=Tokenizer.from_file(str(tok_path));tok.enable_truncation(max_length=384)
    expansion=_enrich_pairs(pilot+wave,tok)
    result=merge_train_candidate_rows(prior,expansion,prior_family_by_query=family_by_query,tokenizer_sha256=tok_hash)
    if not result['passed']:raise RuntimeError(json.dumps(result,ensure_ascii=False))
    output.mkdir(parents=True);rows_path=output/'train.jsonl';rows_path.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in result['rows']),encoding='utf-8')
    audit={k:v for k,v in result.items() if k!='rows'};audit_path=output/'audit.json';audit_path.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    sources=[prior_dir/'manifest.json',prior_dir/'train.jsonl',h/'expansion-authoring-pilot-v3/manifest.json',h/'expansion-authoring-pilot-v3/reviewed-rows.jsonl',
             h/'expansion-authoring-wave-v1/manifest.json',h/'expansion-authoring-wave-v1/reviewed-rows.jsonl',root/'reports/reranker-balanced-v1/P1-split-v3/split-decisions.json',tok_path]
    manifest={'schema':'amendment-merged-train-package-manifest-v2','create_only':True,'gate':result['gate'],
              'outputs':{rows_path.name:_sha(rows_path),audit_path.name:_sha(audit_path)},'sources':{str(p.resolve()):_sha(p) for p in sources},
              'rows':96,'current_split_counts':{'train':58,'quarantine':38},'target_split':'train','train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');return audit

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--output',type=Path,required=True);a=p.parse_args();r=export_package(root=a.root.resolve(),output=a.output.resolve());print(json.dumps({'gate':r['gate'],**r['metrics'],'train_admitted':r['train_admitted']},ensure_ascii=False))
if __name__=='__main__':main()
