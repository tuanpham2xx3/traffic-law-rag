"""Read-only reconstruction of draft-question and independent review acceptance."""
import hashlib
import json
from pathlib import Path

from tools.data.amendment_question_worker import validate_case

H = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')


def audit(lines, reviews, eligible, tokenizer):
    issues=[];by_id={r['id']:r for r in reviews};seen=set()
    if not lines:
        issues.append('empty_question_wave')
    if len(by_id)!=len(reviews) or len(reviews)!=len(lines):
        issues.append('review_set_mismatch')
    for raw in lines:
        row=json.loads(raw);case=row['case'];packet=row['packet'];identifier=case['id']
        if identifier in seen:issues.append('duplicate_question_id')
        seen.add(identifier)
        review=by_id.get(identifier,{})
        if review.get('raw_row_sha256')!=hashlib.sha256(raw).hexdigest():issues.append('review_row_hash_mismatch')
        fact_bytes=json.dumps(case['required_facts'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
        if review.get('fact_sha256')!=hashlib.sha256(fact_bytes).hexdigest():issues.append('review_fact_hash_mismatch')
        reviewer_valid=(review.get('reviewer')=='Codex subagent' or
                        (review.get('reviewer')=='Codex' and review.get('reviewer_agent')=='/root'))
        if review.get('verdict')!='PASS' or not review.get('reasons') or not reviewer_valid:
            issues.append('semantic_review_missing_or_failed')
        if packet['canonical_family'] not in eligible:issues.append('family_not_authoring_eligible')
        pair_issues,visible=validate_case(packet,case,tokenizer)
        issues.extend(pair_issues)
        if row['source_visible']!=visible:issues.append('visible_passage_mismatch')
        if review.get('source_passage_sha256')!=hashlib.sha256(visible.encode()).hexdigest():
            issues.append('review_passage_hash_mismatch')
        if row.get('train_admitted') is not False:issues.append('premature_train_admission')
    if set(by_id)!=seen:issues.append('review_id_set_mismatch')
    return {'gate':'PASS_SOURCE_RELATIVE_QUESTION_PILOT' if not issues else 'STOP_NOT_MET_QUESTION_PILOT',
            'passed':not issues,'questions':len(lines),'issues':sorted(set(issues)),
            'train_admitted':False,'negative_review_complete':False,'current_law_certified':False}


def run(root,output,*,draft_name='source-relative-question-codex-v1',
        review_name='source-relative-question-independent-review-v1'):
    if output.exists():raise FileExistsError(output)
    from tokenizers import Tokenizer
    from tools.data.amendment_train_promotion import _verify_manifest
    draft=root/H/draft_name
    independent=root/H/review_name
    scope=root/H/'source-relative-authoring-eligibility-v2'
    for folder in (draft,independent,scope):
        errors=_verify_manifest(root,folder)
        if errors:raise ValueError(errors)
    tokenizer_path=next(Path(p) for p in json.loads((draft/'manifest.json').read_text(encoding='utf-8'))['inputs']
                        if p.endswith('tokenizer.json'))
    tokenizer=Tokenizer.from_file(str(tokenizer_path));tokenizer.enable_truncation(max_length=384,strategy='longest_first')
    review_path=independent/'reviews.jsonl';source=draft/'questions.jsonl'
    eligible_path=scope/'eligible-authoring-families.jsonl'
    load=lambda p:[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
    result=audit(source.read_bytes().splitlines(),load(review_path),{r['canonical_family'] for r in load(eligible_path)},tokenizer)
    if not result['passed']:raise ValueError(result)
    output.mkdir(parents=True)
    (output/'summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    manifest={'inputs':{str(p.resolve()):sha(p) for p in (source,review_path,eligible_path,tokenizer_path)},
              'outputs':{'summary.json':sha(output/'summary.json')},'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return result


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--draft',default='source-relative-question-codex-v1')
    p.add_argument('--review',default='source-relative-question-independent-review-v1');a=p.parse_args()
    print(json.dumps(run(Path(__file__).resolve().parents[2],a.output.resolve(),draft_name=a.draft,review_name=a.review)))
