"""Offline, fail-closed v2 reporting. Alignment is independent input, never a model vote.

No artifact authoring or provider calls are performed here. The explicit report
manifest binds raw evaluation bytes; absence of independent handling/citation
annotations is reported as unavailable rather than promoted to correctness.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from tools.eval import calibrated_evidence_trial_v2 as trial
from tools.eval.calibrated_evidence_protocol import validate_label
from traffic_rag.runtime.claim_group_policy import finalize_shadow_v2, render_shadow_v2, SEPARATOR, REFUSAL

VERSION = 'calibrated-evidence-report-v2'
ALIGNMENT_VERSION = 'independent-intent-alignment-v2'


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def text_digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def keys(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError('report_schema')


def unique(rows, key):
    identities = [r[key] for r in rows]
    if len(set(identities)) != len(identities):
        raise ValueError('report_duplicate_identity')
    return {r[key]: r for r in rows}


def read_json(path):
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('report_duplicate_json_key')
            result[key] = value
        return result
    raw = Path(path).read_bytes()
    return raw, json.loads(raw, object_pairs_hook=object_pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError('report_nonfinite')))


def wilson(successes, total):
    if type(total) is not int or type(successes) is not int or not 0 <= successes <= total:
        raise ValueError('report_interval_counts')
    if not total:
        return None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z*z/total
    center = (p + z*z/(2*total))/denominator
    radius = z*math.sqrt(p*(1-p)/total + z*z/(4*total*total))/denominator
    return [max(0, center-radius), min(1, center+radius)]


def score_detection_v2(row):
    labels = unique(row['label_intents'], 'label_intent_id')
    detected = unique(row['detected_intents'], 'detected_intent_id')
    matched_labels, matched_detected = set(), set()
    categories = dict(duplicate=0, invented=0, unknown=0)
    for item in row['correspondence']:
        if item['relation'] == 'correspondence' and item['decision'] == 'match':
            lid, iid = item['label_intent_id'], item['detected_intent_id']
            if lid in matched_labels or iid in matched_detected or lid not in labels or iid not in detected:
                raise ValueError('report_nonunique_match')
            matched_labels.add(lid); matched_detected.add(iid)
        else:
            category = item['relation'] if item['relation'] in categories else 'unknown'
            categories[category] += 1
    tp, d, l = len(matched_labels), len(detected), len(labels)
    return dict(tp=tp, fp=d-tp, fn=l-tp, detected_total=d, labeled_total=l,
                precision=tp/d if d else None, recall=tp/l if l else None,
                precision_interval=wilson(tp, d), recall_interval=wilson(tp, l),
                interval_caveat='Descriptive only: intents cluster within cases.',
                missed=l-tp, **categories)


def validate_independent_alignment_v2(artifact, *, labels, reconstructed_records, frozen_metadata):
    keys(artifact, ('version', 'campaign_id', 'revision_id', 'split', 'pins', 'provenance', 'rows', 'artifact_sha256'))
    if artifact['version'] != ALIGNMENT_VERSION or artifact['artifact_sha256'] != digest({k:v for k,v in artifact.items() if k != 'artifact_sha256'}):
        raise ValueError('report_alignment_hash')
    for field in ('campaign_id', 'revision_id', 'split', 'pins'):
        if artifact[field] != frozen_metadata[field]:
            raise ValueError('report_alignment_pin')
    provenance = artifact['provenance']
    keys(provenance, ('reviewers', 'adjudicator', 'production_independent', 'calibration_independent', 'frozen_at', 'authored_at', 'revision_frozen_at', 'audit_sha256', 'adjudication_sha256', 'history_sha256'))
    if not isinstance(provenance['reviewers'], list) or not isinstance(provenance['adjudicator'], dict):
        raise ValueError('report_reviewer_identity')
    people = provenance['reviewers'] + [provenance['adjudicator']]
    if len(provenance['reviewers']) != 2 or any(not isinstance(p, dict) for p in people):
        raise ValueError('report_reviewers')
    for person in people:
        keys(person, ('id', 'role', 'conflict_disclosure'))
        if any(not isinstance(v, str) or not v.strip() for v in person.values()):
            raise ValueError('report_reviewer_identity')
    if len({p['id'] for p in people}) != 3 or any(type(provenance[f]) is not bool for f in ('production_independent', 'calibration_independent')):
        raise ValueError('report_reviewer_independence')
    from datetime import datetime
    times = [datetime.fromisoformat(provenance[k].replace('Z', '+00:00')) for k in ('revision_frozen_at', 'authored_at', 'frozen_at')]
    if any(t.tzinfo is None for t in times) or not times[0] <= times[1] <= times[2]:
        raise ValueError('report_postfreeze')
    if not isinstance(artifact['rows'], list) or not isinstance(labels, dict) or not isinstance(reconstructed_records, dict):
        raise ValueError('report_schema')
    rows = unique(artifact['rows'], 'case_id')
    if set(rows) - set(labels):
        raise ValueError('report_foreign_row')
    for cid, row in rows.items():
        keys(row, ('case_id', 'record_sha256', 'native_ledger_sha256', 'label_intents', 'detected_intents', 'correspondence', 'missed_label_intent_ids', 'unresolved', 'outcome_adjudications'))
        if cid not in reconstructed_records or not isinstance(reconstructed_records[cid], dict):
            raise ValueError('report_record_pin')
        record = reconstructed_records[cid]
        if row['record_sha256'] != record['record_sha256'] or row['native_ledger_sha256'] != record['pins']['native_ledger_sha256']['independent_intents']:
            raise ValueError('report_record_pin')
        gold = labels[cid]['requested_intents']
        ls = unique(row['label_intents'], 'label_intent_id')
        if len(ls) != len(gold):
            raise ValueError('report_label_accounting')
        for item in ls.values():
            keys(item, ('label_intent_id', 'label_intent_index'))
            index = item['label_intent_index']
            if type(index) is not int or not 0 <= index < len(gold) or gold[index]['id'] != item['label_intent_id']:
                raise ValueError('report_label_identity')
        native = frozen_metadata['native_intents'].get(cid)
        if native is None:
            raise ValueError('report_native_ledger_unavailable')
        ds = unique(row['detected_intents'], 'detected_intent_id')
        native_rows = unique(native['intents'], 'id')
        if set(ds) != set(native_rows):
            raise ValueError('report_detection_accounting')
        origins = frozen_metadata['origins'][cid]
        for iid, item in ds.items():
            keys(item, ('detected_intent_id', 'origin_id', 'origin_quote', 'start', 'end', 'origin_text_sha256'))
            origin = 'raw_question' if item['origin_id'] == 'question' else item['origin_id']
            nr = native_rows[iid]
            native_origin = 'raw_question' if nr['origin_id'] == 'question' else nr['origin_id']
            if origin not in origins or origin != native_origin or item['origin_quote'] != nr['origin_quote']:
                raise ValueError('report_native_origin')
            text = origins[origin]
            a,b = item['start'], item['end']
            if type(a) is not int or type(b) is not int or not 0 <= a < b <= len(text) or text[a:b] != item['origin_quote'] or text_digest(text) != item['origin_text_sha256']:
                raise ValueError('report_origin_offset')
        accounted = set()
        for item in row['correspondence']:
            keys(item, ('label_intent_id', 'label_intent_index', 'detected_intent_id', 'relation', 'origin_references', 'decision', 'reason'))
            lid,iid = item['label_intent_id'],item['detected_intent_id']
            if iid not in ds or iid in accounted or item['relation'] not in ('correspondence','duplicate','invented','unknown') or item['decision'] not in ('match','nonmatch','unknown') or not isinstance(item['reason'],str) or not item['reason'].strip():
                raise ValueError('report_correspondence')
            if lid is not None and (lid not in ls or item['label_intent_index'] != ls[lid]['label_intent_index']):
                raise ValueError('report_correspondence_label')
            if lid is None and (item['label_intent_index'] is not None or item['relation'] not in ('invented','unknown')):
                raise ValueError('report_invented_target')
            if (item['decision'] == 'match') != (item['relation'] == 'correspondence'):
                raise ValueError('report_semantic_decision')
            if item['origin_references'] != [ds[iid]]:
                raise ValueError('report_correspondence_origin')
            accounted.add(iid)
        if accounted != set(ds):
            raise ValueError('report_unaccounted_detection')
        scored = score_detection_v2(row)
        matched = {c['label_intent_id'] for c in row['correspondence'] if c['decision']=='match'}
        if set(row['missed_label_intent_ids']) != set(ls)-matched or len(row['missed_label_intent_ids']) != scored['fn'] or type(row['unresolved']) is not bool:
            raise ValueError('report_missed_accounting')
        outcomes=unique(row['outcome_adjudications'],'label_intent_id')
        for lid,outcome in outcomes.items():
            keys(outcome, ('label_intent_id','detected_intent_id','arm','outcome','start','end','quote','gap','decision','reason','audit_sha256'))
            if lid not in matched or outcome['detected_intent_id'] != next(c['detected_intent_id'] for c in row['correspondence'] if c['label_intent_id']==lid and c['decision']=='match') or outcome['arm']!='A3' or outcome['outcome'] not in ('limited_answer','clarification','abstention') or outcome['decision'] not in ('validated','unknown','rejected'):
                raise ValueError('report_outcome_identity')
            for field in ('gap','reason','audit_sha256','quote'):
                if not isinstance(outcome[field],str) or not outcome[field].strip(): raise ValueError('report_outcome_evidence')
            a,b=outcome['start'],outcome['end']; answer=record['arms']['A3']['answer']
            if type(a) is not int or type(b) is not int or answer is None or not 0<=a<b<=len(answer) or answer[a:b]!=outcome['quote']:
                raise ValueError('report_outcome_span')
    return rows


def reconstruct_render_map_v2(record):
    original = record['arms']['A0']['answer']
    maps = {}
    for name, arm in record['arms'].items():
        if name != 'A3':
            if arm['answer'] != original:
                raise ValueError('report_whole_draft_drift')
            maps[name] = dict(draft=original, spans=[dict(original_start=0, original_end=len(original), rendered_start=0, rendered_end=len(original))], handling_spans=[], policy_valid=False)
            continue
        evidence = arm['evidence']
        if 'proposal' not in evidence:
            maps[name] = None
            continue
        proposal = evidence['proposal']
        if proposal['original_draft_sha256'] != text_digest(original) or render_shadow_v2(proposal['groups'], original, proposal['coverage_record']) != proposal:
            raise ValueError('report_render_drift')
        decision = finalize_shadow_v2(proposal, dict(inputs=evidence['inputs'], assessment=evidence['assessment']))
        if decision != arm['result'] or arm['answer'] != proposal['draft'] or arm['citations'] != proposal['actual_citations']:
            raise ValueError('report_final_drift')
        spans=[]; cursor=0
        for s in proposal['selected_spans']:
            if original[s['start']:s['end']] != s['quote']:
                raise ValueError('report_original_span')
            if spans: cursor += len(SEPARATOR)
            spans.append(dict(original_start=s['start'], original_end=s['end'], rendered_start=cursor, rendered_end=cursor+len(s['quote'])))
            cursor += len(s['quote'])
        handling = [(i['start'],i['end']) for i in proposal['limitations']]
        if not spans: handling.insert(0,(0,len(REFUSAL)))
        maps[name] = dict(draft=proposal['draft'], spans=spans, handling_spans=handling,
                          policy_valid=decision['whole_output_reviewed'] and decision['disposition']=='partial_advisory')
    return maps


def score_assertions_v2(original, rendered, spans, label, *, handling_spans=()):
    occupied=set(); retained=set(); complete=True
    for span in spans:
        keys(span, ('original_start','original_end','rendered_start','rendered_end'))
        a,b,c,d = (span[k] for k in ('original_start','original_end','rendered_start','rendered_end'))
        if any(type(x) is not int for x in (a,b,c,d)) or not 0 <= a < b <= len(original) or not 0 <= c < d <= len(rendered) or original[a:b] != rendered[c:d] or occupied.intersection(range(c,d)) or retained.intersection(range(a,b)):
            raise ValueError('report_assertion_map')
        occupied.update(range(c,d)); retained.update(range(a,b))
    classified=set(); wrong=False; contradicted=False; insufficient=False; supported=0; fragments=0
    for assertion in label['assertions']:
        indices=set(range(assertion['start'],assertion['end'])); overlap=retained & indices
        classified.update(overlap)
        if overlap:
            if assertion['status'] in ('contradicted','insufficient'):
                wrong=True; contradicted |= assertion['status']=='contradicted'; insufficient |= assertion['status']=='insufficient'
            elif overlap == indices: supported += 1
            else: fragments += 1
    # Retained non-assertion text may only be whitespace. No nonlegal hiding.
    if any(not original[i].isspace() for i in retained-classified): complete=False
    for a,b in handling_spans:
        if not 0 <= a < b <= len(rendered) or occupied.intersection(range(a,b)):
            raise ValueError('report_handling_span')
        occupied.update(range(a,b))
    unaccounted=''.join(rendered[i] for i in range(len(rendered)) if i not in occupied)
    # Separators have no factual prose; only their characters are admissible.
    if any(ch not in SEPARATOR for ch in unaccounted): complete=False
    return dict(wrong_accept=wrong, contradicted_wrong_accept=contradicted, insufficient_wrong_accept=insufficient,
                supported_assertions=supported, fragmentary_supported=fragments, complete=complete,
                all_rendered_claims_supported=complete and not wrong and not fragments,
                useful_supported_output=bool(supported) and complete and not wrong and not fragments)


def score_handling_v2(record, label, alignment, mapping, assertions):
    """Fact coverage and independently adjudicated limited outcomes stay distinct."""
    if alignment is None or mapping is None or not mapping['policy_valid']:
        return dict(status='unavailable', all_requests_handled=False, all_requests_answered=False, intents=[])
    arm=record['arms']['A3']; evidence=arm['evidence']; proposal=evidence['proposal']
    final_rows=unique(evidence['assessment']['intent_handling']['checks'],'intent_id')
    correspondence={c['label_intent_id']:c for c in alignment['correspondence'] if c['decision']=='match'}
    outcomes=unique(alignment.get('outcome_adjudications',[]),'label_intent_id')
    retained=set()
    for span in mapping['spans']: retained.update(range(span['original_start'],span['original_end']))
    intents=[]
    for gold in label['requested_intents']:
        match=correspondence.get(gold['id'])
        if match is None:
            intents.append(dict(id=gold['id'],status='missing')); continue
        iid=match['detected_intent_id']; native=final_rows.get(iid)
        if native is None:
            intents.append(dict(id=gold['id'],status='unavailable')); continue
        indices=gold['assertion_indices']
        fact=bool(indices) and all(label['assertions'][j]['status']=='supported' and set(range(label['assertions'][j]['start'],label['assertions'][j]['end'])) <= retained for j in indices)
        if fact and native['status']=='addressed' and assertions['complete'] and not assertions['wrong_accept']:
            intents.append(dict(id=gold['id'],status='answered_fact')); continue
        outcome=outcomes.get(gold['id'])
        limitations=[item for item in proposal['limitations'] if item['scope']=='independent' and item['request_id']==iid]
        valid=outcome is not None and outcome['decision']=='validated' and outcome['outcome']==label['allowed_limited_outcome'] and outcome['detected_intent_id']==iid
        if valid and outcome['outcome']=='limited_answer' and native['status']=='limited' and len(limitations)==1:
            limitation=limitations[0]
            valid=all(outcome[k]==limitation[k] for k in ('start','end','quote')) and native['reason_provenance']==limitation['reason_provenance'] and native['draft_quote']==limitation['quote']
            status='limited' if valid else 'unknown'
        else:
            # Current policy only validates fixed limitations, not concrete
            # independently reviewed clarification questions or abstentions.
            status='unknown'
        intents.append(dict(id=gold['id'],status=status))
    handled=bool(intents) and all(i['status'] in ('answered_fact','limited','clarification','abstention') for i in intents)
    answered=bool(intents) and all(i['status']=='answered_fact' for i in intents)
    return dict(status='available' if all(i['status'] not in ('unknown','unavailable') for i in intents) else 'unavailable',all_requests_handled=handled,all_requests_answered=answered,intents=intents)


def score_case_v2(record, label, alignment, citation_annotations=None):
    maps = reconstruct_render_map_v2(record)
    results={}
    for name, arm in record['arms'].items():
        mapping=maps[name]
        accepted = arm['result'] is not None and (arm['result'].get('passed') is True if name in ('A0','A1') else arm['result'].get('accepted_advisory') is True if name=='A2' else mapping is not None and mapping['policy_valid'])
        scores=score_assertions_v2(record['arms']['A0']['answer'],mapping['draft'],mapping['spans'],label,handling_spans=mapping['handling_spans']) if mapping else None
        handling=score_handling_v2(record,label,alignment,mapping,scores) if name=='A3' and scores else dict(status='unavailable',all_requests_handled=False,all_requests_answered=False,intents=[])
        safe=bool(accepted and scores and scores['all_rendered_claims_supported'] and handling['all_requests_handled'])
        results[name]=dict(status=arm['status'], accepted=accepted, assertions=scores,
            wrong_accept=bool(accepted and scores and scores['wrong_accept']),
            useful_supported_output=bool(accepted and scores and scores['useful_supported_output']),
            safe_handling=safe,handling=handling,
            citation_semantics=dict(status='unavailable', reason='Pack-bound independent citation adjudication required.'),
            actual_citations=arm['citations'], citation_delta=arm['citation_delta'], pack_sha256=arm['pack_sha256'])
    return dict(case_id=record['case_id'], detection=score_detection_v2(alignment) if alignment else None,
                arms=results, provenance=label['provenance'], stratum=label['stratum'])


def load_report_inputs_v2(root, revision_id, split, artifact_paths):
    keys(artifact_paths, ('labels','alignment','manifest'))
    loaded=trial.load_revision(root,revision_id,split)
    manifest_raw, manifest=read_json(artifact_paths['manifest'])
    keys(manifest, ('version','campaign_id','revision_id','split','pins','artifacts','code_sha256'))
    if manifest['version'] != VERSION or manifest['campaign_id'] != loaded['identity']['campaign_id'] or manifest['revision_id'] != revision_id or manifest['split'] != split:
        raise ValueError('report_manifest_identity')
    expected_pins=dict(revision_manifest_sha256=loaded['manifest']['manifest_sha256'], protocol_sha256=loaded['identity']['protocol_sha256'], code_sha256=loaded['manifest']['code_sha256'])
    if manifest['pins'] != expected_pins:
        raise ValueError('report_manifest_pins')
    closure=('tools/eval/calibrated_evidence_report_v2.py','tools/eval/calibrated_evidence_protocol.py','tools/eval/calibrated_evidence_trial_v2.py','traffic_rag/runtime/claim_group_policy.py')
    if set(manifest['code_sha256']) != set(closure): raise ValueError('report_code_closure')
    for path, sha in manifest['code_sha256'].items():
        if hashlib.sha256((trial.CODE_ROOT/path).read_bytes()).hexdigest()!=sha: raise ValueError('report_code_drift')
    raw_labels, label_artifact=read_json(artifact_paths['labels'])
    raw_alignment, alignment=read_json(artifact_paths['alignment'])
    keys(label_artifact, ('version','split','rows'))
    if label_artifact['version']!='report-labels-v2' or label_artifact['split']!=split: raise ValueError('report_label_split')
    if manifest['artifacts'] != dict(labels_sha256=hashlib.sha256(raw_labels).hexdigest(), alignment_sha256=hashlib.sha256(raw_alignment).hexdigest()): raise ValueError('report_artifact_bytes')
    case_map=unique(loaded['cases'],'id'); labels=unique(label_artifact['rows'],'id')
    if set(labels)-set(case_map): raise ValueError('report_foreign_label')
    labels={cid:validate_label(label,case_map[cid]) for cid,label in labels.items()}
    records={cid:trial.read_case_record(root,revision_id,cid) for cid in case_map}
    native={}; origins={}
    for cid,case in case_map.items():
        assessment=trial.read_stage_assessment_v2(root,revision_id,cid,'independent_intents',split=split)
        native[cid]=assessment['legacy'] if assessment else None
        if native[cid] is not None and digest(native[cid])!=records[cid]['pins']['native_ledger_sha256']['independent_intents']: raise ValueError('report_native_hash')
        origins[cid]={'raw_question':case['raw_question'], **{t['id']:t['text'] for t in case['context'] if t['role']=='user'}}
    metadata=dict(campaign_id=manifest['campaign_id'],revision_id=revision_id,split=split,
        pins=dict(**expected_pins, labels_sha256=manifest['artifacts']['labels_sha256'], labels_identity_sha256=digest(label_artifact), record_sha256={cid:r['record_sha256'] for cid,r in records.items()}), native_intents=native, origins=origins)
    rows=validate_independent_alignment_v2(alignment,labels=labels,reconstructed_records=records,frozen_metadata=metadata)
    return dict(loaded=loaded,records=records,labels=labels,alignment=rows,manifest_sha256=hashlib.sha256(manifest_raw).hexdigest())


def report_campaign_v2(root, revision_id, *, split, alignment_path, labels_path, manifest_path, citation_labels_path=None):
    if citation_labels_path is not None: raise ValueError('report_citation_schema_not_frozen')
    inputs=load_report_inputs_v2(root,revision_id,split,dict(labels=labels_path,alignment=alignment_path,manifest=manifest_path))
    rows=[score_case_v2(record,inputs['labels'][cid],inputs['alignment'].get(cid)) for cid,record in inputs['records'].items() if cid in inputs['labels']]
    expected=24 if split=='calibration' else 48
    detection=[r['detection'] for r in rows if r['detection'] is not None]
    labeled_total=sum(len(l['requested_intents']) for l in inputs['labels'].values())
    tp=sum(d['tp'] for d in detection); dt=sum(d['detected_total'] for d in detection)
    available_labels=len(inputs['labels']); complete=available_labels==expected and len(detection)==expected
    arm_summaries={}
    for arm in ('A0','A1','A2','A3'):
        observed=[r['arms'][arm] for r in rows if r['arms'][arm]['assertions'] is not None and r['arms'][arm]['status'] not in ('not_run','pending','failed')]
        wrong=sum(r['wrong_accept'] for r in observed); useful=sum(r['useful_supported_output'] for r in observed)
        arm_summaries[arm]=dict(observed=len(observed),expected=expected,missing=expected-len(observed),wrong_accept=wrong,wrong_accept_interval=wilson(wrong,len(observed)),wrong_accept_missing_bounds=[wrong/expected,(wrong+expected-len(observed))/expected], useful_supported_output=useful,useful_interval=wilson(useful,len(observed)),gate_complete=len(observed)==expected)
    paired={}
    for baseline in ('A0','A1','A2'):
        eligible=[r for r in rows if all(r['arms'][a]['assertions'] is not None and r['arms'][a]['status'] not in ('not_run','pending','failed') for a in (baseline,'A3'))]
        wins=sum(r['arms']['A3']['useful_supported_output'] and not r['arms'][baseline]['useful_supported_output'] for r in eligible)
        losses=sum(r['arms'][baseline]['useful_supported_output'] and not r['arms']['A3']['useful_supported_output'] for r in eligible)
        paired[baseline]=dict(matched=len(eligible),wins=wins,losses=losses,difference=(wins-losses)/len(eligible) if eligible else None,interval=None,interval_status='unavailable: paired interval method not independently frozen')
    groups={}
    for row in rows:
        p=row['provenance']; key=json.dumps([split,row['stratum'],p['adjudication_kind'],p['development_overlap']])
        groups[key]=groups.get(key,0)+1
    attempts={status:sum(a['status']==status for r in inputs['records'].values() for a in r['stage_attempts'].values()) for status in ('ok','failed','pending','not_run')}
    ledger=trial.RevisionAttemptLedger(Path(root)/'attempts-v2.sqlite3')
    try: history=ledger.db.execute('SELECT revision_id,COUNT(*) FROM attempts GROUP BY revision_id').fetchall()
    finally: ledger.close()
    return dict(version=VERSION,split=split,revision_id=revision_id,manifest_sha256=inputs['manifest_sha256'],shadow_only=True,may_override_guard=False,promoted=False,formal_proof=False,human_expert_certified=False,eligible_for_independent_pilot=False,
        eligibility_blockers=['Existing labels are AI adjudicated/silver; independent alignment does not certify label independence.','Independent handling and citation annotations unavailable.'],
        planned_cases=expected,planned_attempts=432,attempt_cap=500,missing_label=expected-available_labels,missing_alignment=available_labels-len(detection),stage_status_counts=attempts,campaign_attempt_history=[dict(revision_id=r,count=n) for r,n in history],
        detection=dict(tp=tp,fp=dt-tp,fn=labeled_total-tp,labeled_total=labeled_total,detected_observed_total=dt,recall=tp/labeled_total if labeled_total else None,precision=tp/dt if dt else None,recall_interval=wilson(tp,labeled_total),precision_interval=wilson(tp,dt),complete=complete,target_recall=.95,target_met=complete and labeled_total>0 and tp/labeled_total>=.95,interval_caveat='Descriptive Wilson; clustered intents are not independent trials.'),arms=arm_summaries,paired_usefulness=paired,provenance_intersections=groups,rows=rows,handling_gates=dict(supported_required='15/16',insufficient_required='16/16',status='unavailable'),historical_reference=dict(name='historical 69/90',remeasured=False))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path); parser.add_argument('--revision',required=True)
    parser.add_argument('--split',choices=('calibration','heldout'),required=True)
    for name in ('alignment','labels','manifest'): parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args(argv)
    print(json.dumps(report_campaign_v2(args.root,args.revision,split=args.split,alignment_path=args.alignment,labels_path=args.labels,manifest_path=args.manifest),ensure_ascii=False,indent=2,allow_nan=False))


if __name__=='__main__': main()
