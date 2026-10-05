"""Offline, durable six-stage shadow jobs. This module never dispatches providers.

Root contract: manifest.json, protocol.json (freeze_protocol output), calibration.json,
heldout/cases.json, source/corpus.jsonl (native source rows). Labels are never
opened. Research mode is explicitly ``ineligible_shadow_research``.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3

from tools.eval import calibrated_evidence_protocol as protocol
from tools.eval.calibrated_assessments import STAGES, VERSION as ASSESSMENT_VERSION, make_stage_input, validate_stage_result
from traffic_rag.runtime.claim_group_policy import select_groups, render_shadow, finalize_shadow
from traffic_rag.runtime.evidence_role_pack import build_role_pack
from traffic_rag.runtime.semantic_coverage import CoverageContractError

JsonObject = dict[str, object]
VERSION = 'calibrated-evidence-trial-v1'
RESEARCH_MODE = 'ineligible_shadow_research'
DEPENDENCIES = {'obligations': (), 'independent_intents': (), 'partition': (),
                'support': ('partition',), 'coverage': ('obligations', 'independent_intents'),
                'assembled_review': ('obligations', 'independent_intents', 'partition', 'support', 'coverage')}
CODE_FILES = ('tools/eval/calibrated_evidence_trial.py', 'tools/eval/calibrated_evidence_protocol.py',
              'tools/eval/calibrated_assessments.py', 'traffic_rag/runtime/claim_group_policy.py',
              'traffic_rag/runtime/evidence_role_pack.py', 'traffic_rag/runtime/query_intent_audit.py',
              'traffic_rag/runtime/proposition_review.py', 'traffic_rag/runtime/answer_completeness.py')
INPUT_FILES = ('protocol.json', 'calibration.json', 'heldout/cases.json', 'source/corpus.jsonl')


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _hash(value):
    return hashlib.sha256(_json(value).encode('utf-8')).hexdigest()


def _envelope(**values):
    return dict(version=VERSION, shadow_only=True, may_override_guard=False, promoted=False, **values)


def _keys(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise CoverageContractError('trial_schema')


class AttemptLedger:
    """Reservations survive process loss; neither duplicate records nor caps reset."""

    def __init__(self, db_path: Path, cap: int = 500):
        if type(cap) is not int or not 1 <= cap <= 500:
            raise CoverageContractError('trial_cap')
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db_path, timeout=30, isolation_level=None)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY, cap INTEGER NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS attempts (job_id TEXT PRIMARY KEY, input_hash TEXT NOT NULL, phase TEXT NOT NULL, outcome TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS jobs (job_id TEXT PRIMARY KEY, inputs TEXT NOT NULL, proposal TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS final_decisions (job_id TEXT PRIMARY KEY, decision TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS not_run (job_id TEXT PRIMARY KEY, dependency TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS campaign (id INTEGER PRIMARY KEY, manifest_hash TEXT NOT NULL)')
        self.db.execute('INSERT OR IGNORE INTO config VALUES (1, ?)', (cap,))
        if self.db.execute('SELECT cap FROM config WHERE id=1').fetchone()[0] != cap:
            self.db.close()
            raise CoverageContractError('trial_cap_drift')
        self.cap = cap

    def close(self):
        self.db.close()

    def bind_campaign(self, manifest):
        pin = _hash(manifest)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            self.db.execute('INSERT OR IGNORE INTO campaign VALUES (1,?)', (pin,))
            if self.db.execute('SELECT manifest_hash FROM campaign WHERE id=1').fetchone()[0] != pin:
                raise CoverageContractError('trial_campaign_drift')
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def reserve(self, job_id: str, input_hash: str, phase: str) -> JsonObject:
        if not isinstance(job_id, str) or not job_id or len(job_id) > 600 or not isinstance(phase, str) or not phase or len(phase) > 100:
            raise CoverageContractError('trial_identity')
        if not isinstance(input_hash, str) or len(input_hash) != 64 or any(c not in '0123456789abcdef' for c in input_hash):
            raise CoverageContractError('trial_hash')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            prior = self.db.execute('SELECT input_hash,phase FROM attempts WHERE job_id=?', (job_id,)).fetchone()
            if prior:
                if prior != (input_hash, phase):
                    raise CoverageContractError('trial_input_drift')
                created = False
            else:
                if self.db.execute('SELECT count(*) FROM attempts').fetchone()[0] >= self.cap:
                    raise CoverageContractError('trial_attempt_cap')
                self.db.execute('INSERT INTO attempts VALUES (?,?,?,NULL)', (job_id, input_hash, phase))
                created = True
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return _envelope(job_id=job_id, input_sha256=input_hash, phase=phase, new_reservation=created)

    def record(self, job_id: str, outcome: JsonObject, *, decision: JsonObject | None = None) -> JsonObject:
        """Atomically return the immutable winner, including its stored decision."""
        _keys(outcome, ('status', 'assessment', 'failure'))
        if outcome['status'] not in ('ok', 'failed'):
            raise CoverageContractError('trial_outcome')
        if outcome['status'] == 'ok':
            if not isinstance(outcome['assessment'], dict) or outcome['failure'] is not None:
                raise CoverageContractError('trial_outcome')
            clean = deepcopy(outcome)
        else:
            clean = dict(status='failed', assessment=None, failure='external_failure')
        encoded = _json(clean)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row = self.db.execute('SELECT outcome FROM attempts WHERE job_id=?', (job_id,)).fetchone()
            if row is None:
                raise CoverageContractError('trial_unreserved')
            inserted = row[0] is None
            if inserted:
                self.db.execute('UPDATE attempts SET outcome=? WHERE job_id=? AND outcome IS NULL', (encoded, job_id))
                if decision is not None:
                    self.db.execute('INSERT INTO final_decisions VALUES (?,?)', (job_id, _json(decision)))
            winning_outcome = encoded if inserted else row[0]
            winning_decision = self.db.execute('SELECT decision FROM final_decisions WHERE job_id=?', (job_id,)).fetchone()
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return _envelope(job_id=job_id, inserted=inserted, outcome=json.loads(winning_outcome),
                         decision=None if winning_decision is None else json.loads(winning_decision[0]))

    def lookup(self, job_id):
        row = self.db.execute('SELECT input_hash,phase,outcome FROM attempts WHERE job_id=?', (job_id,)).fetchone()
        return None if row is None else dict(input_sha256=row[0], phase=row[1], outcome=None if row[2] is None else json.loads(row[2]))

    def save_job(self, job_id, inputs, proposal):
        self.db.execute('INSERT OR IGNORE INTO jobs VALUES (?,?,?)', (job_id, _json(inputs), _json(proposal)))

    def job(self, job_id):
        row = self.db.execute('SELECT inputs,proposal FROM jobs WHERE job_id=?', (job_id,)).fetchone()
        if row is None:
            raise CoverageContractError('trial_lost_reservation')
        return json.loads(row[0]), json.loads(row[1])

    def summary(self) -> JsonObject:
        rows = self.db.execute('SELECT outcome FROM attempts').fetchall()
        return _envelope(cap=self.cap, reserved=len(rows), pending=sum(r[0] is None for r in rows),
                         completed=sum(r[0] is not None for r in rows), remaining=self.cap-len(rows),
                         external_measurements='unavailable')


def _read(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise CoverageContractError('trial_artifact_unavailable') from None


def _safe(root, name):
    path = root / name
    if not path.resolve().is_relative_to(root.resolve()):
        raise CoverageContractError('trial_path')
    return path


def _manifest(root, split, mode):
    manifest = _read(_safe(root, 'manifest.json'))
    _keys(manifest, ('version', 'campaign_id', 'mode', 'protocol_sha256', 'corpus_sha256', 'file_sha256', 'code_sha256', 'config'))
    if manifest['version'] != VERSION or not isinstance(manifest['campaign_id'], str) or not manifest['campaign_id'].strip() or len(manifest['campaign_id']) > 256:
        raise CoverageContractError('trial_manifest')
    expected_mode = 'protocol-independent' if mode == 'independent' else 'source-relative-research'
    if manifest['mode'] != expected_mode:
        raise CoverageContractError('trial_manifest_mode')
    config = manifest['config']
    _keys(config, ('model', 'providertransport', 'output_token_cap', 'timeout_seconds', 'max_retries'))
    if config['providertransport'] != 'Antigravity' or not isinstance(config['model'], str) or not config['model'].strip() or len(config['model']) > 256 or type(config['output_token_cap']) is not int or not 1 <= config['output_token_cap'] <= 100000 or type(config['timeout_seconds']) is not int or not 1 <= config['timeout_seconds'] <= 3600 or type(config['max_retries']) is not int or config['max_retries'] != 0:
        raise CoverageContractError('trial_config')
    _keys(manifest['file_sha256'], INPUT_FILES)
    _keys(manifest['code_sha256'], CODE_FILES)
    code_root = Path(__file__).resolve().parents[2]
    checks = [(code_root/name, sha) for name, sha in manifest['code_sha256'].items()]
    checks.extend((_safe(root, name), manifest['file_sha256'][name]) for name in ('protocol.json', 'source/corpus.jsonl', 'calibration.json' if split == 'calibration' else 'heldout/cases.json'))
    for path, sha in checks:
        try:
            if not isinstance(sha, str) or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                raise CoverageContractError('trial_frozen_file_drift')
        except OSError:
            raise CoverageContractError('trial_artifact_unavailable') from None
    return manifest


def _load(root, split, mode):
    if split not in ('calibration', 'heldout') or mode not in ('independent', RESEARCH_MODE):
        raise CoverageContractError('trial_mode')
    manifest = _manifest(root, split, mode)
    frozen = _read(root / 'protocol.json')
    _keys(frozen, ('protocol_version', 'corpus_component', 'corpus_sha256', 'actual_counts', 'expected_counts', 'strata', 'required_strata', 'missing_label_ids', 'provenance_counts', 'overlap', 'eligible_for_independent_pilot', 'human_expert_certified', 'shadow_only', 'may_override_guard', 'limits', 'stages', 'planned_attempts', 'attempt_cap', 'hashes'))
    _keys(frozen['hashes'], ('calibration_sha256', 'heldout_cases_sha256', 'labels_sha256', 'protocol_sha256'))
    if frozen.get('protocol_version') != 'calibrated-evidence-policy-v1' or frozen['limits'] != protocol.LIMITS or frozen['corpus_component'] != 'candidate5613' or frozen['human_expert_certified'] is not False:
        raise CoverageContractError('trial_freeze')
    copy = deepcopy(frozen)
    try:
        claimed = copy['hashes'].pop('protocol_sha256')
        if _hash(copy) != claimed or manifest['protocol_sha256'] != claimed or manifest['corpus_sha256'] != frozen['corpus_sha256'] or frozen['corpus_sha256'] != protocol.CORPUS_SHA256 or frozen['shadow_only'] is not True or frozen['may_override_guard'] is not False or frozen['attempt_cap'] != 500 or frozen['stages'] != 6 or frozen['planned_attempts'] != 432:
            raise CoverageContractError('trial_freeze')
        eligible = (frozen['eligible_for_independent_pilot'] is True and not frozen['missing_label_ids']
                    and frozen['provenance_counts'] == {'silver': 0, 'adjudicated': 72}
                    and not any(frozen['overlap'].values()) and frozen['strata'] == frozen['required_strata']
                    and frozen['actual_counts'] == frozen['expected_counts'] == {'calibration': 24, 'heldout': 48, 'labels': 72})
    except (KeyError, TypeError):
        raise CoverageContractError('trial_freeze') from None
    if mode == 'independent' and not eligible:
        raise CoverageContractError('trial_ineligible')
    cases = _read(root / ('calibration.json' if split == 'calibration' else 'heldout/cases.json'))
    try:
        cases = [protocol.validate_case(c) for c in cases]
    except (TypeError, ValueError):
        raise CoverageContractError('trial_cases') from None
    hash_key = 'calibration_sha256' if split == 'calibration' else 'heldout_cases_sha256'
    if len(cases) != (24 if split == 'calibration' else 48) or len({c['id'] for c in cases}) != len(cases) or any(c['split'] != split for c in cases) or _hash(sorted(cases, key=lambda c: c['id'])) != frozen['hashes'][hash_key]:
        raise CoverageContractError('trial_cases_drift')
    try:
        raw = (root / 'source/corpus.jsonl').read_bytes()
        if hashlib.sha256(raw).hexdigest() != frozen['corpus_sha256']:
            raise CoverageContractError('trial_corpus_pin')
        corpus = [json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
        by_id = {s['chunk_id']: s for s in corpus}
        if len(by_id) != len(corpus):
            raise CoverageContractError('trial_corpus_identity')
        for case in cases:
            for source in case['original_sources']:
                native = by_id.get(source['chunk_id'])
                if native is not None:
                    native = deepcopy(native)
                    start, end = native.get('page_start'), native.get('page_end')
                    if type(start) is not int or type(end) is not int or not 1 <= start <= end or end-start > 10000:
                        raise CoverageContractError('trial_source_locator')
                    native['source_pages'] = list(range(start, end+1))
                    native['source_pdf'] = None
                    native['sha256'] = hashlib.sha256(native['text'].encode('utf-8')).hexdigest()
                if native is None or any(native.get(k) != v for k, v in source.items()):
                    raise CoverageContractError('trial_source_drift')
    except CoverageContractError:
        raise
    except (OSError, UnicodeError, ValueError, KeyError, TypeError):
        raise CoverageContractError('trial_corpus') from None
    return frozen, cases


def _job_id(split, case_id, stage):
    return f'{split}:{case_id}:{stage}'


def _input(case, stage, ledger, frozen):
    prior = {}
    for upstream in DEPENDENCIES[stage]:
        row = ledger.lookup(_job_id(case['split'], case['id'], upstream))
        if row is None or row['outcome'] is None or row['outcome']['status'] != 'ok':
            return None, None, upstream
        prior[upstream] = row['outcome']['assessment']
    adapted = {k: v['legacy'] for k, v in prior.items() if k in ('obligations', 'independent_intents', 'partition')}
    pack = build_role_pack(case['original_sources'], [], [], frozen['corpus_sha256'])
    proposal = None
    if stage == 'assembled_review':
        selection = select_groups(adapted['partition'], prior['support'], prior['support']['dependencies'], pack)
        proposal = render_shadow(selection, case['draft'], prior['coverage'])
        adapted['assembled'] = {'draft': proposal['draft'], 'actual_citations': proposal['actual_citations']}
    return make_stage_input(stage, case, adapted, pack), proposal, None


def prepare_stage(root: Path, stage: str, split: str, *, mode: str = 'independent') -> JsonObject:
    root = Path(root)
    if stage not in STAGES:
        raise CoverageContractError('trial_stage')
    frozen, cases = _load(root, split, mode)
    ledger = AttemptLedger(root / 'attempts.sqlite3')
    jobs, not_run = [], []
    try:
        ledger.bind_campaign(_read(root / 'manifest.json'))
        for case in cases:
            inputs, proposal, blocked = _input(case, stage, ledger, frozen)
            job_id = _job_id(split, case['id'], stage)
            if blocked:
                ledger.db.execute('INSERT OR IGNORE INTO not_run VALUES (?,?)', (job_id, blocked))
                not_run.append(dict(job_id=job_id, status='not_run', reason='upstream_unavailable', dependency=blocked))
                continue
            reservation = ledger.reserve(job_id, inputs['input_sha256'], stage)
            if reservation['new_reservation']:
                ledger.save_job(job_id, inputs, proposal)
                jobs.append(_envelope(job_id=job_id, split=split, stage=stage, input_sha256=inputs['input_sha256'],
                                      assessment_version=ASSESSMENT_VERSION, inputs=inputs))
        return _envelope(mode=mode, eligible_for_independent_pilot=frozen['eligible_for_independent_pilot'] if mode == 'independent' else False, jobs=jobs, not_run=not_run, ledger=ledger.summary())
    finally:
        ledger.close()


def ingest_stage(root: Path, stage: str, results: list[JsonObject], *, split: str = 'calibration', mode: str = 'independent') -> JsonObject:
    root = Path(root)
    if stage not in STAGES or not isinstance(results, list):
        raise CoverageContractError('trial_stage')
    frozen, cases = _load(root, split, mode)
    by_id = {_job_id(split, c['id'], stage): c for c in cases}
    ledger = AttemptLedger(root / 'attempts.sqlite3')
    accepted, duplicates, final = 0, 0, []
    try:
        ledger.bind_campaign(_read(root / 'manifest.json'))
        for result in results:
            _keys(result, ('version', 'job_id', 'stage', 'input_sha256', 'assessment_version', 'status', 'payload', 'error'))
            if result['version'] != VERSION or result['assessment_version'] != ASSESSMENT_VERSION or result['stage'] != stage or result['status'] not in ('ok', 'failed') or not isinstance(result['job_id'], str) or result['job_id'] not in by_id:
                raise CoverageContractError('trial_result_identity')
            row = ledger.lookup(result['job_id'])
            if row is None or row['input_sha256'] != result['input_sha256'] or row['phase'] != stage:
                raise CoverageContractError('trial_result_hash')
            inputs, proposal, blocked = _input(by_id[result['job_id']], stage, ledger, frozen)
            if blocked or inputs['input_sha256'] != result['input_sha256']:
                raise CoverageContractError('trial_result_drift')
            if row['outcome'] is not None:
                recorded = ledger.record(result['job_id'], row['outcome'])
                duplicates += 1
                if recorded['decision'] is not None:
                    final.append(dict(job_id=result['job_id'], decision=recorded['decision']))
                continue
            actual_inputs, actual_proposal = ledger.job(result['job_id'])
            if actual_inputs != inputs or actual_proposal != proposal:
                raise CoverageContractError('trial_saved_input_drift')
            outcome = dict(status='failed', assessment=None, failure='external_failure')
            decision = None
            if result['status'] == 'ok':
                if result['error'] is not None:
                    raise CoverageContractError('trial_result_schema')
                try:
                    assessment = validate_stage_result(stage, result['payload'], inputs)
                    outcome = dict(status='ok', assessment=assessment, failure=None)
                    if stage == 'assembled_review':
                        decision = finalize_shadow(actual_proposal, {'assessment': assessment, 'inputs': actual_inputs})
                except (CoverageContractError, ValueError, TypeError, KeyError):
                    outcome['failure'] = 'invalid_assessment'
            recorded = ledger.record(result['job_id'], outcome, decision=decision)
            accepted += int(recorded['inserted'])
            duplicates += int(not recorded['inserted'])
            if recorded['decision'] is not None:
                final.append(dict(job_id=result['job_id'], decision=recorded['decision']))
        return _envelope(mode=mode, accepted=accepted, duplicates=duplicates, final=final, ledger=ledger.summary())
    finally:
        ledger.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'ingest', 'status'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--split', choices=('calibration', 'heldout'), default='calibration')
    parser.add_argument('--stage', choices=STAGES)
    parser.add_argument('--results', type=Path)
    parser.add_argument('--mode', choices=('independent', RESEARCH_MODE), default='independent')
    args = parser.parse_args(argv)
    if args.command == 'status':
        ledger = AttemptLedger(args.root / 'attempts.sqlite3')
        try:
            output = ledger.summary()
        finally:
            ledger.close()
    elif args.command == 'prepare':
        output = prepare_stage(args.root, args.stage, args.split, mode=args.mode)
    else:
        output = ingest_stage(args.root, args.stage, _read(args.results), split=args.split, mode=args.mode)
    print(_json(output))


if __name__ == '__main__':
    main()
