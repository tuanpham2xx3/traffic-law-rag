"""Create a new AI-only child from an existing, ledger-bound frozen revision.

Never resets a campaign, opens a ledger for writing, or dispatches a provider.
Existing target directories are an error, including incomplete prior runs.
"""
from copy import deepcopy
import argparse
import hashlib
from pathlib import Path
import sqlite3

from tools.eval import calibrated_evidence_trial_v2 as trial

ARTIFACTS = {'protocol.json', 'calibration.json', 'heldout/cases.json',
             'source/corpus.jsonl', 'sidecars/calibration.json', 'sidecars/heldout.json'}


def _revision_name(value):
    if not isinstance(value, str) or not value or value in ('.', '..') or any(c in value for c in '/\\:'):
        raise ValueError('exploratory_revision_identity')
    return value


def create_exploratory_revision(root, *, parent_revision_id='v1-import', revision_id='ai-only-native-v2'):
    """Copy exact artifacts, repin current code, and leave ledger binding to caller."""
    root = Path(root).resolve()
    parent_revision_id = _revision_name(parent_revision_id)
    revision_id = _revision_name(revision_id)
    if parent_revision_id == revision_id:
        raise ValueError('exploratory_revision_identity')
    parent = trial._safe(root, 'revisions/'+parent_revision_id)
    target = trial._safe(root, 'revisions/'+revision_id)
    if target.exists():
        raise FileExistsError('exploratory_revision_exists')
    identity = trial._parse((root/'campaign.json').read_bytes())
    manifest = trial._parse((parent/'manifest.json').read_bytes())
    if (manifest.get('revision_id') != parent_revision_id
        or manifest.get('campaign_id') != identity.get('campaign_id')
        or manifest.get('campaign_identity_sha256') != trial._hash(identity)
        or manifest.get('manifest_sha256') != trial._manifest_hash(manifest)
        or manifest.get('legacy_reference') != trial.LEGACY_REFERENCE
        or manifest.get('version') != trial.VERSION
        or identity.get('version') != trial.VERSION
        or identity.get('attempt_cap') != 500):
        raise ValueError('exploratory_parent_identity')
    ledger_path = root/'attempts-v2.sqlite3'
    if not ledger_path.is_file():
        raise ValueError('exploratory_bound_campaign_required')
    with sqlite3.connect(ledger_path.as_uri()+'?mode=ro', uri=True) as db:
        bound = db.execute('SELECT identity,digest,cap FROM campaign WHERE id=1').fetchone()
        revision = db.execute('SELECT manifest FROM revisions WHERE revision_id=?', (parent_revision_id,)).fetchone()
    if (not bound or bound != (trial._json(identity), trial._hash(identity), identity['attempt_cap'])
        or not revision or revision[0] != trial._json(manifest)):
        raise ValueError('exploratory_bound_campaign_required')
    if set(manifest.get('file_sha256', {})) != ARTIFACTS:
        raise ValueError('exploratory_artifact_pins')
    for name, pin in manifest['file_sha256'].items():
        if hashlib.sha256(trial._safe(parent, name).read_bytes()).hexdigest() != pin:
            raise ValueError('exploratory_artifact_drift')
    if (manifest['file_sha256']['source/corpus.jsonl'] != identity['corpus_sha256']
        or manifest['file_sha256']['protocol.json'] != identity['protocol_sha256']):
        raise ValueError('exploratory_artifact_pins')
    # Snapshot everything first; reject symlink traversal and preserve optional
    # archived labels or other artifacts without inventing fresh evidence.
    copies = {}
    for path in parent.rglob('*'):
        if path.is_symlink() or not path.resolve().is_relative_to(parent.resolve()):
            raise ValueError('exploratory_artifact_path')
        if path.is_file() and path != parent/'manifest.json':
            copies[path.relative_to(parent)] = path.read_bytes()
    for name, pin in manifest['file_sha256'].items():
        if hashlib.sha256(copies[Path(name)]).hexdigest() != pin:
            raise ValueError('exploratory_artifact_drift')
    child = deepcopy(manifest)
    child.update(revision_id=revision_id, parent_revision_id=parent_revision_id,
        code_sha256={name: hashlib.sha256((trial.CODE_ROOT/name).read_bytes()).hexdigest()
                     for name in trial.required_code_files()})
    child['config'].update(ai_only=True, dispatch_eligible=False, formal=False)
    child['manifest_sha256'] = trial._manifest_hash(child)
    target.mkdir()  # Atomic refusal of a racing or existing target.
    for name, raw in copies.items():
        destination = target/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('xb') as handle:
            handle.write(raw)
    with (target/'manifest.json').open('xb') as handle:
        handle.write((trial._json(child)+'\n').encode('utf-8'))
    return child


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    result = create_exploratory_revision(args.root)
    print(trial._json({key: result[key] for key in ('campaign_id', 'revision_id', 'parent_revision_id')}))


if __name__ == '__main__':
    main()
