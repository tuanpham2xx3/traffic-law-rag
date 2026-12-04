"""Create-only independent-obligation replay. No serving behavior or Gold access."""
import argparse
import json
from pathlib import Path

from tools.eval.proposition_shadow import read, sha, write, records, valid_result
from traffic_rag.runtime import answer_completeness as contract


def prepare(root, fixture):
    if root.exists():
        raise ValueError('immutable_run_exists')
    cases = read(fixture)['cases']
    if not cases or any(not isinstance(c.get('id'),str) or not c['id'].strip() or len(c['id'])>240 for c in cases) or len({c['id'] for c in cases}) != len(cases):
        raise ValueError('duplicate_or_empty_cases')
    questions, contracts, labels = {}, [], []
    for c in cases:
        question_id = c['question_id']
        if not isinstance(question_id,str) or not question_id.strip() or len(question_id)>240:
            raise ValueError('invalid_question_id')
        q = {'question': c['question'], 'trusted_context': c.get('trusted_context', [])}
        if question_id in questions and questions[question_id] != q:
            raise ValueError('question_group_drift')
        questions[question_id] = q
        contract.query_inputs(q['question'], q['trusted_context'])
        contracts.append({**{k: c[k] for k in ('id','question_id','question','draft','cited_ids','admitted_chunks')},
                          'trusted_context': q['trusted_context']})
        if type(c['expected_complete']) is not bool or type(c['expected_obligation_count']) is not int or not 1 <= c['expected_obligation_count'] <= 16:
            raise ValueError('invalid_label')
        labels.append({k:c[k] for k in ('id','expected_complete','expected_obligation_count')})
    jobs = [{'id': qid, 'prompt': contract.extraction_prompt(**q)} for qid,q in questions.items()]
    root.mkdir(parents=True)
    write(root, 'contracts.json', contracts)
    write(root, 'labels.json', labels)
    write(root, 'extract-jobs.json', jobs)
    write(root, 'manifest.json', {'shadow_only': True,'fixture': str(fixture), 'fixture_sha256': sha(fixture),
        'pins': {n:sha(root/n) for n in ('contracts.json','labels.json','extract-jobs.json')},
        'code_pins': {str(p):sha(p) for p in (Path(__file__),Path(contract.__file__),
            Path('traffic_rag/runtime/proposition_review.py'),Path('traffic_rag/runtime/semantic_coverage.py'),
            Path('tools/eval/proposition_shadow.py'))}})
    return {'questions':len(questions),'draft_cases':len(cases),'extraction_jobs':len(jobs)}


def frozen(root):
    manifest = read(root/'manifest.json')
    if sha(Path(manifest['fixture'])) != manifest['fixture_sha256']:
        raise ValueError('fixture_drift')
    if any(sha(root/n) != h for n,h in manifest['pins'].items()):
        raise ValueError('input_drift')
    if any(sha(Path(n)) != h for n,h in manifest['code_pins'].items()):
        raise ValueError('code_drift')


def review_prepare(root):
    frozen(root)
    jobs = {j['id']:j['prompt'] for j in read(root/'extract-jobs.json')}
    results = records(root, 'extract-results.json', jobs)
    ledgers, errors, reviews = {}, [], []
    for c in read(root/'contracts.json'):
        qid = c['question_id']
        try:
            if qid not in ledgers:
                ledgers[qid] = contract.validate_obligations(valid_result(results.get(qid, {}),jobs[qid]),
                    c['question'],c['trusted_context'])
            reviews.append({'id':c['id'],'prompt':contract.review_prompt(c['question'],c['trusted_context'],
                c['draft'],c['cited_ids'],c['admitted_chunks'],ledgers[qid])})
        except (ValueError,KeyError,TypeError):
            errors.append({'id':c['id'],'error':'extraction_contract_failure'})
    write(root,'ledgers.json',ledgers)
    write(root,'extract-errors.json',errors)
    write(root,'review-jobs.json',reviews)
    write(root,'review-manifest.json',{'pins':{n:sha(root/n) for n in
        ('extract-results.json','ledgers.json','extract-errors.json','review-jobs.json')}})
    return {'valid_query_ledgers':len(ledgers),'review_jobs':len(reviews),'preparation_errors':len(errors)}


def report(root):
    frozen(root)
    if any(sha(root/n)!=h for n,h in read(root/'review-manifest.json')['pins'].items()):
        raise ValueError('review_input_drift')
    jobs = {j['id']:j['prompt'] for j in read(root/'review-jobs.json')}
    results = records(root,'review-results.json',jobs)
    ledgers = read(root/'ledgers.json')
    labels = {l['id']:l for l in read(root/'labels.json')}
    rows = []
    for c in read(root/'contracts.json'):
        label = labels[c['id']]
        row = {'id':c['id'],'question_id':c['question_id'],'expected_complete':label['expected_complete'],
               'evaluated':False,'matched':False}
        try:
            ledger = ledgers[c['question_id']]
            row['extracted_obligation_count'] = len(ledger['obligations'])
            row['extraction_count_matches'] = len(ledger['obligations']) == label['expected_obligation_count']
            checked = contract.validate_review(valid_result(results.get(c['id'],{}),jobs[c['id']]),
                c['question'],c['trusted_context'],c['draft'],c['cited_ids'],c['admitted_chunks'],ledger)
            row.update(evaluated=True,review=checked,
                matched=row['extraction_count_matches'] and checked['complete_advisory']==label['expected_complete'])
        except (ValueError,KeyError,TypeError):
            row['error'] = 'extraction_or_review_failure'
        rows.append(row)
    data={'shadow_only':True,'promoted':False,'semantic_and_extraction_truth_unverified':True,
        'total':len(rows),'question_families':len({r['question_id'] for r in rows}),
        'evaluated':sum(r['evaluated'] for r in rows),'matched':sum(r['matched'] for r in rows),
        'false_complete':sum(r['evaluated'] and not r['expected_complete'] and r['review']['complete_advisory'] for r in rows),
        'rows':rows}
    write(root,'report.json',data)
    return {k:data[k] for k in ('total','question_families','evaluated','matched','false_complete')}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['prepare','review-prepare','report'])
    p.add_argument('--dir',type=Path,default=Path('reports/final-acceptance/E1/completeness-shadow-v1'))
    p.add_argument('--fixture',type=Path,default=Path('reports/final-acceptance/E1/completeness-fixture-v1.json'))
    a=p.parse_args()
    print(json.dumps(prepare(a.dir,a.fixture) if a.stage=='prepare' else review_prepare(a.dir) if a.stage=='review-prepare' else report(a.dir)))
