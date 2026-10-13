"""Non-mutating, exact-preimage metadata candidate migration."""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def migrate(chunks, changes):
    result = copy.deepcopy(chunks)
    index = {row['chunk_id']: row for row in result}
    for change in changes:
        row = index[change['pinned_chunk_id']]
        if (hashlib.sha256(row['text'].encode('utf-8')).hexdigest() != change['pinned_body_sha256'] or
                row['article_path'] != change['existing_article_path']):
            raise ValueError('Metadata migration preimage differs')
        row['article_path'] = change['expected_article_path'].copy()
        row['metadata_migration'] = {'old_chunk_id': row['chunk_id'], 'body_unchanged': True,
            'reason': 'source-verified wrapped reference misparsed as article heading', 'current_law_admitted': False}
    return result


def main():
    directory = ROOT / 'reports/current-law-v1'
    triage = json.loads((directory / 'target-mapping-misses-triage.json').read_text(encoding='utf-8'))
    path = ROOT / triage['corpus_path']
    if hashlib.sha256(path.read_bytes()).hexdigest() != triage['corpus_sha256']:
        raise ValueError('Corpus pin differs')
    changes = [row for row in triage['rows'] if row['classification'] == 'METADATA_GAP']
    chunks = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    candidate = migrate(chunks, changes)
    output = directory / 'metadata-migration-candidate.jsonl'
    with output.open('w', encoding='utf-8', newline='\n') as stream:
        for row in candidate:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
    manifest = {'source_sha256': triage['corpus_sha256'], 'candidate_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'changes': changes, 'changed_metadata_count': len(changes), 'body_changes': 0,
        'identity_policy': 'Preserve old chunk IDs as lineage handles; corrected article_path only in separate candidate, not promoted.',
        'current_law_admitted': False, 'live_runtime_changed': False}
    (directory / 'metadata-migration-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'metadata_changes': len(changes), 'body_changes': 0, 'promoted': False}))


if __name__ == '__main__':
    main()
