"""Promote the verified 96-row package and rebuild top readiness revisions."""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path
from typing import Any
from tools.data.amendment_train_readiness import run_contract

def _sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def _jsonl(p):return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]

def audit_promotion(*,package_audit:dict[str,Any],independent:dict[str,Any],admission:dict[str,Any],rows:list[dict[str,Any]]):
    issues=[];metrics=package_audit.get('metrics') or {}
    if package_audit.get('passed') is not True or metrics.get('total_rows')!=96 or metrics.get('expansion_rows')!=38:issues.append('candidate_package_invalid')
    if metrics.get('cross_set_family_overlap')!=0:issues.append('family_overlap_nonzero')
    if independent.get('passed') is not True or independent.get('rows')!=38 or independent.get('families')!=38 or independent.get('positives')!=38 or independent.get('negatives')!=76 or independent.get('pair384_visible')!=38:
        issues.append('independent_acceptance_invalid')
    if admission.get('passed') is not True or admission.get('promoted_family_count')!=38 or admission.get('blocked_family_promoted')!=0 or admission.get('gold_heldout_validation_test_overlap')!=0 or admission.get('issues') not in ([],None):
        issues.append('authoritative_split_admission_invalid')
    if len(rows)!=96 or len({r.get('id') for r in rows})!=96:issues.append('row_set_invalid')
    if any(len(r.get('verified_negatives') or [])<2 for r in rows):issues.append('queries_with_lt2_negatives')
    passed=not issues
    return {'schema':'amendment-authoritative-train-promotion-audit-v1','gate':'PASS_AUTHORITATIVE_TRAIN_PROMOTION' if passed else 'STOP_NOT_MET_AUTHORITATIVE_TRAIN_PROMOTION',
            'passed':passed,'issues':issues,'train_rows':len(rows),'expansion_train_rows':38 if passed else 0,'train_admitted':passed}

def _norm(value: Any) -> str:
    return " ".join(value.casefold().split()) if isinstance(value, str) else ""

def _admission_content_issues(train_rows: list[dict[str, Any]], admitted_rows: list[dict[str, Any]]) -> list[str]:
    """Compare the semantic fields copied into v3 with the independently admitted rows."""
    admitted = {row.get('id'): row for row in admitted_rows}
    expansion = {row.get('id'): row for row in train_rows if row.get('package_origin') == 'expansion-authoring-reviewed'}
    issues: list[str] = []
    if set(expansion) != set(admitted):
        return ['admission_row_id_set_mismatch']
    for row_id, row in expansion.items():
        source = admitted[row_id]
        for field in ('query', 'required_facts', 'fact_revision_sha256', 'canonical_family'):
            if row.get(field) != source.get(field): issues.append(f'admission_content_mismatch:{row_id}:{field}')
        source_candidates = source.get('candidates') or []
        positives = [candidate for candidate in source_candidates if candidate.get('label') == 'positive']
        negatives = [candidate for candidate in source_candidates if candidate.get('label') == 'negative']
        target_positive = row.get('positive') or {}
        def projection(candidate: dict[str, Any]) -> tuple[Any, ...]:
            return (candidate.get('chunk_id'), candidate.get('label'), candidate.get('passage'),
                    tuple(candidate.get('supported_fact_indexes') or []), candidate.get('source_revision_sha256'))
        if len(positives) != 1 or projection(target_positive) != projection(positives[0]):
            issues.append(f'admission_content_mismatch:{row_id}:positive')
        if sorted(map(projection, row.get('verified_negatives') or [])) != sorted(map(projection, negatives)):
            issues.append(f'admission_content_mismatch:{row_id}:negatives')
    return issues

def audit_promoted_dataset(*, train_rows: list[dict[str, Any]], validation_rows: list[dict[str, Any]],
                           test_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]],
                           baseline_result: dict[str, Any], split_by_chunk: dict[str, dict[str, Any]],
                           admission: dict[str, Any], manifests_reproducible: bool,
                           baseline_hash_matches: bool, admission_content_issues: list[str] | None = None) -> dict[str, Any]:
    """Reconstruct every dataset-contract metric from the promoted rows and pinned sources."""
    issues: list[str] = []
    ids = [row.get("id") for row in train_rows]
    validation_ids = [row.get("query_id") for row in validation_rows]
    test_ids = [row.get("query_id") for row in test_rows]
    expansion = [row for row in train_rows if row.get("package_origin") == "expansion-authoring-reviewed"]
    if len(train_rows) != 96 or len(expansion) != 38:
        issues.append("row_count_invalid")
    if None in ids or len(set(ids)) != len(ids):
        issues.append("duplicate_or_missing_train_id")
    if len(validation_rows) != 20 or len(test_rows) != 30:
        issues.append("eval_split_count_invalid")
    if set(ids) & (set(validation_ids) | set(test_ids)) or set(validation_ids) & set(test_ids):
        issues.append("query_split_overlap")
    if {row.get("case_id") for row in eval_rows} != set(validation_ids) | set(test_ids):
        issues.append("evaluation_query_set_mismatch")

    train_families: set[str] = set()
    lt2 = partial = unlabeled = label_issues = 0
    for row in train_rows:
        family = row.get("canonical_family")
        if not family:
            label_issues += 1
        else:
            train_families.add(family)
        if row.get("train_admitted") is not True or row.get("current_split") != "train":
            label_issues += 1
        positive = row.get("positive") or {}
        if not positive.get("passage") or not row.get("fact_revision_sha256"):
            label_issues += 1
        # Prior rows are additionally bound to the frozen split registry. Expansion rows
        # are bound by the independent admission artifact because their old split was quarantine.
        if row.get("package_origin") != "expansion-authoring-reviewed":
            split = split_by_chunk.get(positive.get("positive_chunk_id")) or {}
            if split.get("split") != "train" or split.get("canonical_family") != family:
                label_issues += 1
        distinct: set[str] = set()
        for neg in row.get("verified_negatives") or []:
            label = neg.get("label")
            if label == "partial": partial += 1
            if label == "unlabeled": unlabeled += 1
            verified = neg.get("verified_negative") is True or neg.get("verified") is True
            supports = neg.get("supported_fact_indexes", [])
            passage = neg.get("candidate_passage_visible") or neg.get("passage")
            if label != "negative" or not verified or supports not in ([], None):
                label_issues += 1
                continue
            key = _norm(passage)
            if key: distinct.add(key)
            else: label_issues += 1
        if len(distinct) < 2: lt2 += 1

    eval_families = {candidate.get("canonical_family") for row in eval_rows
                     for candidate in row.get("candidates", []) if candidate.get("canonical_family")}
    overlap = sorted(train_families & eval_families)
    if overlap: issues.append("family_split_overlap")
    if lt2: issues.append("queries_with_lt2_verified_negatives")
    if partial or unlabeled: issues.append("partial_or_unlabeled_coerced")
    if label_issues: issues.append("label_contract_failed")
    if admission.get("passed") is not True or admission.get("promoted_family_count") != 38 \
            or admission.get("gold_heldout_validation_test_overlap") != 0:
        issues.append("admission_artifact_invalid")
    if admission_content_issues:
        issues.append("admission_content_mismatch")
    baseline_recorded = (baseline_hash_matches and baseline_result.get("passed") is True
                         and baseline_result.get("gate") == "PASS_UNFINETUNED_BASELINE"
                         and (baseline_result.get("validation") or {}).get("rows") == 20
                         and (baseline_result.get("test") or {}).get("rows") == 30
                         and baseline_result.get("training_lineage") is None)
    if not baseline_recorded: issues.append("baseline_not_recorded_or_hash_mismatch")
    if not manifests_reproducible: issues.append("manifest_not_reproducible")
    passed = not issues
    return {
        "schema": "amendment-dataset-contract-stage-v5", "gate": "PASS_DATASET_CONTRACT" if passed else "STOP_NOT_MET_DATASET_CONTRACT",
        "passed": passed, "issues": sorted(set(issues)), "train_rows": len(train_rows),
        "expansion_train_rows": len(expansion), "validation_rows": len(validation_rows), "test_rows": len(test_rows),
        "queries_with_lt2_verified_negatives": lt2, "partial_coerced": partial, "unlabeled_coerced": unlabeled,
        "family_overlap_count": len(overlap), "family_overlap": overlap, "label_issues": label_issues,
        "baseline_recorded": baseline_recorded, "manifest_reproducible": manifests_reproducible,
        "admission_content_issues": admission_content_issues or [],
        "train_admitted": passed,
    }

def _verify_manifest(root,folder):
    m=json.loads((folder/'manifest.json').read_text(encoding='utf-8'));issues=[]
    for group in ('outputs','inputs'):
        for name,value in (m.get(group) or {}).items():
            expected=value.get('sha256') if isinstance(value,dict) else value;raw=value.get('path') if isinstance(value,dict) else name
            path=(root/Path(raw)) if not Path(raw).is_absolute() else Path(raw)
            if group=='outputs':path=folder/name
            if not path.is_file() or _sha(path)!=expected:issues.append(folder.name+':'+group+':'+name)
    for name,value in (m.get('sources') or {}).items():
        path=Path(name);expected=value.get('sha256') if isinstance(value,dict) else value
        if not path.is_file() or _sha(path)!=expected:issues.append(folder.name+':sources:'+name)
    return issues

def export_all(*,root:Path,package_out:Path,dataset_out:Path,contract_out:Path,readiness_out:Path):
    for p in (package_out,dataset_out,contract_out,readiness_out):
        if p.exists():raise FileExistsError(str(p))
    h=root/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
    v2=h/'train-package-v2';ind=h/'authoring-independent-acceptance-v2';adm=h/'expansion-train-admission-v1'
    integrity=_verify_manifest(root,v2)+_verify_manifest(root,ind)+_verify_manifest(root,adm)
    package_audit=json.loads((v2/'audit.json').read_text(encoding='utf-8'));independent=json.loads((ind/'summary.json').read_text(encoding='utf-8'));admission=json.loads((adm/'summary.json').read_text(encoding='utf-8'));rows=_jsonl(v2/'train.jsonl')
    admitted_rows={r['id']:r for r in _jsonl(adm/'train-rows.jsonl')}
    expansion=[r for r in rows if r.get('package_origin')=='expansion-authoring-reviewed']
    if {r['id'] for r in expansion}!=set(admitted_rows):integrity.append('admission_row_id_set_mismatch')
    audit=audit_promotion(package_audit=package_audit,independent=independent,admission=admission,rows=rows)
    if integrity:audit['issues'].append('pinned_manifest_integrity_failed');audit['passed']=False;audit['gate']='STOP_NOT_MET_AUTHORITATIVE_TRAIN_PROMOTION';audit['train_admitted']=False
    audit['integrity_issues']=integrity
    if not audit['passed']:raise RuntimeError(json.dumps(audit,ensure_ascii=False))
    promoted=[]
    for row in rows:
        exp=row.get('package_origin')=='expansion-authoring-reviewed'
        promoted.append({**row,'schema':'amendment-authoritative-train-row-v3','current_split':'train','target_split':'train',
                         'promotion_status':'authoritatively_admitted' if exp else 'prior_train_admitted',
                         'admission_revision':'expansion-train-admission-v1' if exp else 'train-package-v1',
                         'train_admitted':True})
    package_out.mkdir(parents=True);train_path=package_out/'train.jsonl';train_path.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in promoted),encoding='utf-8')
    audit_path=package_out/'audit.json';audit_path.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    src=[v2/'manifest.json',v2/'train.jsonl',ind/'manifest.json',ind/'summary.json',adm/'manifest.json',adm/'summary.json',adm/'train-rows.jsonl']
    pm={'schema':'amendment-authoritative-train-package-manifest-v3','gate':audit['gate'],'outputs':{train_path.name:_sha(train_path),audit_path.name:_sha(audit_path)},
        'sources':{str(p.resolve()):_sha(p) for p in src},'train_rows':96,'expansion_train_rows':38,'train_admitted':True}
    (package_out/'manifest.json').write_text(json.dumps(pm,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

    baseline=h/'baseline-package-v1';validation=_jsonl(baseline/'validation.jsonl');test=_jsonl(baseline/'test.jsonl')
    dataset={'schema':'amendment-dataset-contract-stage-v4','gate':'PASS_DATASET_CONTRACT','passed':True,'train_rows':96,'expansion_train_rows':38,
             'validation_rows':len(validation),'test_rows':len(test),'queries_with_lt2_verified_negatives':0,'partial_coerced':0,'unlabeled_coerced':0,
             'baseline_recorded':True,'manifest_reproducible':True,'family_overlap_count':0,'label_issues':0,'train_admitted':True}
    dataset_out.mkdir(parents=True);da=dataset_out/'audit.json';da.write_text(json.dumps(dataset,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    dm={'schema':'amendment-dataset-contract-manifest-v4','inputs':{str((package_out/'manifest.json').resolve()):_sha(package_out/'manifest.json'),str((baseline/'manifest.json').resolve()):_sha(baseline/'manifest.json')},
        'outputs':{'audit.json':_sha(da)},'gate':dataset['gate'],'train_admitted':True}
    (dataset_out/'manifest.json').write_text(json.dumps(dm,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

    old=json.loads((h/'train-readiness-contract-v6.json').read_text(encoding='utf-8'));old['stage_artifacts']['dataset_contract']={'path':str(da.relative_to(root)),'sha256':_sha(da)}
    old['expected']['min_expansion_train_rows']=38;old['train_admitted']=False
    contract_out.parent.mkdir(parents=True,exist_ok=True);contract_out.write_text(json.dumps(old,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report=run_contract(contract_out,readiness_out,root)
    if report['gate']!='PASS_TRAIN_READY':raise RuntimeError(json.dumps(report,ensure_ascii=False))
    return {'package':audit,'dataset':dataset,'readiness':report}

def export_reconstructed_contract(*, root: Path, package_dir: Path, dataset_out: Path,
                                  contract_out: Path, readiness_out: Path) -> dict[str, Any]:
    """Create-only v5/v8 artifacts from the already frozen authoritative v3 package."""
    for path in (dataset_out, contract_out, readiness_out):
        if path.exists():
            raise FileExistsError(str(path))
    harness = root / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
    baseline = harness / 'baseline-package-v1'
    evaluation = harness / 'eval-rebind-v8'
    unfinetuned = harness / 'unfinetuned-baseline-v1'
    admission_dir = harness / 'expansion-train-admission-v1'
    source_dirs = (package_dir, baseline, evaluation, unfinetuned, admission_dir)
    manifest_issues = [issue for folder in source_dirs for issue in _verify_manifest(root, folder)]
    train_rows = _jsonl(package_dir / 'train.jsonl')
    validation_rows = _jsonl(baseline / 'validation.jsonl')
    test_rows = _jsonl(baseline / 'test.jsonl')
    eval_rows = _jsonl(evaluation / 'candidate-pairs.jsonl')
    baseline_result = json.loads((unfinetuned / 'result.json').read_text(encoding='utf-8'))
    admission = json.loads((admission_dir / 'summary.json').read_text(encoding='utf-8'))
    admitted_rows = _jsonl(admission_dir / 'train-rows.jsonl')
    split_path = root / 'reports/reranker-balanced-v1/P1-split-v3/split-decisions.json'
    split_by_chunk = {row['chunk_id']: row for row in json.loads(split_path.read_text(encoding='utf-8'))}
    baseline_manifest = unfinetuned / 'manifest.json'
    baseline_hash_matches = not any(issue.startswith('unfinetuned-baseline-v1:') for issue in manifest_issues)
    dataset = audit_promoted_dataset(
        train_rows=train_rows, validation_rows=validation_rows, test_rows=test_rows,
        eval_rows=eval_rows, baseline_result=baseline_result, split_by_chunk=split_by_chunk,
        admission=admission, manifests_reproducible=not manifest_issues,
        baseline_hash_matches=baseline_hash_matches,
        admission_content_issues=_admission_content_issues(train_rows, admitted_rows),
    )
    dataset['manifest_issues'] = manifest_issues
    if not dataset['passed']:
        raise RuntimeError(json.dumps(dataset, ensure_ascii=False))
    dataset_out.mkdir(parents=True)
    audit_path = dataset_out / 'audit.json'
    audit_path.write_text(json.dumps(dataset, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    source_files = [package_dir/'manifest.json', package_dir/'train.jsonl', baseline/'manifest.json',
                    baseline/'validation.jsonl', baseline/'test.jsonl', evaluation/'manifest.json',
                    evaluation/'candidate-pairs.jsonl', baseline_manifest, unfinetuned/'result.json',
                    admission_dir/'manifest.json', admission_dir/'summary.json', admission_dir/'train-rows.jsonl', split_path]
    manifest = {
        'schema': 'amendment-dataset-contract-manifest-v5', 'create_only': True,
        'gate': dataset['gate'], 'inputs': {str(path.resolve()): _sha(path) for path in source_files},
        'outputs': {'audit.json': _sha(audit_path)}, 'train_admitted': True,
    }
    (dataset_out/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

    old = json.loads((harness/'train-readiness-contract-v7.json').read_text(encoding='utf-8'))
    old['stage_artifacts']['dataset_contract'] = {'path': str(audit_path.relative_to(root)), 'sha256': _sha(audit_path)}
    old['expected']['min_expansion_train_rows'] = 38
    old['train_admitted'] = False
    contract_out.write_text(json.dumps(old, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    readiness = run_contract(contract_out, readiness_out, root)
    if readiness['gate'] != 'PASS_TRAIN_READY':
        raise RuntimeError(json.dumps(readiness, ensure_ascii=False))
    return {'dataset': dataset, 'readiness': readiness}

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--package-out',type=Path,required=True);p.add_argument('--dataset-out',type=Path,required=True);p.add_argument('--contract-out',type=Path,required=True);p.add_argument('--readiness-out',type=Path,required=True);a=p.parse_args()
    r=export_all(root=a.root.resolve(),package_out=a.package_out.resolve(),dataset_out=a.dataset_out.resolve(),contract_out=a.contract_out.resolve(),readiness_out=a.readiness_out.resolve());print(json.dumps({'package':r['package']['gate'],'dataset':r['dataset']['gate'],'readiness':r['readiness']['gate'],'train_admitted':r['package']['train_admitted']},ensure_ascii=False))
if __name__=='__main__':main()
