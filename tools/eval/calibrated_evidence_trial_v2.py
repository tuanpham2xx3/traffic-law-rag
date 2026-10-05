"""Offline authenticated revision coordinator. No provider dispatch is implemented.

Root: campaign.json; revisions/<id>/manifest.json and revision-local pinned
protocol.json, calibration.json, heldout/cases.json, source/corpus.jsonl,
sidecars/calibration.json, sidecars/heldout.json. One root attempts-v2.sqlite3.
"""
from __future__ import annotations
from copy import deepcopy
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3

from tools.eval.calibrated_assessments import make_stage_input_v2, validate_stage_result_v2, VERSION_V2
from tools.eval.paired_evidence_assessments import (PairedReconstructionContext,
    make_paired_stage_input_v2, validate_paired_stage_result_v2, revalidate_paired_stage_result_v2)
from traffic_rag.runtime.evidence_augmentation import canonical_json, canonical_digest, validate_augmentation_sidecar
from traffic_rag.runtime.claim_group_policy import select_groups_v2, render_shadow_v2, finalize_shadow_v2
from traffic_rag.runtime.semantic_coverage import CoverageContractError
from tools.eval.calibrated_evidence_protocol import validate_case, LIMITS

VERSION = 'calibrated-evidence-trial-v2'
STAGES = ('obligations', 'independent_intents', 'partition', 'support', 'coverage', 'assembled_review')
INITIAL = STAGES[:3]
DEPENDENCIES = {s: (() if s in INITIAL else INITIAL if s in ('support','coverage') else STAGES[:5]) for s in STAGES}
CODE_ROOT = Path(__file__).resolve().parents[2]
CODE_FILES = ('tools/__init__.py', 'traffic_rag/__init__.py', 'traffic_rag/runtime/__init__.py',
 'tools/eval/calibrated_evidence_trial_v2.py', 'tools/eval/calibrated_evidence_protocol.py',
 'tools/eval/calibrated_source_projection_v2.py',
 'tools/eval/calibrated_assessments.py', 'tools/eval/paired_evidence_assessments.py',
 'traffic_rag/runtime/claim_group_policy.py', 'traffic_rag/runtime/evidence_augmentation.py',
 'traffic_rag/runtime/evidence_role_pack.py', 'traffic_rag/runtime/query_intent_audit.py',
 'traffic_rag/runtime/proposition_review.py', 'traffic_rag/runtime/answer_completeness.py',
 'traffic_rag/runtime/semantic_coverage.py', 'traffic_rag/runtime/intent_origin_correspondence.py')
LEGACY_REFERENCE = 'current-parent-legacy-reference'
_OWNERSHIP_TOKEN = object()


class _AuthenticatedUpstream(dict):
    def __init__(self, value, token):
        if token is not _OWNERSHIP_TOKEN: _fail('ownership')
        super().__init__(value)


_json = canonical_json
_hash = canonical_digest


def _fail(code):
    raise CoverageContractError('trial_v2_' + code)


def _keys(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys): _fail('schema')


def _envelope(**values):
    return dict(version=VERSION, shadow_only=True, may_override_guard=False, promoted=False,
                dispatch_eligible=False, **values)


def _manifest_hash(manifest):
    return _hash({k:v for k,v in manifest.items() if k != 'manifest_sha256'})


class RevisionAttemptLedger:
    """Atomic jobs/reservations and immutable first outcomes across revisions."""
    def __init__(self, db_path: Path, cap: int = 500):
        if type(cap) is not int or not 1 <= cap <= 500: _fail('cap')
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db_path, timeout=60, isolation_level=None)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS campaign(id INTEGER PRIMARY KEY, identity TEXT, digest TEXT, cap INTEGER);
          CREATE TABLE IF NOT EXISTS revisions(revision_id TEXT PRIMARY KEY, manifest TEXT);
          CREATE TABLE IF NOT EXISTS attempts(attempt_id TEXT PRIMARY KEY, campaign_id TEXT, revision_id TEXT, job_id TEXT, input_hash TEXT, stage TEXT, outcome TEXT, wire TEXT, UNIQUE(revision_id,job_id));
          CREATE TABLE IF NOT EXISTS jobs(attempt_id TEXT PRIMARY KEY, inputs TEXT, proposal TEXT, dependencies TEXT);
          CREATE TABLE IF NOT EXISTS final_decisions(attempt_id TEXT PRIMARY KEY, decision TEXT);
          CREATE TABLE IF NOT EXISTS case_records(revision_id TEXT, case_id TEXT, record TEXT, PRIMARY KEY(revision_id,case_id));
          CREATE TABLE IF NOT EXISTS not_run(revision_id TEXT, job_id TEXT, reason TEXT, PRIMARY KEY(revision_id,job_id));
          CREATE TABLE IF NOT EXISTS supersessions(older TEXT, newer TEXT, reason TEXT, PRIMARY KEY(older,newer));
        ''')
        self.cap = cap
        row = self.db.execute('SELECT cap FROM campaign WHERE id=1').fetchone()
        if row and row[0] != cap: self.close(); _fail('cap_drift')

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); raise

    def close(self): self.db.close()

    def bind_campaign(self, identity):
        _keys(identity, ('version','campaign_id','attempt_cap','planned_attempts','stages','protocol_sha256','corpus_sha256','split_identity_sha256'))
        if identity['version'] != VERSION or identity['attempt_cap'] != self.cap or identity['planned_attempts'] != 432 or identity['stages'] != 6 or not isinstance(identity['campaign_id'],str) or not identity['campaign_id'].strip(): _fail('campaign')
        for key in ('protocol_sha256','corpus_sha256','split_identity_sha256'):
            value=identity[key]
            if not isinstance(value,str) or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):_fail('campaign_pin')
        with self.transaction():
            self.db.execute('INSERT OR IGNORE INTO campaign VALUES(1,?,?,?)', (_json(identity),_hash(identity),self.cap))
            if self.db.execute('SELECT digest FROM campaign WHERE id=1').fetchone()[0] != _hash(identity): _fail('campaign_drift')

    def bind_revision(self, manifest):
        _keys(manifest, ('version','campaign_id','revision_id','parent_revision_id','campaign_identity_sha256','file_sha256','code_sha256','config','legacy_reference','manifest_sha256'))
        row = self.db.execute('SELECT identity,digest FROM campaign WHERE id=1').fetchone()
        if not row or manifest['campaign_identity_sha256'] != row[1] or manifest['campaign_id'] != json.loads(row[0])['campaign_id'] or manifest['version'] != VERSION or manifest['manifest_sha256'] != _manifest_hash(manifest): _fail('revision')
        with self.transaction():
            parent = manifest['parent_revision_id']
            if parent is not None and (parent == manifest['revision_id'] or not self.db.execute('SELECT 1 FROM revisions WHERE revision_id=?',(parent,)).fetchone()): _fail('revision_parent')
            self.db.execute('INSERT OR IGNORE INTO revisions VALUES(?,?)',(manifest['revision_id'],_json(manifest)))
            if self.db.execute('SELECT manifest FROM revisions WHERE revision_id=?',(manifest['revision_id'],)).fetchone()[0] != _json(manifest): _fail('revision_drift')

    def reserve(self, *, campaign_id, revision_id, job_id, input_sha256, stage, inputs, proposal, dependency_attempt_ids):
        if stage not in STAGES or inputs.get('input_sha256') != input_sha256 or not isinstance(job_id,str) or not job_id: _fail('identity')
        if not isinstance(input_sha256,str) or len(input_sha256)!=64 or any(c not in '0123456789abcdef' for c in input_sha256) or not isinstance(dependency_attempt_ids,list) or len(set(dependency_attempt_ids))!=len(dependency_attempt_ids):_fail('identity')
        with self.transaction():
            revision = self.db.execute('SELECT manifest FROM revisions WHERE revision_id=?',(revision_id,)).fetchone()
            if not revision or json.loads(revision[0])['campaign_id'] != campaign_id: _fail('revision')
            for aid in dependency_attempt_ids:
                r=self.db.execute('SELECT revision_id,outcome FROM attempts WHERE attempt_id=?',(aid,)).fetchone()
                if not r or r[0]!=revision_id or not r[1] or json.loads(r[1])['status']!='ok': _fail('dependency')
            old=self.lookup(revision_id,job_id)
            if old:
                if (old['input_sha256'],old['stage'],old['inputs'],old['proposal'],old['dependency_attempt_ids']) != (input_sha256,stage,inputs,proposal,dependency_attempt_ids): _fail('input_drift')
                return _envelope(attempt_id=old['attempt_id'],new_reservation=False)
            if self.db.execute('SELECT count(*) FROM attempts').fetchone()[0]>=self.cap: _fail('attempt_cap')
            aid=_hash([campaign_id,revision_id,job_id,input_sha256])
            self.db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?,NULL,NULL)',(aid,campaign_id,revision_id,job_id,input_sha256,stage))
            self.db.execute('INSERT INTO jobs VALUES(?,?,?,?)',(aid,_json(inputs),_json(proposal),_json(dependency_attempt_ids)))
        return _envelope(attempt_id=aid,new_reservation=True)

    def lookup(self, revision_id, job_id):
        row=self.db.execute('SELECT a.attempt_id,a.input_hash,a.stage,a.outcome,a.wire,j.inputs,j.proposal,j.dependencies,d.decision FROM attempts a JOIN jobs j USING(attempt_id) LEFT JOIN final_decisions d USING(attempt_id) WHERE a.revision_id=? AND a.job_id=?',(revision_id,job_id)).fetchone()
        if row is None: return None
        keys=('attempt_id','input_sha256','stage','outcome','wire','inputs','proposal','dependency_attempt_ids','decision')
        return {k:(json.loads(v) if i>=3 and v is not None else v) for i,(k,v) in enumerate(zip(keys,row))}

    def record(self, attempt_id, outcome, *, wire, decision=None, case_record=None):
        _keys(outcome, ('status','assessment','failure'))
        if outcome['status'] not in ('ok','failed'): _fail('outcome')
        if outcome['status']=='failed':
            outcome=dict(status='failed',assessment=None,failure='invalid_assessment' if outcome['failure']=='invalid_assessment' else 'external_failure')
            wire=None; decision=None
        elif not isinstance(outcome['assessment'],dict) or outcome['failure'] is not None or not isinstance(wire,dict): _fail('outcome')
        with self.transaction():
            row=self.db.execute('SELECT revision_id,job_id,outcome FROM attempts WHERE attempt_id=?',(attempt_id,)).fetchone()
            if not row: _fail('unreserved')
            inserted=row[2] is None
            if inserted:
                self.db.execute('UPDATE attempts SET outcome=?,wire=? WHERE attempt_id=?',(_json(outcome),_json(wire),attempt_id))
                if decision is not None: self.db.execute('INSERT INTO final_decisions VALUES(?,?)',(attempt_id,_json(decision)))
                if case_record is not None:
                    if case_record.get('record_sha256') != _hash({k:v for k,v in case_record.items() if k!='record_sha256'}) or case_record['revision_id']!=row[0]:_fail('record')
                    self.db.execute('INSERT OR IGNORE INTO case_records VALUES(?,?,?)',(row[0],case_record['case_id'],_json(case_record)))
            winner=self.lookup(row[0],row[1])
        return _envelope(inserted=inserted,attempt_id=attempt_id,outcome=winner['outcome'],decision=winner['decision'])

    def supersede(self, older_attempt_id, newer_attempt_id, reason):
        with self.transaction():
            rows=[self.db.execute('SELECT revision_id,job_id FROM attempts WHERE attempt_id=?',(a,)).fetchone() for a in (older_attempt_id,newer_attempt_id)]
            if not all(rows) or rows[0][0]==rows[1][0] or rows[0][1]!=rows[1][1] or not isinstance(reason,str) or not reason.strip(): _fail('supersession')
            self.db.execute('INSERT OR IGNORE INTO supersessions VALUES(?,?,?)',(older_attempt_id,newer_attempt_id,reason))
            if self.db.execute('SELECT reason FROM supersessions WHERE older=? AND newer=?',(older_attempt_id,newer_attempt_id)).fetchone()[0]!=reason: _fail('supersession_drift')

    def summary(self):
        rows=self.db.execute('SELECT revision_id,outcome FROM attempts').fetchall()
        revisions={r[0]:dict(reserved=0,completed=0,pending=0,failed=0) for r in rows}
        for rid,outcome in rows:
            r=revisions[rid];r['reserved']+=1;r['completed']+=int(outcome is not None);r['pending']+=int(outcome is None);r['failed']+=int(outcome is not None and json.loads(outcome)['status']=='failed')
        return _envelope(cap=self.cap,planned_attempts=432,reserved=len(rows),remaining=self.cap-len(rows),pending=sum(o is None for _,o in rows),completed=sum(o is not None for _,o in rows),revisions=revisions,supersessions=[dict(older=a,newer=b,reason=c) for a,b,c in self.db.execute('SELECT * FROM supersessions')])


def _strict_object(pairs):
    value={}
    for k,v in pairs:
        if k in value: _fail('duplicate_json_key')
        value[k]=v
    return value


def _parse(raw):
    try: return json.loads(raw,object_pairs_hook=_strict_object,parse_constant=lambda _: _fail('nonfinite'))
    except (ValueError,UnicodeError): _fail('artifact')


def _safe(root,name):
    path=Path(root)/name
    if not path.resolve().is_relative_to(Path(root).resolve()): _fail('path')
    return path


def required_code_files():
    # Fixed public closure, including Python package initialization and legacy pin metadata.
    legacy=('__init__.py','legal_candidate_verifier.py','role_aware_numeric_guard_v2.py','conditional_contradiction_guard.py','source_verification.py','legal_claims.py','legal_candidate_selector.py','legal_candidate_gate.py','role_aware_numeric_guard.py','source_manifest.json')
    return tuple(CODE_FILES)+tuple('tools/eval/frozen_legacy_v2/'+n for n in legacy)


def load_revision(root: Path, revision_id: str, split: str) -> dict:
    if split not in ('calibration','heldout') or not isinstance(revision_id,str) or not revision_id or '/' in revision_id or '\\' in revision_id or revision_id in ('.','..'): _fail('identity')
    root=Path(root); base=_safe(root,'revisions/'+revision_id)
    identity=_parse((root/'campaign.json').read_bytes()); manifest=_parse((base/'manifest.json').read_bytes())
    ledger=RevisionAttemptLedger(root/'attempts-v2.sqlite3')
    try: ledger.bind_campaign(identity);ledger.bind_revision(manifest)
    finally: ledger.close()
    if manifest['revision_id']!=revision_id or manifest['legacy_reference']!=LEGACY_REFERENCE: _fail('revision')
    selected='calibration.json' if split=='calibration' else 'heldout/cases.json'
    names=('protocol.json','source/corpus.jsonl',selected,'sidecars/'+split+'.json')
    all_files=('protocol.json','source/corpus.jsonl','calibration.json','heldout/cases.json','sidecars/calibration.json','sidecars/heldout.json')
    if set(manifest['file_sha256'])!=set(all_files) or set(manifest['code_sha256'])!=set(required_code_files()) or not isinstance(manifest['config'],dict): _fail('pins')
    for name,sha in manifest['code_sha256'].items():
        if hashlib.sha256(_safe(CODE_ROOT,name).read_bytes()).hexdigest()!=sha: _fail('code_drift')
    raw={}
    for name in names:
        raw[name]=_safe(base,name).read_bytes()
        if hashlib.sha256(raw[name]).hexdigest()!=manifest['file_sha256'][name]: _fail('file_drift')
    if identity['corpus_sha256']!=manifest['file_sha256']['source/corpus.jsonl'] or identity['protocol_sha256']!=manifest['file_sha256']['protocol.json']: _fail('campaign_pins')
    frozen=_parse(raw['protocol.json'])
    _keys(frozen,('protocol_version','corpus_component','corpus_sha256','actual_counts','expected_counts','strata','required_strata','missing_label_ids','provenance_counts','overlap','eligible_for_independent_pilot','human_expert_certified','shadow_only','may_override_guard','limits','stages','planned_attempts','attempt_cap','hashes'))
    _keys(frozen['hashes'],('calibration_sha256','heldout_cases_sha256','labels_sha256','protocol_sha256'))
    unsealed=deepcopy(frozen);claim=unsealed['hashes'].pop('protocol_sha256')
    if frozen['protocol_version']!='calibrated-evidence-policy-v1' or frozen['limits']!=LIMITS or frozen['attempt_cap']!=500 or frozen['planned_attempts']!=432 or frozen['stages']!=6 or frozen['shadow_only'] is not True or frozen['may_override_guard'] is not False or frozen['human_expert_certified'] is not False or frozen['corpus_sha256']!=identity['corpus_sha256'] or claim!=_hash(unsealed): _fail('protocol')
    split_identity={k:frozen['hashes'][k] for k in ('calibration_sha256','heldout_cases_sha256')}
    if _hash(split_identity)!=identity['split_identity_sha256']:_fail('split_identity')
    cases=[validate_case(c) for c in _parse(raw[selected])]
    hash_key='calibration_sha256' if split=='calibration' else 'heldout_cases_sha256'
    if len(cases)!=(24 if split=='calibration' else 48) or len({c['id'] for c in cases})!=len(cases) or any(c['split']!=split for c in cases) or _hash(sorted(cases,key=lambda c:c['id']))!=frozen['hashes'][hash_key]: _fail('cases')
    sidecars=_parse(raw['sidecars/'+split+'.json'])
    _keys(sidecars,[c['id'] for c in cases])
    # The returned corpus map is the authenticated required subset, not the
    # whole inventory. Unselected raw rows still undergo identity/hash checks.
    corpus={};seen=set();needed={s['chunk_id'] for c in cases for s in c['original_sources']}
    for sidecar in sidecars.values():
        additions=sidecar.get('addition_ids') if isinstance(sidecar,dict) else None
        if not isinstance(additions,list) or any(not isinstance(cid,str) or not cid.strip() for cid in additions): _fail('source_projection')
        needed.update(additions)
    from tools.eval.calibrated_source_projection_v2 import project_native_source
    for line in raw['source/corpus.jsonl'].decode('utf-8').splitlines():
        if not line.strip(): continue
        source=_parse(line)
        if not isinstance(source,dict) or not isinstance(source.get('chunk_id'),str) or not source['chunk_id'].strip(): _fail('corpus_identity')
        cid=source['chunk_id']
        if cid in seen: _fail('corpus_identity')
        seen.add(cid)
        if not isinstance(source.get('text'),str): _fail('source_hash')
        digest=hashlib.sha256(source['text'].encode('utf-8')).hexdigest()
        if 'sha256' in source and source['sha256']!=digest: _fail('source_hash')
        if cid not in needed: continue
        try: native=project_native_source(source)
        except ValueError: _fail('source_projection')
        corpus[cid]=native
    if needed-set(corpus): _fail('source_missing')
    augmentations={c['id']:validate_augmentation_sidecar(sidecars[c['id']],case_id=c['id'],original_sources=c['original_sources'],corpus_by_id=corpus,corpus_sha256=identity['corpus_sha256']) for c in cases}
    return dict(identity=identity,manifest=manifest,cases=cases,raw_sidecars=sidecars,augmentations=augmentations,corpus_by_id=corpus,corpus_sha256=identity['corpus_sha256'],split=split)


def _job_id(split,case_id,stage): return _json([split,case_id,stage])


def _context(loaded,case,prior):
    return PairedReconstructionContext(case,{k:prior[k]['legacy'] for k in INITIAL if k in prior},loaded['raw_sidecars'][case['id']],loaded['corpus_by_id'],loaded['corpus_sha256'])


def derive_reviewed_citations(partition, support, selected_segment_ids, role_pack):
    checks={c['id']:c for c in support['legacy']['checks']};groups={g['segment_id']:g for g in support['dependencies']['groups']}
    natives={s['chunk_id']:s['native_source'] for s in role_pack['sources']};out=[];visited=set()
    def add(bindings):
        for b in bindings:
            cid=b['chunk_id']
            if cid not in natives or not b['source_quote'] or b['source_quote'] not in natives[cid]['text']: _fail('citation_binding')
            if cid not in out: out.append(cid)
    def visit(sid,trail):
        if sid in trail or sid not in checks or checks[sid]['status']!='supported' or sid not in groups or groups[sid]['status']!='closed': _fail('citation_closure')
        if sid in visited:return
        visited.add(sid);add(checks[sid]['bindings']);add(groups[sid]['bindings'])
        for dep in groups[sid]['depends_on']:
            if groups.get(dep,{}).get('scope')!=groups[sid]['scope']: _fail('citation_scope')
            visit(dep,trail|{sid})
    if any(sid not in {s['id'] for s in partition['segments'] if s['kind']=='factual'} for sid in selected_segment_ids): _fail('citation_selection')
    for sid in selected_segment_ids:visit(sid,set())
    return out


def _replay(case,stage,loaded,ledger,prior):
    jid=_job_id(case['split'],case['id'],stage)
    row=ledger.lookup(loaded['manifest']['revision_id'],jid)
    if row and (row['stage']!=stage or row['inputs']['input_sha256']!=row['input_sha256'] or row['attempt_id']!=_hash([loaded['identity']['campaign_id'],loaded['manifest']['revision_id'],jid,row['input_sha256']])):_fail('attempt_identity')
    if not row or not row['outcome'] or row['outcome']['status']!='ok': return row,None
    inputs,proposal,deps,blocked=_construct(case,stage,loaded,ledger,prior)
    if blocked or inputs!=row['inputs'] or proposal!=row['proposal'] or deps!=row['dependency_attempt_ids']: _fail('saved_input_drift')
    if stage in ('support','coverage'):
        assessment=revalidate_paired_stage_result_v2(stage,row['outcome']['assessment'],row['wire'],inputs,trusted_context=_context(loaded,case,prior))
    else:
        assessment=validate_stage_result_v2(stage,row['wire'],inputs)
        if assessment!=row['outcome']['assessment']: _fail('saved_assessment_drift')
    if stage=='assembled_review' and finalize_shadow_v2(proposal,dict(assessment=assessment,inputs=inputs))!=row['decision']: _fail('decision_drift')
    return row,assessment


def _prior(case,stage,loaded,ledger):
    prior={};ids=[]
    for s in DEPENDENCIES[stage]:
        row,assessment=_replay(case,s,loaded,ledger,prior)
        if assessment is None:return prior,ids,s
        prior[s]=assessment;ids.append(row['attempt_id'])
    return prior,ids,None


def _construct(case,stage,loaded,ledger,prior=None):
    if prior is None: prior,ids,blocked=_prior(case,stage,loaded,ledger)
    else:
        ids=[];blocked=None
        for s in DEPENDENCIES[stage]:
            row=ledger.lookup(loaded['manifest']['revision_id'],_job_id(case['split'],case['id'],s))
            if s not in prior or not row:blocked=s;break
            ids.append(row['attempt_id'])
    if blocked:return None,None,ids,blocked
    aug=loaded['augmentations'][case['id']];adapted={k:prior[k]['legacy'] for k in INITIAL if k in DEPENDENCIES[stage] and k in prior};proposal=None
    if stage in ('support','coverage'):
        inputs=make_paired_stage_input_v2(stage,case,adapted,aug,trusted_context=_context(loaded,case,prior))
    else:
        pack=aug['original_pack']
        if stage=='assembled_review':
            support=prior['support']['branches']['augmented']['assessment'];coverage=prior['coverage']['branches']['augmented']['assessment'];pack=aug['augmented_pack']
            selection=select_groups_v2(adapted['partition'],support,support['dependencies'],pack)
            if not selection['selected_segment_ids']: return None,None,ids,'empty_selection'
            proposal=render_shadow_v2(selection,case['draft'],coverage)
            retained=derive_reviewed_citations(adapted['partition'],support,selection['selected_segment_ids'],pack)
            if proposal['actual_citations']!=retained:_fail('policy_citations')
            adapted['assembled']=dict(draft=proposal['draft'],actual_citations=retained)
        inputs=make_stage_input_v2(stage,case,adapted,pack)
    return inputs,proposal,ids,None


def _ledger(root,loaded):
    ledger=RevisionAttemptLedger(Path(root)/'attempts-v2.sqlite3');ledger.bind_campaign(loaded['identity']);ledger.bind_revision(loaded['manifest']);return ledger


def prepare_stage(root,revision_id,stage,split):
    if stage not in STAGES:_fail('stage')
    loaded=load_revision(root,revision_id,split);ledger=_ledger(root,loaded);jobs=[];not_run=[];waiting=[]
    try:
        selection=loaded['manifest']['config'].get('case_ids')
        if selection is not None and (not isinstance(selection,list) or len(set(selection))!=len(selection) or not set(selection)<={c['id'] for c in loaded['cases']}):_fail('case_selection')
        for case in loaded['cases']:
            if selection is not None and case['id'] not in selection:continue
            inputs,proposal,deps,blocked=_construct(case,stage,loaded,ledger);jid=_job_id(split,case['id'],stage)
            if blocked:
                upstream=ledger.lookup(revision_id,_job_id(split,case['id'],blocked)) if blocked in STAGES else None
                if blocked!='empty_selection' and (not upstream or not upstream['outcome']):
                    waiting.append(dict(job_id=jid,status='waiting',reason='upstream_pending',dependency=blocked));continue
                ledger.db.execute('INSERT OR IGNORE INTO not_run VALUES(?,?,?)',(revision_id,jid,blocked));not_run.append(dict(job_id=jid,status='not_run',reason=blocked));continue
            saved=ledger.lookup(revision_id,jid)
            if saved and saved['outcome'] and saved['outcome']['status']=='ok':
                prior,_,_=_prior(case,stage,loaded,ledger)
                _replay(case,stage,loaded,ledger,prior)
            reservation=ledger.reserve(campaign_id=loaded['identity']['campaign_id'],revision_id=revision_id,job_id=jid,input_sha256=inputs['input_sha256'],stage=stage,inputs=inputs,proposal=proposal,dependency_attempt_ids=deps)
            if reservation['new_reservation']:jobs.append(_envelope(campaign_id=loaded['identity']['campaign_id'],revision_id=revision_id,attempt_id=reservation['attempt_id'],job_id=jid,case_id=case['id'],split=split,stage=stage,input_sha256=inputs['input_sha256'],assessment_version=VERSION_V2,inputs=inputs))
        return _envelope(jobs=jobs,not_run=not_run,waiting=waiting,ledger=ledger.summary())
    finally:ledger.close()


def ingest_stage(root,revision_id,stage,results,*,split='calibration'):
    if stage not in STAGES or not isinstance(results,list):_fail('stage')
    loaded=load_revision(root,revision_id,split);ledger=_ledger(root,loaded);cases={_job_id(split,c['id'],stage):c for c in loaded['cases']};accepted=duplicates=0
    try:
        for result in results:
            _keys(result,('version','revision_id','attempt_id','job_id','stage','input_sha256','assessment_version','status','payload','error'))
            row=ledger.lookup(revision_id,result['job_id'])
            if result['version']!=VERSION or result['revision_id']!=revision_id or result['stage']!=stage or result['assessment_version']!=VERSION_V2 or result['job_id'] not in cases or not row or result['attempt_id']!=row['attempt_id'] or result['input_sha256']!=row['input_sha256'] or result['status'] not in ('ok','failed'): _fail('result_identity')
            inputs,proposal,deps,blocked=_construct(cases[result['job_id']],stage,loaded,ledger)
            if blocked or inputs!=row['inputs'] or proposal!=row['proposal'] or deps!=row['dependency_attempt_ids']:_fail('saved_input_drift')
            if row['outcome'] is not None:
                if row['outcome']['status']=='ok':
                    prior,_,_=_prior(cases[result['job_id']],stage,loaded,ledger)
                    _replay(cases[result['job_id']],stage,loaded,ledger,prior)
                duplicates+=1;continue
            outcome=dict(status='failed',assessment=None,failure='external_failure');decision=None;wire=None
            if result['status']=='ok':
                try:
                    if result['error'] is not None:_fail('result_schema')
                    if stage in ('support','coverage'):
                        prior,_,blocked=_prior(cases[result['job_id']],stage,loaded,ledger)
                        assessment=validate_paired_stage_result_v2(stage,result['payload'],inputs,trusted_context=_context(loaded,cases[result['job_id']],prior))
                    else:assessment=validate_stage_result_v2(stage,result['payload'],inputs)
                    if stage=='assembled_review':decision=finalize_shadow_v2(proposal,dict(assessment=assessment,inputs=inputs))
                    outcome=dict(status='ok',assessment=assessment,failure=None);wire=result['payload']
                except (CoverageContractError,ValueError,TypeError,KeyError):outcome['failure']='invalid_assessment'
            case_record=None
            if stage=='assembled_review':
                prior,_,_=_prior(cases[result['job_id']],stage,loaded,ledger)
                statuses={s:dict(attempt_id=r['attempt_id'],status=r['outcome']['status'] if r['outcome'] else 'pending') for s in STAGES if (r:=ledger.lookup(revision_id,_job_id(split,cases[result['job_id']]['id'],s))) is not None}
                statuses[stage]=dict(attempt_id=row['attempt_id'],status=outcome['status'])
                final=dict(status='ok',proposal=proposal,inputs=inputs,assessment=outcome['assessment'],decision=decision) if outcome['status']=='ok' else dict(status='unavailable')
                case_record=_build_record(loaded,cases[result['job_id']],prior,final,statuses)
            winner=ledger.record(row['attempt_id'],outcome,wire=wire,decision=decision,case_record=case_record);accepted+=int(winner['inserted']);duplicates+=int(not winner['inserted'])
        return _envelope(accepted=accepted,duplicates=duplicates,ledger=ledger.summary())
    finally:ledger.close()


def _legacy(adapter,case,citations,pack):
    chunks=[deepcopy(s['native_source']) for s in pack['sources']]
    for s in chunks:
        # Source identity comes from authenticated native text, never a wire pack.
        s['content_hash']=hashlib.sha256(s['text'].encode('utf-8')).hexdigest()
    return adapter(case['raw_question'],case['draft'],citations,chunks)


def materialize_case_record(case,augmentation,upstream,final,legacy_adapter):
    # Public pure constructor consumes coordinator-owned authenticated envelopes.
    if not isinstance(upstream,_AuthenticatedUpstream):_fail('ownership')
    original=case['actual_citations'];delta=augmentation['augmented_pack']['accepted_additions'];candidate=list(dict.fromkeys(original+delta));arms={}
    def arm(status,kind,answer,citations,pack,evidence,result):
        return dict(status=status,kind=kind,answer=answer,citations=citations,citation_delta=[c for c in citations if c not in original],pack_sha256=_hash(pack),pack_changed=_hash(pack)!=augmentation['original_pack_sha256'],evidence=evidence,result=result)
    for name,citations,pack in [('A0',original,augmentation['original_pack']),('A1',candidate,augmentation['augmented_pack'])]:
        try:
            raw_native=_legacy(legacy_adapter,case,citations,pack)
            if raw_native.get('referenceLabel')!=LEGACY_REFERENCE or raw_native.get('historicalParity') is not False or raw_native.get('shadowOnly') is not True or raw_native.get('noOverride') is not True:_fail('legacy_envelope')
            native=dict(reference=LEGACY_REFERENCE,historical_parity=False,shadow_only=True,may_override_guard=False,promoted=False,passed=raw_native['passed'],report=raw_native['report'],numeric_report=raw_native['numericReport'],source_pack_sha256=raw_native['sourcePackHash'],query_sha256=raw_native['queryHash'],draft_sha256=raw_native['draftHash'],citation_sha256=raw_native['citationHash'])
            status='ok' if native['report'].get('verdict')=='passed' else 'failed'
            arms[name]=arm(status,'legacy_hard_gate',case['draft'],citations,pack,dict(reference=LEGACY_REFERENCE,original_citations=original,candidate_citations=candidate,citation_delta=delta),native)
        except (ValueError,TypeError,KeyError):arms[name]=arm('failed','legacy_hard_gate',case['draft'],citations,pack,dict(reference=LEGACY_REFERENCE),dict(failure='legacy_input_invalid'))
    if all(s in upstream for s in ('partition','support','coverage')):
        support=upstream['support']['branches']['augmented']['assessment'];coverage=upstream['coverage']['branches']['augmented']['assessment'];partition=upstream['partition']['legacy'];pack=augmentation['augmented_pack']
        selection=select_groups_v2(partition,support,support['dependencies'],pack)
        factual=[s['id'] for s in partition['segments'] if s['kind']=='factual']
        supported=bool(factual) and set(selection['selected_segment_ids'])==set(factual)
        whole=supported and pack['structural_status']=='pass' and coverage['all_requests_answered']
        arms['A2']=arm('ok' if whole else 'unresolved','whole_semantic_advisory',case['draft'],candidate,pack,dict(claim_support=support,native_fact_coverage=coverage['coverage'],all_requests_answered=coverage['all_requests_answered'],all_requests_handled=coverage['all_requests_handled'],formal_proof=False),dict(accepted_advisory=whole))
    else:arms['A2']=arm('not_run','whole_semantic_advisory',case['draft'],candidate,augmentation['augmented_pack'],dict(unavailable='upstream'),None)
    if final and final.get('status')=='ok':
        proposal=final['proposal'];decision=final['decision'];arms['A3']=arm('ok' if decision['disposition']=='partial_advisory' else 'unresolved','selective_semantic_advisory',proposal['draft'],proposal['actual_citations'],augmentation['augmented_pack'],dict(proposal=proposal,inputs=final['inputs'],assessment=final['assessment'],formal_proof=False),decision)
    else:arms['A3']=arm('not_run' if not final else 'unresolved','selective_semantic_advisory',None,[],augmentation['augmented_pack'],dict(unavailable='final_review'),None)
    return arms


def _build_record(loaded,case,upstream,final,attempts):
    from tools.eval.frozen_legacy_v2 import evaluate_legacy_reference
    aug=loaded['augmentations'][case['id']]
    pins=dict(original_case_sha256=_hash(case),query_sha256=_hash(dict(question=case['raw_question'],context=case['context'])),draft_sha256=hashlib.sha256(case['draft'].encode()).hexdigest(),corpus_sha256=loaded['corpus_sha256'],raw_sidecar_sha256=_hash(loaded['raw_sidecars'][case['id']]),raw_sidecar_file_sha256=loaded['manifest']['file_sha256']['sidecars/'+case['split']+'.json'],original_pack_sha256=aug['original_pack_sha256'],augmented_pack_sha256=aug['augmented_pack_sha256'],revision_manifest_sha256=loaded['manifest']['manifest_sha256'],native_ledger_sha256={s:_hash(upstream[s]['legacy']) if s in upstream else None for s in INITIAL})
    record=dict(version=VERSION,campaign_id=loaded['identity']['campaign_id'],revision_id=loaded['manifest']['revision_id'],case_id=case['id'],split=case['split'],pins=pins,stage_attempts=attempts,arms=materialize_case_record(case,aug,_AuthenticatedUpstream(upstream,_OWNERSHIP_TOKEN),final,evaluate_legacy_reference));record['record_sha256']=_hash(record)
    return record


def read_case_record(root,revision_id,case_id):
    ledger=RevisionAttemptLedger(Path(root)/'attempts-v2.sqlite3')
    try:
        # Determine split only from reserved canonical jobs, then authenticate files.
        splits={json.loads(j)[0] for (j,) in ledger.db.execute('SELECT job_id FROM attempts WHERE revision_id=?',(revision_id,)) if json.loads(j)[1]==case_id}
        if len(splits)>1:_fail('case_identity')
        if splits:
            split=splits.pop();loaded=load_revision(root,revision_id,split);case=next((c for c in loaded['cases'] if c['id']==case_id),None)
        else:
            case=None
            for split in ('calibration','heldout'):
                loaded=load_revision(root,revision_id,split)
                case=next((c for c in loaded['cases'] if c['id']==case_id),None)
                if case is not None:break
        if case is None:_fail('case_identity')
        upstream={};attempts={};final=None
        for stage in STAGES:
            row,assessment=_replay(case,stage,loaded,ledger,upstream)
            attempts[stage]=dict(attempt_id=row['attempt_id'] if row else None,status=row['outcome']['status'] if row and row['outcome'] else 'pending' if row else 'not_run')
            if assessment is not None:
                upstream[stage]=assessment
                if stage=='assembled_review':final=dict(status='ok',proposal=row['proposal'],inputs=row['inputs'],assessment=assessment,decision=row['decision'])
            elif stage=='assembled_review' and row:final=dict(status='unavailable')
        record=_build_record(loaded,case,upstream,final,attempts)
        not_run=ledger.db.execute('SELECT reason FROM not_run WHERE revision_id=? AND job_id=?',(revision_id,_job_id(split,case_id,'assembled_review'))).fetchone()
        # A blocked final cannot seal a snapshot while independent reserved work
        # is still pending, or while another initial/paired job may be prepared.
        terminal=attempts['assembled_review']['status'] in ('ok','failed') or bool(not_run and all(attempts[s]['status'] in ('ok','failed') for s in STAGES[:5]))
        with ledger.transaction():
            saved=ledger.db.execute('SELECT record FROM case_records WHERE revision_id=? AND case_id=?',(revision_id,case_id)).fetchone()
            if saved and _parse(saved[0])!=record:_fail('record_drift')
            if not saved and terminal:ledger.db.execute('INSERT INTO case_records VALUES(?,?,?)',(revision_id,case_id,_json(record)))
        return record
    finally:ledger.close()
