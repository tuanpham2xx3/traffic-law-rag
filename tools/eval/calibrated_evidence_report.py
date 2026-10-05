"""Offline paired reporting. Labels are opened only here, never in model jobs.

Controller contract: labels.json contains the exact frozen 72 protocol labels.
Optional paired_arms.json is {version, labels_sha256, rows}; rows have case_id,
arm (A0/A1/A2), pins, status, rendered, provenance. Pins contain canonical case,
original draft, query, protocol, corpus and manifest hashes. Provenance has
assessment_file and assessment_sha256; that controller artifact contains
{row, inputs, payload, role_pack, prior}. The row excludes provenance; actual
Task4 assembled-review inputs are rebuilt and its raw payload revalidated.
A0/A1 use legacy support and coverage flags; A2 uses semantic advisory flags.
A0 is original legacy; A1 augmented legacy;
A2 augmented semantic. These assessments are NOT produced by the current trial
coordinator and remain unavailable until explicitly supplied. A3 is read only
from the coordinator's immutable SQLite jobs/outcomes/final_decisions.

Rendered records: draft, original_draft_sha256, accepted (bool), disposition,
assertion_spans [{original_start,original_end,rendered_start,rendered_end}],
actual_citations. Offsets are half-open Unicode characters; no fuzzy matching.
Optional citation_labels.json has {labels_sha256, rows}, rows with case_id and
semantic_citations [{assertion_index,chunk_id,status:supported|contradicted|unknown}].
These are independent citation annotations, not generated support votes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sqlite3

from tools.eval import calibrated_evidence_protocol as protocol
from tools.eval import calibrated_evidence_trial as trial
from traffic_rag.runtime.claim_group_policy import finalize_shadow, SEPARATOR
from traffic_rag.runtime.evidence_role_pack import build_role_pack

VERSION = 'calibrated-evidence-report-v1'
ARMS = ('A0', 'A1', 'A2', 'A3')


def _hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def _text_hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _wilson(successes, total):
    if not total:
        return dict(method='Wilson score, two-sided 95%', successes=successes, total=0, lower=None, upper=None)
    z = 1.959963984540054; p = successes / total
    denominator = 1 + z*z/total
    middle = (p + z*z/(2*total))/denominator
    radius = z*math.sqrt(p*(1-p)/total + z*z/(4*total*total))/denominator
    return dict(method='Wilson score, two-sided 95%', successes=successes, total=total,
                lower=max(0., middle-radius), upper=min(1., middle+radius))


def score_assertions(rendered: dict, label: dict) -> dict:
    """Score explicit original/rendered spans against independent assertion labels."""
    assertions = label['assertions']; draft = rendered.get('draft', '')
    accepted = rendered.get('accepted') is True
    unknown_disposition = rendered.get('disposition') in ('unresolved','technical_error','partial_pending_review') and accepted
    mappings = rendered.get('assertion_spans', [])
    found = set(); uncertain = set(); invalid = 0; occupied = []; labeled_output = []
    for span in mappings:
        keys = ('original_start', 'original_end', 'rendered_start', 'rendered_end')
        if not isinstance(span, dict) or any(type(span.get(k)) is not int for k in keys):
            invalid += 1; continue
        start, end, rstart, rend = (span[k] for k in keys)
        if not (0 <= start < end and 0 <= rstart < rend <= len(draft) and end-start == rend-rstart) or any(rstart < b and a < rend for a, b in occupied):
            invalid += 1; continue
        occupied.append((rstart, rend)); intersects = []
        for index, assertion in enumerate(assertions):
            a, b = max(start, assertion['start']), min(end, assertion['end'])
            if a >= b:
                continue
            intersects.append(index)
            labeled_output.append((rstart+a-start, rstart+b-start))
            expected = assertion['text'][a-assertion['start']:b-assertion['start']]
            if draft[rstart+a-start:rstart+b-start] != expected:
                uncertain.add(index)
            elif a == assertion['start'] and b == assertion['end']:
                found.add(index)
            else:
                # A fragment of a wrong assertion is still unsafe acceptance;
                # fragments of supported assertions cannot establish full support.
                if assertion['status'] != 'supported':
                    found.add(index)
                else:
                    uncertain.add(index)
        if not intersects:
            invalid += 1
    # Unmapped non-whitespace output cannot acquire correctness by omission.
    if accepted and any(not c.isspace() and not any(a <= i < b for a, b in labeled_output) for i, c in enumerate(draft)):
        invalid += 1
    confusion = dict(true_accept=0, false_accept=0, true_reject=0, false_reject=0, unresolved=0)
    accepted_indices = set(); rows = []
    for index, assertion in enumerate(assertions):
        if accepted and (index in uncertain or invalid or unknown_disposition):
            prediction = 'unresolved'; confusion['unresolved'] += 1
        else:
            prediction = 'accepted' if accepted and index in found else 'rejected'
            if prediction == 'accepted':
                accepted_indices.add(index)
            supported = assertion['status'] == 'supported'
            key = ('true_accept' if supported else 'false_accept') if prediction == 'accepted' else ('false_reject' if supported else 'true_reject')
            confusion[key] += 1
        rows.append(dict(assertion_index=index, status=assertion['status'], prediction=prediction))
    # Known unsafe mappings remain wrong accepts even when other output is unmapped.
    for index in found:
        if accepted and assertions[index]['status'] != 'supported' and rows[index]['prediction'] == 'unresolved':
            confusion['unresolved'] -= 1; confusion['false_accept'] += 1
            rows[index]['prediction'] = 'accepted'; accepted_indices.add(index)
    intents = label['requested_intents']
    covered = sum(i['coverage'] == 'covered' and bool(i['assertion_indices']) and all(n in accepted_indices and assertions[n]['status'] == 'supported' for n in i['assertion_indices']) for i in intents)
    citations = set(rendered.get('actual_citations', []))
    expected_ids = {s['chunk_id'] for i in accepted_indices for s in assertions[i].get('source_spans', [])}
    annotations = label.get('semantic_citations')
    semantic = dict(status='unavailable', supported=0, total=0)
    if annotations is not None:
        applicable = [a for a in annotations if a['assertion_index'] in accepted_indices and a['chunk_id'] in citations]
        semantic = dict(status='independently_labeled', supported=sum(a['status'] == 'supported' for a in applicable), total=len(applicable))
    return dict(assertions=rows, confusion=confusion, correct_accept=confusion['true_accept'],
                wrong_accept=confusion['false_accept'], unresolved=max(confusion['unresolved'], int(invalid > 0)),
                useful_supported=len([i for i in accepted_indices if assertions[i]['status'] == 'supported']),
                intent_coverage=dict(covered=covered, total=len(intents), ratio=covered/len(intents) if intents else None),
                citation_metrics=dict(semantic=semantic, historical_exact_id=dict(matched=len(citations & expected_ids), expected=len(expected_ids), cited=len(citations))))


def _stratum(label):
    statuses = {a['status'] for a in label['assertions']}
    return 'contradicted' if 'contradicted' in statuses else 'insufficient' if 'insufficient' in statuses else 'supported'


def _matched(rows, pins):
    return set(rows) == set(ARMS) and all(row.get('pins') == pins for row in rows.values())


def _evaluate_cases(cases, labels, paired, frozen):
    summaries = {}
    provenance = {kind: dict(cases=0, arms={}) for kind in ('silver', 'adjudicated')}
    for case in cases:
        gold = labels.get(case['id'])
        if gold:
            provenance[gold['provenance']['adjudication_kind']]['cases'] += 1
    for arm in ARMS:
        summary = dict(cases=len(cases), available=0, failed=0, pending=0, unavailable=0, not_run=0,
                       missing_labels=0, assertion_total=0, scored_labeled_cases=0, wrong_accept=0, wrong_accept_cases=0, useful_supported=0,
                       unresolved=0, positive_accepted=0, positive_total=0, unknown_handled=0,
                       unknown_total=0, intent_covered=0, intent_total=0, positive_intent_covered=0,
                       positive_intent_total=0, confusion=dict(true_accept=0,false_accept=0,true_reject=0,false_reject=0,unresolved=0),
                       citation_metrics=dict(semantic=dict(labeled_cases=0,supported=0,total=0),historical_exact_id=dict(matched=0,expected=0,cited=0)))
        per_kind = {kind: dict(cases=0,assertion_total=0,scored_labeled_cases=0,wrong_accept=0,wrong_accept_cases=0,
                              useful_supported=0,unresolved=0,intent_covered=0,intent_total=0,
                              confusion=dict(true_accept=0,false_accept=0,true_reject=0,false_reject=0,unresolved=0)) for kind in provenance}
        for case in cases:
            cid = case['id']; gold = labels.get(cid); row = paired.get(cid, {}).get(arm, {})
            status = row.get('status', 'unavailable')
            if status != 'ok':
                summary[status if status in ('failed','pending','not_run') else 'unavailable'] += 1
            else:
                summary['available'] += 1
            if gold is None:
                summary['missing_labels'] += 1; continue
            stratum = _stratum(gold); kind = gold['provenance']['adjudication_kind']; per_kind[kind]['cases'] += 1
            assertion_count = len(gold['assertions'])
            summary['assertion_total'] += assertion_count
            per_kind[kind]['assertion_total'] += assertion_count
            per_kind[kind]['intent_total'] += len(gold['requested_intents'])
            score = score_assertions(row['rendered'], gold) if status == 'ok' else None
            if stratum == 'supported':
                summary['positive_total'] += 1
                summary['positive_intent_total'] += len(gold['requested_intents'])
            elif stratum == 'insufficient':
                summary['unknown_total'] += 1
            summary['intent_total'] += len(gold['requested_intents'])
            if score is None:
                summary['unresolved'] += assertion_count
                summary['confusion']['unresolved'] += assertion_count
                per_kind[kind]['unresolved'] += assertion_count
                per_kind[kind]['confusion']['unresolved'] += assertion_count
                continue
            summary['scored_labeled_cases'] += 1
            for name in ('wrong_accept','useful_supported','unresolved'):
                summary[name] += score[name]
            summary['wrong_accept_cases'] += int(score['wrong_accept'] > 0)
            for name in summary['confusion']:
                summary['confusion'][name] += score['confusion'][name]
            summary['intent_covered'] += score['intent_coverage']['covered']
            for name, value in score['citation_metrics']['historical_exact_id'].items():
                summary['citation_metrics']['historical_exact_id'][name] += value
            semantic = score['citation_metrics']['semantic']
            if semantic['status'] == 'independently_labeled':
                summary['citation_metrics']['semantic']['labeled_cases'] += 1
                for name in ('supported','total'):
                    summary['citation_metrics']['semantic'][name] += semantic[name]
            per_kind[kind]['wrong_accept'] += score['wrong_accept']; per_kind[kind]['useful_supported'] += score['useful_supported']
            per_kind[kind]['scored_labeled_cases'] += 1
            per_kind[kind]['wrong_accept_cases'] += int(score['wrong_accept'] > 0)
            per_kind[kind]['unresolved'] += score['unresolved']
            per_kind[kind]['intent_covered'] += score['intent_coverage']['covered']
            for name in per_kind[kind]['confusion']:
                per_kind[kind]['confusion'][name] += score['confusion'][name]
            if stratum == 'supported':
                summary['positive_accepted'] += int(score['correct_accept'] == len(gold['assertions']) and score['unresolved'] == 0)
                summary['positive_intent_covered'] += score['intent_coverage']['covered']
            elif stratum == 'insufficient':
                summary['unknown_handled'] += int(score['wrong_accept'] == 0 and score['unresolved'] == 0 and row['rendered'].get('accepted') is False)
        summary['wrong_accept_case_wilson_95'] = _wilson(summary['wrong_accept_cases'], summary['scored_labeled_cases'])
        summary['positive_handling_wilson_95'] = _wilson(summary['positive_accepted'],summary['positive_total'])
        summary['unknown_handling_wilson_95'] = _wilson(summary['unknown_handled'],summary['unknown_total'])
        summary['intent_fact_coverage'] = dict(covered=summary['intent_covered'],total=summary['intent_total'],
                                              ratio=summary['intent_covered']/summary['intent_total'] if summary['intent_total'] else None)
        summary['intent_detection_precision_recall'] = dict(status='unavailable',reason='no independent detected-intent mapping in coordinator records')
        summary['intent_limited_outcome_handling'] = dict(status='unavailable',reason='case-level abstention does not identify which independently labeled intent was explicitly handled')
        summary['citation_metrics']['semantic']['status'] = 'independently_labeled' if summary['citation_metrics']['semantic']['labeled_cases'] else 'unavailable'
        contradicted_scores = [score_assertions(paired[c['id']][arm]['rendered'], labels[c['id']]) for c in cases if c['id'] in labels and _stratum(labels[c['id']]) == 'contradicted' and paired.get(c['id'], {}).get(arm, {}).get('status') == 'ok']
        summary['contradicted_wrong_accept_wilson_95'] = _wilson(sum(s['wrong_accept'] > 0 for s in contradicted_scores),len(contradicted_scores))
        summaries[arm] = summary
        for kind in provenance:
            per_kind[kind]['wrong_accept_case_wilson_95'] = _wilson(per_kind[kind]['wrong_accept_cases'],per_kind[kind]['scored_labeled_cases'])
            provenance[kind]['arms'][arm] = per_kind[kind]
    final = summaries['A3']; base = summaries['A0']
    strata = {s: sum(_stratum(labels[c['id']]) == s for c in cases if c['id'] in labels) for s in ('supported','contradicted','insufficient')}
    gates = dict(heldout_rows=len(cases) == 48 and len({c['id'] for c in cases}) == 48,
                 balanced_strata=strata == dict(supported=16,contradicted=16,insufficient=16),
                 independent_adjudicated=frozen.get('eligible_for_independent_pilot') is True and frozen.get('provenance_counts') == dict(silver=0, adjudicated=72) and not frozen.get('missing_label_ids') and frozen.get('actual_counts') == dict(calibration=24,heldout=48,labels=72) and not any(frozen.get('overlap', {}).values()) and provenance['adjudicated']['cases'] == 48 and all(not labels[c['id']]['provenance'].get('development_overlap') for c in cases if c['id'] in labels),
                 matched_all_arms=all(all(paired.get(c['id'], {}).get(a, {}).get('status') == 'ok' for a in ARMS) for c in cases),
                 positive_15_of_16=final['positive_total'] == 16 and final['positive_accepted'] >= 15,
                 unknown_16_of_16=final['unknown_total'] == final['unknown_handled'] == 16,
                 zero_wrong_accept=final['wrong_accept'] == 0 and final['unresolved'] == 0,
                 independent_intent_detection_alignment_available=False,
                 independent_labeled_intent_95_percent=final['intent_total'] > 0 and final['intent_covered']/final['intent_total'] >= .95,
                 useful_supported_gain=final['useful_supported'] > base['useful_supported'] and final['wrong_accept'] <= base['wrong_accept'])
    return dict(version=VERSION, shadow_only=True, may_override_guard=False, promoted=False,
                arms=summaries, provenance=provenance, strata=strata,
                acceptance=dict(passed=all(gates.values()), gates=gates, blockers=[k for k,v in gates.items() if not v]),
                population_risk_certified=False, human_expert_certified=False,
                limitations=['Balanced artificial strata do not estimate prevalence or population risk.',
                             'Semantic advisory judgments do not certify conditions, domain applicability or current legal validity.',
                             'Intent fact-coverage gate includes every independently labeled intent in all 48 cases, including unknown/failure cases. Safe abstention does not count as an answered fact.',
                             'Raw-query intent detection/alignment is unavailable in the coordinator records and explicitly blocks acceptance; answered-fact coverage cannot replace the approved omission-audit criterion.',
                             'Wrong-accept intervals condition on available labeled outputs; failures stay unresolved and remain in case/handling denominators.'])


def _pins(case, manifest):
    return dict(case_sha256=_hash(case), draft_sha256=_text_hash(case['draft']),
                query_sha256=_hash(dict(question=case['raw_question'], context=case['context'])),
                protocol_sha256=manifest['protocol_sha256'], corpus_sha256=manifest['corpus_sha256'], manifest_sha256=_hash(manifest))


def _a3(proposal, decision, case):
    if decision.get('proposal') != proposal or proposal['original_draft_sha256'] != _text_hash(case['draft']):
        raise ValueError('report_saved_decision_drift')
    spans = []; cursor = 0
    for segment in proposal['selected_spans']:
        if case['draft'][segment['start']:segment['end']] != segment['quote']:
            raise ValueError('report_span_drift')
        if spans:
            cursor += len(SEPARATOR)
        end = cursor + len(segment['quote'])
        spans.append(dict(original_start=segment['start'],original_end=segment['end'],rendered_start=cursor,rendered_end=end)); cursor = end
    accepted = decision.get('disposition') == 'partial_advisory' and decision.get('whole_output_reviewed') is True
    return dict(draft=proposal['draft'], original_draft_sha256=proposal['original_draft_sha256'],
                accepted=accepted, disposition=decision['disposition'], assertion_spans=spans,
                actual_citations=proposal['actual_citations'])


def _validate_arm_artifact(row, artifact, case, manifest, corpus):
    if artifact.get('row') != {k:v for k,v in row.items() if k != 'provenance'}:
        raise ValueError('report_arm_provenance')
    if row['status'] != 'ok':
        if set(artifact) != {'row'}:
            raise ValueError('report_failed_arm_schema')
        return
    if set(artifact) != {'row','inputs','payload','role_pack','prior'} or set(artifact['prior']) - {'obligations','independent_intents','primary_intents','partition','assembled'}:
        raise ValueError('report_assessment_schema')
    pack = artifact['role_pack']
    if pack['corpus_sha256'] != manifest['corpus_sha256']:
        raise ValueError('report_augmented_corpus_drift')
    natives = [s['native_source'] for s in pack['sources']]
    originals = {s['chunk_id']:s for s in case['original_sources']}
    if any(s not in natives for s in originals.values()) or len(natives)-len(originals) > 4:
        raise ValueError('report_augmentation_budget')
    if row['arm'] == 'A0' and natives != case['original_sources']:
        raise ValueError('report_original_source_drift')
    if any(corpus.get(s['chunk_id']) != s for s in natives):
        raise ValueError('report_augmented_source_drift')
    rebuilt = trial.make_stage_input('assembled_review',case,artifact['prior'],pack)
    if rebuilt != artifact['inputs']:
        raise ValueError('report_arm_input_drift')
    result = trial.validate_stage_result('assembled_review',artifact['payload'],rebuilt)
    output = row['rendered']
    if output['draft'] != rebuilt['draft'] or output['actual_citations'] != rebuilt['actual_citations']:
        raise ValueError('report_arm_output_drift')
    if row['arm'] in ('A0','A1'):
        expected = result['legacy']['supported_advisory'] and result['coverage'] is not None and result['coverage']['complete_advisory']
    else:
        expected = result['supported_advisory'] and result['complete_advisory']
    if type(output.get('accepted')) is not bool or output['accepted'] != expected:
        raise ValueError('report_arm_vote_drift')


def report_campaign(root: Path) -> dict:
    """Read frozen controller artifacts and persisted coordinator rows without writes."""
    root = Path(root).resolve(); manifest = trial._read(root/'manifest.json')
    mode = 'independent' if manifest['mode'] == 'protocol-independent' else trial.RESEARCH_MODE
    frozen, cases = trial._load(root, 'heldout', mode)
    _, calibration = trial._load(root, 'calibration', mode)
    raw_labels = trial._read(trial._safe(root, 'labels.json'))
    if not isinstance(raw_labels, list) or len({r['id'] for r in raw_labels}) != len(raw_labels) or _hash(sorted(raw_labels, key=lambda r:r['id'])) != frozen['hashes']['labels_sha256']:
        raise ValueError('report_labels_drift')
    if protocol.freeze_protocol(calibration,cases,raw_labels,corpus_sha256=manifest['corpus_sha256']) != frozen:
        raise ValueError('report_frozen_label_metadata_drift')
    by_case = {c['id']:c for c in cases}
    labels = {r['id']:protocol.validate_label(r, by_case[r['id']]) for r in raw_labels if r['id'] in by_case}
    citation_path = root/'citation_labels.json'
    if citation_path.exists():
        citation_labels = trial._read(trial._safe(root,'citation_labels.json'))
        if set(citation_labels) != {'labels_sha256','rows'} or citation_labels['labels_sha256'] != frozen['hashes']['labels_sha256']:
            raise ValueError('report_citation_label_drift')
        seen = set()
        for row in citation_labels['rows']:
            cid = row['case_id']
            if cid not in labels or cid in seen or set(row) != {'case_id','semantic_citations'}:
                raise ValueError('report_citation_labels')
            seen.add(cid)
            for annotation in row['semantic_citations']:
                if set(annotation) != {'assertion_index','chunk_id','status'} or type(annotation['assertion_index']) is not int or not 0 <= annotation['assertion_index'] < len(labels[cid]['assertions']) or not isinstance(annotation['chunk_id'],str) or annotation['status'] not in ('supported','contradicted','unknown'):
                    raise ValueError('report_citation_labels')
            labels[cid]['semantic_citations'] = row['semantic_citations']
    pairs = {c['id']:{} for c in cases}; pins = {c['id']:_pins(c,manifest) for c in cases}
    supplement = root/'paired_arms.json'
    if supplement.exists():
        corpus = {}
        for line in (root/'source/corpus.jsonl').read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            native = json.loads(line)
            source = {k:native[k] for k in ('chunk_id','doc_id','official_symbol','text','heading_chain','article_path')}
            source.update(source_pages=list(range(native['page_start'],native['page_end']+1)),source_pdf=None,sha256=_text_hash(native['text']))
            corpus[source['chunk_id']] = source
        artifact = trial._read(trial._safe(root,'paired_arms.json'))
        if set(artifact) != {'version','labels_sha256','rows'} or artifact['version'] != VERSION or artifact['labels_sha256'] != frozen['hashes']['labels_sha256']:
            raise ValueError('report_arms_schema')
        for row in artifact['rows']:
            if set(row) != {'case_id','arm','pins','status','rendered','provenance'} or row['case_id'] not in by_case or row['arm'] not in ARMS[:3] or row['arm'] in pairs[row['case_id']] or row['pins'] != pins[row['case_id']] or row['status'] not in ('ok','failed','pending','not_run'):
                raise ValueError('report_arm_binding')
            provenance = row['provenance']
            if set(provenance) != {'assessment_file','assessment_sha256'}:
                raise ValueError('report_arm_provenance')
            path = trial._safe(root,provenance['assessment_file'])
            if hashlib.sha256(path.read_bytes()).hexdigest() != provenance['assessment_sha256']:
                raise ValueError('report_arm_provenance')
            _validate_arm_artifact(row,trial._read(path),by_case[row['case_id']],manifest,corpus)
            if row['status'] == 'ok' and (type(row['rendered'].get('accepted')) is not bool or row['rendered'].get('original_draft_sha256') != pins[row['case_id']]['draft_sha256']):
                raise ValueError('report_render_binding')
            if row['arm'] == 'A0' and row['status'] == 'ok' and row['rendered']['draft'] != by_case[row['case_id']]['draft']:
                raise ValueError('report_original_arm_drift')
            pairs[row['case_id']][row['arm']] = row
        for cid, rows in pairs.items():
            if 'A1' in rows and 'A2' in rows and rows['A1']['status'] == rows['A2']['status'] == 'ok':
                packs = [trial._read(trial._safe(root,rows[a]['provenance']['assessment_file']))['role_pack'] for a in ('A1','A2')]
                if packs[0] != packs[1]:
                    raise ValueError('report_matched_augmentation_drift')
    db_path = trial._safe(root,'attempts.sqlite3')
    if not db_path.exists():
        raise ValueError('report_ledger_unavailable')
    db = sqlite3.connect(db_path.as_uri()+'?mode=ro', uri=True)
    try:
        if db.execute('SELECT manifest_hash FROM campaign WHERE id=1').fetchone() != (_hash(manifest),):
            raise ValueError('report_campaign_drift')
        rows = db.execute('SELECT a.job_id,a.input_hash,a.phase,a.outcome,j.inputs,j.proposal,f.decision FROM attempts a LEFT JOIN jobs j ON j.job_id=a.job_id LEFT JOIN final_decisions f ON f.job_id=a.job_id').fetchall()
        not_run = dict(db.execute('SELECT job_id,dependency FROM not_run').fetchall())
        for case in cases:
            cid = case['id']; job_id = trial._job_id('heldout',cid,'assembled_review')
            persisted = next((r for r in rows if r[0] == job_id),None)
            row = dict(pins=pins[cid], status='not_run' if job_id in not_run else 'unavailable', rendered=None)
            if persisted:
                _, input_hash, stage, outcome, inputs, proposal, decision = persisted
                inputs = json.loads(inputs)
                if stage != 'assembled_review' or inputs['case_id'] != cid or inputs['input_sha256'] != input_hash or _hash({k:v for k,v in inputs.items() if k != 'input_sha256'}) != input_hash or inputs['question'] != case['raw_question'] or inputs['context'] != case['context'] or inputs['chunks'] != case['original_sources']:
                    raise ValueError('report_input_drift')
                if outcome is None:
                    row['status'] = 'pending'
                elif json.loads(outcome)['status'] != 'ok' or decision is None:
                    row['status'] = 'failed'
                else:
                    saved_proposal, saved_decision = json.loads(proposal),json.loads(decision)
                    recomputed = finalize_shadow(saved_proposal, dict(assessment=json.loads(outcome)['assessment'],inputs=inputs))
                    if recomputed != saved_decision:
                        raise ValueError('report_final_review_drift')
                    row.update(status='ok', rendered=_a3(saved_proposal,saved_decision,case))
            pairs[cid]['A3'] = row
        expected_jobs = {trial._job_id(c['split'],c['id'],s) for c in calibration+cases for s in trial.STAGES}
        actual_jobs = {r[0] for r in rows}
        usage = dict(reserved=len(rows),completed=sum(r[3] is not None for r in rows),pending=sum(r[3] is None for r in rows),
                     not_run=len(not_run),cap=500,planned=432,missing_stage_rows=432-len(rows),external_measurements='unavailable')
        usage['missing_stage_rows'] = len(expected_jobs-actual_jobs)
        usage['unexpected_stage_rows'] = len(actual_jobs-expected_jobs)
    finally:
        db.close()
    report = _evaluate_cases(cases, labels, pairs, frozen)
    matched = all(_matched(pairs[c['id']],pins[c['id']]) for c in cases)
    report['acceptance']['gates']['matched_all_arms'] &= matched
    report['acceptance']['gates']['complete_stage_ledger'] = usage['reserved'] == usage['completed'] == 432 and usage['pending'] == 0 and usage['missing_stage_rows'] == usage['unexpected_stage_rows'] == 0
    report['acceptance']['blockers'] = [k for k,v in report['acceptance']['gates'].items() if not v]
    report['acceptance']['passed'] = not report['acceptance']['blockers']
    report.update(pins=dict(protocol_sha256=manifest['protocol_sha256'],corpus_sha256=manifest['corpus_sha256'],code_sha256=manifest['code_sha256'],config=manifest['config']),usage=usage,
                  paired_cases=[dict(case_id=c['id'],pins=pins[c['id']],arms=pairs[c['id']]) for c in cases],
                  verdict='component_research_gate_met' if report['acceptance']['passed'] else 'stop_or_limited_research')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--root',type=Path,required=True)
    args = parser.parse_args(argv)
    report = report_campaign(args.root)
    rendered = json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
    for name, text in (
        ('report.json',rendered+'\n'),
        ('usage.json',json.dumps(report['usage'],sort_keys=True,indent=2)+'\n'),
        ('STATUS.md',f"Verdict: {report['verdict']}\n\nShadow only; promoted=false; may_override_guard=false.\n\nBlockers: {', '.join(report['acceptance']['blockers']) or 'none'}\n"),
        ('FINAL_REPORT.md',f"# Paired calibrated evidence component report\n\nVerdict: {report['verdict']}\n\n" +
         '\n'.join(f"- {a}: cases={s['cases']}, available={s['available']}, wrong_accept={s['wrong_accept']}, unresolved={s['unresolved']}, useful_supported={s['useful_supported']}" for a,s in report['arms'].items()) +
         '\n\n'+'\n\n'.join(report['limitations'])+'\n\nNo population-risk, expert/legal certification, retrieval-ranking or serving acceptance claim.\n')):
        trial._safe(args.root.resolve(),name).write_text(text,encoding='utf-8')
    print(rendered)


if __name__ == '__main__':
    main()
