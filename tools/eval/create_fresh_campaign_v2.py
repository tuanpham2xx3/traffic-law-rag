"""Create an isolated fresh-accounting campaign without changing its parent."""
from copy import deepcopy
import argparse
import json
from pathlib import Path
import shutil
import sqlite3

from tools.eval import calibrated_evidence_trial_v2 as trial


def create(source: Path, target: Path, campaign_id: str):
    source = source.resolve(); target = target.resolve()
    if target.exists():
        raise FileExistsError("fresh_campaign_exists")
    if not campaign_id or any(c in campaign_id for c in '/\\'):
        raise ValueError("fresh_campaign_identity")
    shutil.copytree(source, target)
    identity = json.loads((target / 'campaign.json').read_text(encoding='utf-8'))
    identity['campaign_id'] = campaign_id
    (target / 'campaign.json').write_text(trial._json(identity) + '\n', encoding='utf-8')
    identity_hash = trial._hash(identity)
    for manifest_path in (target / 'revisions').glob('*/manifest.json'):
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        manifest['campaign_id'] = campaign_id
        manifest['campaign_identity_sha256'] = identity_hash
        # The fresh boundary does not inherit the parent ledger lineage.
        manifest['parent_revision_id'] = None
        manifest['manifest_sha256'] = trial._manifest_hash(manifest)
        manifest_path.write_text(trial._json(manifest) + '\n', encoding='utf-8')
    db_path = target / 'attempts-v2.sqlite3'
    db_path.unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    db.executescript('''
      CREATE TABLE campaign(id INTEGER PRIMARY KEY, identity TEXT, digest TEXT, cap INTEGER);
      CREATE TABLE revisions(revision_id TEXT PRIMARY KEY, manifest TEXT);
      CREATE TABLE attempts(attempt_id TEXT PRIMARY KEY, campaign_id TEXT, revision_id TEXT, job_id TEXT, input_hash TEXT, stage TEXT, outcome TEXT, wire TEXT, UNIQUE(revision_id,job_id));
      CREATE TABLE jobs(attempt_id TEXT PRIMARY KEY, inputs TEXT, proposal TEXT, dependencies TEXT);
      CREATE TABLE final_decisions(attempt_id TEXT PRIMARY KEY, decision TEXT);
      CREATE TABLE case_records(revision_id TEXT, case_id TEXT, record TEXT, PRIMARY KEY(revision_id,case_id));
      CREATE TABLE not_run(revision_id TEXT, job_id TEXT, reason TEXT, PRIMARY KEY(revision_id,job_id));
      CREATE TABLE supersessions(older TEXT, newer TEXT, reason TEXT, PRIMARY KEY(older,newer));
      CREATE TABLE dispatch_claims(attempt_id TEXT PRIMARY KEY, claim TEXT NOT NULL);
    ''')
    db.commit(); db.close()
    return identity


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('source', type=Path); ap.add_argument('target', type=Path); ap.add_argument('campaign_id')
    print(trial._json(create(ap.parse_args().source, ap.parse_args().target, ap.parse_args().campaign_id)))
