"""One source-closure development replay; cached original planner, no Gold in prompts."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.semantic_coverage import assessor_prompt, evidence_payload, validate_plan

CASE = 'gqv2_mh_license_points_restore_motorbike'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def prepare(output, candidate, original):
    if output.exists():
        raise ValueError('replay_directory_already_used')
    corpus = candidate / 'corpus_v1_chunks.candidate.jsonl'
    raw = corpus.read_bytes()
    correction = read(candidate / 'correction_manifest.json')
    if hashlib.sha256(raw).hexdigest() != correction['candidate_corpus_sha256']:
        raise ValueError('candidate_corpus_drift')
    closure = read(candidate / 'reference-closure.json')
    if closure['input_hashes']['corpus'] != correction['candidate_corpus_sha256']:
        raise ValueError('closure_corpus_drift')
    by_id = {c['chunk_id']: c for c in (json.loads(l) for l in raw.decode('utf-8').splitlines() if l.strip())}
    question = next(q for q in read(original / 'questions.json') if q['id'] == CASE)
    pack = next(p for p in read(original / 'packs.json') if p['case_id'] == CASE and p['variant'] == 'per_aspect')
    plan = validate_plan(pack['plan'], question['question'])
    admitted = []
    for node in closure['nodes']:
        c = by_id[node['chunk_id']]
        if 'sha256:' + hashlib.sha256(c['text'].encode()).hexdigest() != node['source_body_sha256']:
            raise ValueError('closure_node_drift')
        admitted.append(c)
    job_id = CASE + ':per_aspect'
    output.mkdir(parents=True)
    data = {'questions.json': [question], 'planner-failures.json': [],
        'packs.json': [{'id': job_id, 'case_id': CASE, 'variant': 'per_aspect', 'plan': plan,
                        'sources': evidence_payload(admitted), 'pool_ids': [c['chunk_id'] for c in admitted]}],
        'assessor-jobs.json': [{'id': job_id, 'prompt': assessor_prompt(question['question'], plan, admitted)}],
        'corpus-manifest.json': {'sha256': hashlib.sha256(raw).hexdigest(), 'shadow_only': True,
            'source_closure_not_semantic_support': True, 'original_planner_reused': True,
            'source_count': len(admitted), 'assessment_max_sources': 32,
            'correction_id': correction['correction_id'], 'not_unseen_holdout': True}}
    for name, value in data.items():
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'jobs': 1, 'source_count': len(admitted), 'cached_planner': True}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dir', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--original', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.dir, args.candidate, args.original)
