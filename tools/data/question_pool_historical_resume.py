"""Resume historical negative processing from existing 88-entry artifacts; no TRAIN admission."""
import json, hashlib
from pathlib import Path
from collections import Counter
from tools.data.question_pool_campaign import rows, digest, sha
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.question_pool_semantic_review import BoundedClient, capture, write
from tools.data.question_pool_negative_review import adjudicate_negative
from tools.data.question_pool_proposition_pilot import safe_sender
from tools.data.question_pool_gemini_repair_worker import provider_lock, POLICY
from tools.data.verify_reranker_negatives import PROMPT, accepts_negative

MODEL = 'ag/gemini-3.8-flash-high'
REVIEWER = '9router/' + MODEL

EXISTING_RESULTS = 'reports/question-pool-historical-negative-review-v1/results.json'
EXISTING_PACKETS = 'reports/question-pool-historical-negative-review-v1/packets.json'
OUT_DIR = 'reports/question-pool-historical-negative-review-resume-v1'
BUDGET_ROOT = 'reports/question-pool-semantic-review-v1'
RAW_SUBDIR = 'historical-negatives-resume-v1'


def sha_text(value):
    return hashlib.sha256(value.encode()).hexdigest()


def project(job):
    return {
        'id': job['id'],
        'query': job['query'],
        'required_facts': job['required_facts'],
        'candidate_doc_id': job['candidate_source'].get(
            'chunk_id',
            (job['candidate_source'].get('chunk_ids') or ['unknown'])[0]
        ).split('::')[0],
        'candidate_passage_visible': job['candidate_passage_visible'],
        'fact_revision_sha256': job['fact_revision_sha256'],
        'parent_positive_revision_sha256': job.get(
            'positive_repair_sha256', job.get('parent_positive_packet_sha256')
        ),
        'candidate_source_sha256': digest(job['candidate_source']),
    }


def strict_negative(packet, result):
    decision = adjudicate_negative(packet, result)
    if decision['verified_negative'] and not accepts_negative(result):
        return {**decision, 'verified_negative': False, 'label': 'unlabeled'}
    return decision


def prepare_historical(root):
    folder = root / 'reports/question-pool-historical-negative-jobs-v1'
    if errors := verify_manifest(root, folder):
        raise ValueError(errors)
    jobs = rows(folder / 'jobs.jsonl')
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    tokenizer_path = next(Path(p) for p in manifest['inputs'] if p.endswith('tokenizer.json'))
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(tokenizer_path))
    originals = {
        p['id']: p
        for p in rows(root / 'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl')
    }
    for j in jobs:
        p = originals[j['query_id']]
        assert j['parent_positive_packet_sha256'] == p['packet_sha256'] and j['query'] == p['query']
        assert j['fact_revision_sha256'] == p['fact_revision_sha256']
        assert j['required_facts'] == [f['fact'] for f in p['facts']]
        assert j['candidate_source']['split'] == 'train' and j['candidate_source']['protected'] is False
        assert j['historical_review_proof']['historical_review_verified'] is True
        assert all(sha(Path(v['path'])) == v['sha256'] for v in j['historical_review_proof'].get('proofs', []))
        capture_now = capture(tok, j['query'], j['candidate_passage_visible'])
        assert capture_now['query_complete']
        assert capture_now['positive_visible'] == j['candidate_passage_visible']
        assert capture_now['pair_tokens'] == j['pair_tokens']
        assert sha_text(j['candidate_passage_visible']) == j['candidate_visible_sha256']
        assert j['tokenizer_sha256'] == sha(tokenizer_path)
        assert digest({k: v for k, v in j.items() if k != 'packet_sha256'}) == j['packet_sha256']
    assert len(jobs) == 266 and len({j['query_id'] for j in jobs}) == 115
    return jobs, folder


def load_existing_results(root):
    path = root / EXISTING_RESULTS
    data = json.loads(path.read_text(encoding='utf-8'))
    reviews = data.get('reviews', [])
    assert len(reviews) == 88, f'Expected 88 existing entries, got {len(reviews)}'
    return reviews


def verify_existing_entry(entry, jobs, existing_packet_map):
    # Verify raw file SHA
    raw_path = Path(entry['raw'])
    actual_raw_sha = sha(raw_path)
    assert actual_raw_sha == entry['raw_sha256'], (
        f"Raw SHA mismatch for entry {entry['id']}: "
        f"stored={entry['raw_sha256']} actual={actual_raw_sha}"
    )

    # Verify request file exists
    req_path = Path(entry['request'])
    assert req_path.exists(), f'Request file missing: {req_path}'

    # Load raw data
    raw_data = json.loads(raw_path.read_text(encoding='utf-8'))
    assert 'response' in raw_data or 'ok' in raw_data, (
        f'Unexpected raw structure for {entry["id"]}'
    )

    # Verify raw ok is True
    assert raw_data.get('ok') is True, (
        f'Raw ok is not True for entry {entry["id"]}: got {raw_data.get("ok")}'
    )

    # Verify raw model matches expected MODEL
    raw_model = raw_data.get('model')
    assert raw_model == 'ag/gemini-3-flash', (
        f'Raw model mismatch for entry {entry["id"]}: expected=ag/gemini-3-flash actual={raw_model}'
    )

    # Verify reviewer matches expected value
    reviewer = entry.get('reviewer')
    assert reviewer == '9router/ag/gemini-3-flash', (
        f'Reviewer mismatch for entry {entry["id"]}: expected=9router/ag/gemini-3-flash actual={reviewer}'
    )

    # Reconstruct the batch that contained this entry using batch_ids from the entry
    batch_ids = entry.get('batch_ids', [])
    assert batch_ids, f'Missing batch_ids for entry {entry["id"]}'

    # Reconstruct ordered batch projections from existing_packet_map in original batch order
    batch_packets = []
    for bid in batch_ids:
        assert bid in existing_packet_map, (
            f'Batch member {bid} not found in packets.json for entry {entry["id"]}'
        )
        batch_packets.append(existing_packet_map[bid])

    # Reconstruct prompt and verify prompt SHA
    reconstructed_prompt = PROMPT + json.dumps(batch_packets, ensure_ascii=False)
    reconstructed_prompt_sha = sha_text(reconstructed_prompt)
    assert reconstructed_prompt_sha == entry['prompt_sha256'], (
        f'Prompt SHA mismatch for entry {entry["id"]}: '
        f'stored={entry["prompt_sha256"]} reconstructed={reconstructed_prompt_sha}'
    )

    # Verify request prompt exact match and SHA
    req_data = json.loads(req_path.read_text(encoding='utf-8'))
    req_prompt = req_data.get('prompt', '')
    assert req_prompt == reconstructed_prompt, (
        f'Request prompt mismatch for entry {entry["id"]}'
    )
    req_prompt_sha = sha_text(req_prompt)
    assert req_data.get('prompt_sha256') == req_prompt_sha, (
        f'Request prompt_sha256 field mismatch for entry {entry["id"]}: '
        f'field={req_data.get("prompt_sha256")} computed={req_prompt_sha}'
    )
    assert req_prompt_sha == entry['prompt_sha256'], (
        f'Request prompt SHA mismatch for entry {entry["id"]}: '
        f'stored={entry["prompt_sha256"]} request={req_prompt_sha}'
    )

    # Verify request file model matches ag/gemini-3-flash
    req_model = req_data.get('model')
    assert req_model == 'ag/gemini-3-flash', (
        f'Request model mismatch for entry {entry["id"]}: expected=ag/gemini-3-flash actual={req_model}'
    )

    # Verify response verdict equals entry verdict
    response = raw_data.get('response', {})
    verdicts = response.get('verdicts', []) if isinstance(response, dict) else []
    found = [v for v in verdicts if isinstance(v, dict) and v.get('id') == entry['id']]
    assert len(found) <= 1, f'Duplicate verdict ids in raw response for entry {entry["id"]}'
    raw_verdict = found[0] if len(found) == 1 else None
    assert raw_verdict == entry['verdict'], (
        f'Verdict mismatch for entry {entry["id"]}: '
        f'stored={entry["verdict"]} raw={raw_verdict}'
    )

    # Verify strict_negative decision matches stored decision
    pid = entry['id']
    packet = existing_packet_map[pid]
    recomputed_decision = strict_negative(packet, entry['verdict'])
    assert recomputed_decision == entry['decision'], (
        f'strict_negative decision mismatch for entry {pid}: '
        f'stored={entry["decision"]} recomputed={recomputed_decision}'
    )

    # Verify entry packet fact hashes match exact original packet
    stored_packet_sha = entry['packet_sha256']
    actual_packet_sha = digest(packet)
    assert stored_packet_sha == actual_packet_sha, (
        f'Packet SHA mismatch for entry {pid}: '
        f'stored={stored_packet_sha} actual={actual_packet_sha}'
    )

    # Verify no duplicate ids within the batch
    assert len(batch_ids) == len(set(batch_ids)), (
        f'Duplicate ids in batch_ids for entry {entry["id"]}: {batch_ids}'
    )


def run():
    root = Path.cwd()

    # Load existing packets first so verify_existing_entry can use them
    existing_packets_path = root / EXISTING_PACKETS
    existing_packets = json.loads(existing_packets_path.read_text(encoding='utf-8'))
    existing_packet_map = {p['id']: p for p in existing_packets}

    print('Loading and verifying existing 88 entries...', flush=True)
    existing_entries = load_existing_results(root)

    # Load jobs for verify_existing_entry
    jobs, folder = prepare_historical(root)

    # Verify no duplicate ids among existing entries
    existing_entry_ids = [e['id'] for e in existing_entries]
    assert len(existing_entry_ids) == len(set(existing_entry_ids)), (
        f'Duplicate ids found among existing entries'
    )

    for entry in existing_entries:
        verify_existing_entry(entry, jobs, existing_packet_map)
    print(f'Verified {len(existing_entries)} existing entries.', flush=True)

    existing_ids = {e['id'] for e in existing_entries}

    all_packets = [project(j) for j in jobs]

    for ep in existing_entries:
        pid = ep['id']
        assert pid in existing_packet_map, f'Existing entry {pid} not found in packets.json'
        stored_sha = ep['packet_sha256']
        actual_sha_val = digest(existing_packet_map[pid])
        assert stored_sha == actual_sha_val, (
            f'Packet SHA mismatch for {pid}: stored={stored_sha} actual={actual_sha_val}'
        )

    remaining_packets = [p for p in all_packets if p['id'] not in existing_ids]
    print(f'Remaining packets to process: {len(remaining_packets)}', flush=True)

    out = root / OUT_DIR
    out.mkdir(exist_ok=False)

    budget_root = root / BUDGET_ROOT
    raw_folder = budget_root / RAW_SUBDIR
    raw_folder.mkdir(exist_ok=False)

    old_receipts = list((root / 'reports/question-pool-semantic-review-v1').rglob('*.request.json'))

    batches = [remaining_packets[i:i + 4] for i in range(0, len(remaining_packets), 4)]

    prior = [json.loads(p.read_text(encoding='utf-8')) for p in old_receipts]
    reserve = sum(
        len((PROMPT + json.dumps(b, ensure_ascii=False)).encode()) + 8024
        for b in batches
    )
    assert len(prior) + len(batches) <= 500
    assert sum(p['reservation'] for p in prior) + reserve <= 15_000_000

    write(out / 'packets.json', all_packets)
    write(out / 'preflight.json', {
        'jobs': len(jobs),
        'queries': len({j['query_id'] for j in jobs}),
        'existing_entries': len(existing_entries),
        'remaining_packets': len(remaining_packets),
        'planned_calls': len(batches),
        'prior_calls': len(prior),
        'total_reservation': sum(p['reservation'] for p in prior) + reserve,
        'policy': POLICY,
    })

    client = BoundedClient(
        raw_folder,
        MODEL,
        budget_root=budget_root,
        send=safe_sender(raw_folder),
        policy=POLICY,
    )

    entries = list(existing_entries)

    for batch in batches:
        prompt = PROMPT + json.dumps(batch, ensure_ascii=False)
        with provider_lock(budget_root):
            raw, name = client.request(prompt)

        raw_path = raw_folder / (name + '.json')
        values = (
            raw.get('response', {}).get('verdicts', [])
            if isinstance(raw.get('response'), dict)
            else []
        )

        for p in batch:
            found = [v for v in values if isinstance(v, dict) and v.get('id') == p['id']]
            v = found[0] if len(found) == 1 else None
            entries.append({
                'id': p['id'],
                'packet_sha256': digest(p),
                'fact_revision_sha256': p['fact_revision_sha256'],
                'verdict': v,
                'decision': strict_negative(p, v),
                'reviewer': REVIEWER,
                'raw': str(raw_path),
                'raw_sha256': sha(raw_path),
                'request': str(raw_path.with_name(raw_path.stem + '.request.json')),
                'prompt_sha256': sha_text(prompt),
                'batch_ids': [item['id'] for item in batch],
            })

        write(out / 'results.json', {
            'reviews': entries,
            'train_admitted': False,
            'independent_review_pending': True,
        })

        new_count = len(entries) - len(existing_entries)
        neg_count = sum(e['decision']['verified_negative'] for e in entries)
        print(json.dumps({
            'total_reviewed': len(entries),
            'existing_preserved': len(existing_entries),
            'new_reviewed': new_count,
            'negative': neg_count,
        }), flush=True)

        if raw.get('ok') is not True:
            write(out / 'stop.json', {'reason': 'provider_failed', 'raw': str(raw_path)})
            break

    seen = {}
    by_id = {e['id']: e for e in entries}
    job_map = {j['id']: j for j in jobs}
    for e in entries:
        j = job_map.get(e['id'])
        if j and by_id.get(j['id'], {}).get('decision', {}).get('verified_negative'):
            seen.setdefault(j['query_id'], set()).add(j['candidate_visible_sha256'])

    summary = {
        'jobs': len(jobs),
        'reviewed': len(entries),
        'existing_preserved': len(existing_entries),
        'new_processed': len(entries) - len(existing_entries),
        'schema_valid': sum(e['decision']['schema_valid'] for e in entries),
        'labels': dict(Counter(e['decision']['label'] for e in entries)),
        'queries_with_two_negatives': sum(len(v) >= 2 for v in seen.values()),
        'deficit_query_ids': [
            q for q in sorted({j['query_id'] for j in jobs})
            if len(seen.get(q, set())) < 2
        ],
        'train_admitted': False,
        'independent_review_pending': True,
        'calls': len(list(raw_folder.glob('*.request.json'))),
    }
    write(out / 'summary.json', summary)

    all_raw_receipts = {}
    for p in old_receipts:
        all_raw_receipts[str(p)] = sha(p)
    for p in raw_folder.iterdir():
        if p.is_file():
            all_raw_receipts[str(p)] = sha(p)

    input_hashes = {
        str(folder / 'manifest.json'): sha(folder / 'manifest.json'),
        str(folder / 'jobs.jsonl'): sha(folder / 'jobs.jsonl'),
        str(root / EXISTING_RESULTS): sha(root / EXISTING_RESULTS),
        str(root / EXISTING_PACKETS): sha(root / EXISTING_PACKETS),
    }

    write(out / 'manifest.json', {
        'inputs': input_hashes,
        'outputs': {p.name: sha(p) for p in out.iterdir() if p.is_file()},
        'raw_receipts': all_raw_receipts,
    })

    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    run()
