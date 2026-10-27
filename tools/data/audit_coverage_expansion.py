"""Fail-closed offline integrity audit and review artifacts for coverage expansion.

No API calls. A manual review is a real reviewer record, never a forged provider
response. Silver labels and source-relative coverage do not authorize training.
"""
import csv
import hashlib
import json
import math
from collections import Counter,defaultdict
from pathlib import Path

from tokenizers import Tokenizer
from tools.data import coverage_campaign as campaign
from tools.data.coverage_expansion import AUTHOR,JUDGE,validate_judgment
from tools.data.coverage_negatives import _packet,accept_verdict
from tools.data.pilot_synthetic_questions import MODEL
from tools.data.improve_synthetic_pilot import family,normalize
from tools.data.repair_reranker_dataset import TOKENIZER,audit_pair
from tools.data.verify_reranker_negatives import PROMPT,visible_passage
from tools.data.coverage_review_html import render_review

ROOT=campaign.ROOT
BASE=campaign.BASE


def read(path,default=None):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def lines(path):
    return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()] if path.exists() else []


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def textsha(text):return hashlib.sha256(text.encode()).hexdigest()


def verify_file_manifest(root,manifest):
    errors=[]
    if not isinstance(manifest,dict):return ['missing_manifest']
    for name,expected in manifest.items():
        path=root/name
        if not path.exists() or sha(path)!=expected:errors.append('changed_or_missing:'+name)
    return errors


def check_provider_record(root,provenance,prefix,key,qid,packet,verdict,model=MODEL):
    errors=[]
    try:
        rawpath=(root/provenance['raw']).resolve()
        if not rawpath.is_relative_to(root.resolve()):return ['raw_path_outside_campaign']
        receipt=read(rawpath.with_suffix('.request.json'));raw=read(rawpath)
        if not receipt or not raw:return ['missing_raw_or_receipt']
        prompt=receipt.get('prompt','')
        if (receipt.get('model')!=model or raw.get('model')!=model or provenance.get('model_requested')!=model
            or receipt.get('prompt_sha256')!=textsha(prompt) or provenance.get('prompt_sha256')!=textsha(prompt)):
            errors.append('raw_model_or_prompt_hash_mismatch')
        if not prompt.startswith(prefix):errors.append('prompt_prefix_mismatch')
        else:
            packets=json.loads(prompt[len(prefix):])
            matches=[p for p in packets if isinstance(p,dict) and p.get('id')==qid] if isinstance(packets,list) else []
            if len(matches)!=1 or matches[0]!=packet:errors.append('receipt_packet_mismatch')
        values=raw.get('response',{}).get(key,[]) if isinstance(raw.get('response'),dict) else []
        matches=[v for v in values if isinstance(v,dict) and v.get('id')==qid] if isinstance(values,list) else []
        if raw.get('ok') is not True or len(matches)!=1 or matches[0]!=verdict:errors.append('raw_unique_verdict_mismatch')
    except (KeyError,TypeError,ValueError,OSError):errors.append('invalid_provider_provenance')
    return errors


def check_final_review(review,scope_hash,positives,negatives):
    if not isinstance(review,dict):return ['missing_final_review'],set()
    errors=[];accepted=set()
    if review.get('scope_sha256')!=scope_hash:errors.append('final_review_scope_changed')
    if review.get('reviewer_type')!='Codex_manual' or not isinstance(review.get('reviewer'),str) or not review['reviewer'].strip():errors.append('missing_real_reviewer')
    dedup=review.get('global_dedup',{})
    if not isinstance(dedup,dict) or dedup.get('completed') is not True or any(not isinstance(dedup.get(k),str) or not dedup[k].strip() for k in ('method','limitations')):errors.append('global_semantic_dedup_incomplete')
    judgments=review.get('judgments',[])
    counts=Counter(r.get('id') for r in judgments if isinstance(r,dict)) if isinstance(judgments,list) else Counter()
    byid={p['id']:p for p in positives};nbyid={n['id']:n for n in negatives}
    if set(counts)!=set(byid) or any(v!=1 for v in counts.values()):errors.append('final_review_ids_mismatch')
    samples=review.get('sample_review_ids')
    if (not isinstance(samples,list) or any(not isinstance(i,str) or i not in byid for i in samples)
        or len(set(samples))!=len(samples) or len(samples)<min(len(positives),max(10,math.ceil(len(positives)*.1)))):
        errors.append('manual_sample_review_incomplete')
    if errors:return errors,accepted
    for r in judgments:
        qid=r['id'];local=[]
        if r.get('positive_sha256')!=campaign.digest(byid[qid]):local.append('final_positive_revision_changed:'+qid)
        if type(r.get('positive_supported')) is not bool or type(r.get('semantic_novelty')) is not bool:local.append('invalid_final_semantic_boolean:'+qid)
        if not isinstance(r.get('reason'),str) or not r['reason'].strip():local.append('missing_review_reason:'+qid)
        hard=r.get('hard_negative_ids',[])
        if not isinstance(hard,list) or len(set(hard))!=len(hard) or any(n not in nbyid or nbyid[n]['query_id']!=qid for n in hard):local.append('invalid_hard_negative_ids:'+qid)
        retain=r.get('positive_supported') is True and r.get('semantic_novelty') is True
        if retain and not hard and (not isinstance(r.get('hard_exemption_reason'),str) or not r['hard_exemption_reason'].strip()):local.append('hard_negative_review_missing:'+qid)
        errors.extend(local)
        if not local and retain:accepted.add(qid)
    return errors,accepted


def check_p0_gate(summary,integrity_errors):
    errors=[]
    if not isinstance(summary,dict) or summary.get('gate')!='PASS_ATOM_SCOPE':errors.append('p0_atom_scope_not_pass')
    errors.extend('atom_state_integrity_failed:'+str(e) for e in integrity_errors)
    return errors


def check_prior_manual_veto(manual,positives,prior_reviews):
    """Appending a final review cannot silently erase a same-revision veto."""
    current={p['id']:campaign.digest(p) for p in positives}
    final={r['id']:r for r in (manual or {}).get('judgments',[]) if isinstance(r,dict) and r.get('id')}
    errors=[]
    for review in prior_reviews:
        for row in (review or {}).get('decisions',[]):
            qid=row.get('id')
            if (qid in current and row.get('positive_sha256')==current[qid]
                    and (row.get('positive_supported') is not True or row.get('verdict','PASS_SOURCE_RELATIVE')!='PASS_SOURCE_RELATIVE')
                    and final.get(qid,{}).get('positive_supported') is True):
                errors.append('prior_manual_veto_overridden:'+qid)
    return errors


def check_semantic_decisions(manual,rows,positives):
    """Manual approval cannot silently erase a rejected/disputed Silver verdict."""
    errors=[];allowed=set();byid={p['id']:p for p in positives}
    counts=Counter(r.get('id') for r in rows if isinstance(r,dict)) if isinstance(rows,list) else Counter()
    if set(counts)!=set(byid) or any(n!=1 for n in counts.values()):return ['semantic_review_ids_mismatch'],allowed
    judgments={r['id']:r for r in (manual or {}).get('judgments',[]) if isinstance(r,dict) and r.get('id')}
    for row in rows:
        qid=row['id'];m=judgments.get(qid,{})
        if row.get('positive_sha256')!=campaign.digest(byid[qid]):errors.append('semantic_positive_revision_changed:'+qid);continue
        valid=(row.get('semantic_novelty') is True and row.get('hard_gate') in ('verified_hard','documented_exemption')
               and row.get('disputed_negative_ids')==[])
        wants_accept=m.get('positive_supported') is True and m.get('semantic_novelty') is True
        if wants_accept and not valid:errors.append('manual_override_of_semantic_block:'+qid)
        if not valid:continue
        hs=row.get('hard_negative_ids',[]);mh=m.get('hard_negative_ids',[])
        if wants_accept and (not isinstance(hs,list) or not isinstance(mh,list) or not set(mh)<=set(hs)):
            errors.append('manual_unverified_hard_ids:'+qid);continue
        if wants_accept and row['hard_gate']=='verified_hard' and not mh:
            errors.append('manual_missing_verified_hard_id:'+qid);continue
        if wants_accept and row['hard_gate']=='documented_exemption' and (mh or m.get('hard_exemption_reason')!=row.get('hard_exemption_reason')):
            errors.append('manual_changed_hard_exemption:'+qid);continue
        allowed.add(qid)
    return errors,allowed


def check_required_semantic_artifact(root,manual,positives,negatives):
    """Verify stage bytes, current revisions and cached API evidence offline."""
    path=root/'edition-semantic-review.json'
    if not path.exists():return ['missing_edition_semantic_artifact'],set()
    reference=(manual or {}).get('references',{}).get('edition-semantic-review.json')
    if reference!=sha(path):return ['missing_or_changed_semantic_reference'],set()
    semantic=read(path);errors=[]
    if semantic.get('reviewer_type')!='Gemini_Silver' or semantic.get('reviewer')!=MODEL:errors.append('semantic_reviewer_mismatch')
    if semantic.get('gate') not in ('PASS_SEMANTIC_REVIEW_SCOPE','REVIEW_DISPOSITIONS_COMPLETE'):errors.append('semantic_stage_incomplete')
    scope=semantic.get('scope',{})
    if semantic.get('scope_sha256')!=campaign.digest(scope):errors.append('semantic_scope_hash_changed')
    if scope.get('positive_hashes')!={p['id']:campaign.digest(p) for p in positives}:errors.append('semantic_positive_scope_changed')
    candidates=negatives+read(root/'negative-new-unlabeled.json',[])
    if scope.get('negative_hashes')!={n['id']:campaign.digest(n) for n in candidates}:errors.append('semantic_negative_scope_changed')
    try:
        from tools.data import review_coverage_edition as stage
        fixed=scope['fixed']
        expected={'base_sha256':sha(BASE/'frozen-draft.jsonl'),'corpus_sha256':sha(stage.CORPUS),
                  'tokenizer_sha256':sha(TOKENIZER),'model_requested':MODEL,
                  'prompt_hashes':{k:textsha(v) for k,v in stage.PREFIXES.items()},'cross_neighbors_per_pool':2,'batch_sizes':stage.BATCH_SIZES,
                  'hard_review_policy':'lazy_first_verified_negative_then_full_pool_v1'}
        if any(fixed.get(k)!=v for k,v in expected.items()):errors.append('semantic_fixed_input_changed')
        for item in fixed.get('gold_inputs',[]):
            if not Path(item['path']).exists() or sha(Path(item['path']))!=item['sha256']:errors.append('semantic_gold_input_changed')
        if fixed.get('gold_inputs')!=stage.gold_inventory()[2]:errors.append('semantic_gold_inventory_scope_changed')
        provenance=semantic['provenance']
        for key in ('state','jobs','reused'):
            p=root/provenance[key]
            if not p.resolve().is_relative_to(root.resolve()) or not p.exists() or sha(p)!=provenance[key+'_sha256']:errors.append('semantic_'+key+'_hash_changed')
        if errors:return errors,set()
        state=read(root/provenance['state']);jobs=read(root/provenance['jobs']);reused=read(root/provenance['reused'])
        if set(state.get('records',{}))!=set(jobs):return ['semantic_job_state_ids_mismatch'],set()
        previous_root=stage.ROOT;stage.ROOT=root
        try:
            for jid,j in jobs.items():
                stage.verify_cached(j,state['records'][jid])
                if stage.final_verdict(state['records'][jid]) is None:errors.append('semantic_job_unreviewed:'+jid)
            # Reused comparisons must still be exact neighbors in a successful
            # actual generation judge packet, never fabricated pair responses.
            generation=read(root/'generation-state.json',{})
            pbyid={p['id']:p for p in positives}
            for entry in reused.values():
                packet=entry['job']['packet'];left,right=packet['left'],packet['right']
                new=left if left['kind']=='new' else right;other=right if new is left else left
                screen=stage._screening(pbyid[new['original_id']],generation)
                if not stage._covered_by_screening(screen,other) or not screen or screen['provenance']!=entry['provenance'] or screen['raw_sha256']!=entry['raw_sha256']:
                    errors.append('semantic_reused_screening_changed')
            # Rebuild output from its verified jobs/state without writing files.
            # export() currently has one writer call; capture that call locally
            # through a lightweight campaign facade rather than rerunning API.
            class OfflineCampaign:
                digest=staticmethod(campaign.digest)
                @staticmethod
                def write(*args,**kwargs):return None
            previous_campaign=stage.campaign;stage.campaign=OfflineCampaign
            try:rebuilt=stage.export(positives,candidates,jobs,reused,state,scope)
            finally:stage.campaign=previous_campaign
            if rebuilt!=semantic:errors.append('semantic_export_differs_from_verified_state')
        finally:stage.ROOT=previous_root
    except (KeyError,TypeError,ValueError,OSError,AttributeError):errors.append('semantic_raw_or_state_integrity_failed')
    if errors:return errors,set()
    return check_semantic_decisions(manual,semantic.get('query_reviews'),positives)


def audit_positive(p,inventory,slots,state,tokenizer,root=ROOT):
    errors=[];s=inventory.get(p.get('positive_chunk_id'));slot=slots.get(p.get('id'))
    if not s or s.get('split')!='train' or s.get('status')!='structural_pending_semantic':return ['positive_nontrain_or_missing_source']
    if p.get('source_group')!=s.get('source_group') or p.get('passage')!=s.get('runtime_passage') or p.get('doc_id')!=s.get('doc_id'):errors.append('positive_source_identity_mismatch')
    facts=p.get('required_facts',[])
    if not isinstance(facts,list) or not facts or any(not isinstance(f,dict) or not isinstance(f.get('fact'),str) or not f['fact'].strip() or not isinstance(f.get('quote'),str) or not f['quote'] for f in facts):return errors+['invalid_positive_facts']
    if p.get('source_sha256')!=textsha(p['passage']) or p.get('fact_revision_sha256')!=campaign.digest(facts):errors.append('positive_revision_mismatch')
    actual=audit_pair(tokenizer,p['query'],p['passage'],[f['quote'] for f in facts])
    if not actual['all_evidence_visible'] or p.get('token_audit')!=actual:errors.append('positive_actual_token_audit_mismatch')
    if not slot or p.get('slot_sha256')!=campaign.digest(slot) or p.get('atom_ids')!=slot.get('atom_ids'):return errors+['positive_slot_revision_mismatch']
    record=state.get('records',{}).get(p['id'],{})
    if record.get('positive')!=p or record.get('status')!='accepted_positive':return errors+['positive_state_mismatch']
    attempts=[a for a in record.get('attempts',{}).values() if a.get('judge_verdict')==p.get('judge') and not a.get('errors')]
    if len(attempts)!=1:return errors+['positive_unique_state_attempt_missing']
    a=attempts[0];case={'id':p['id'],'query':p['query'],'answer':p['answer'],'required_facts':facts}
    if a.get('case')!=case:errors.append('positive_author_case_mismatch')
    try:
        authorpath=root/p['author_provenance']['raw'];receipt=read(authorpath.with_suffix('.request.json'))
        packets=json.loads(receipt['prompt'][len(AUTHOR):]);matches=[r for r in packets if r.get('id')==p['id']]
        authorpacket=matches[0] if len(matches)==1 else {}
        if campaign.digest(authorpacket)!=a.get('author_packet_sha256'):errors.append('author_packet_hash_mismatch')
        if any(authorpacket.get(k)!=v for k,v in slot.items()):errors.append('author_packet_slot_content_mismatch')
        errors.extend(check_provider_record(root,p['author_provenance'],AUTHOR,'cases',p['id'],authorpacket,case))
        packet=a['judge_packet']
        if campaign.digest(packet)!=p.get('judge_packet_sha256'):errors.append('judge_packet_hash_mismatch')
        visible,tokens,end=visible_passage(tokenizer,p['query'],p['passage'])
        for key,value in {'query':p['query'],'answer':p['answer'],'required_facts':facts,'assigned_atoms':p['atom_ids'],'assigned_facts':slot['facts'],'style':p['style'],'source_visible':visible,'pair_tokens':tokens,'source_was_truncated':end<len(p['passage'])}.items():
            if packet.get(key)!=value:errors.append('judge_packet_content_mismatch:'+key)
        errors.extend(check_provider_record(root,p['judge_provenance'],JUDGE,'reviews',p['id'],packet,p['judge']))
        errors.extend(validate_judgment(slot,case,p['judge']))
    except (KeyError,TypeError,ValueError,OSError):errors.append('invalid_positive_raw_packet')
    return errors


def audit_negative(n,p,inventory,tokenizer,root=ROOT):
    errors=[];s=inventory.get(n.get('candidate_chunk_id'))
    if not s or s.get('split')!='train' or s.get('status')!='structural_pending_semantic':return ['negative_nontrain_or_missing_source']
    if n.get('candidate_passage')!=s.get('runtime_passage') or n.get('candidate_group')!=s.get('source_group') or n.get('candidate_doc_id')!=s.get('doc_id'):errors.append('negative_source_mismatch')
    if n.get('query')!=p['query'] or n.get('query_sha256')!=textsha(p['query']) or n.get('required_facts')!=[f['fact'] for f in p['required_facts']] or n.get('fact_revision_sha256')!=campaign.digest(p['required_facts']):errors.append('negative_query_fact_revision_mismatch')
    visible,tokens,end=visible_passage(tokenizer,p['query'],s['runtime_passage'])
    if any(n.get(k)!=v for k,v in {'candidate_passage_visible':visible,'pair_tokens':tokens,'visible_char_end':end,'visible_sha256':textsha(visible),'passage_sha256':textsha(s['runtime_passage'])}.items()):errors.append('negative_actual_token_packet_mismatch')
    if n.get('verified_negative') is not True or type(n.get('label')) is not int or n['label']!=0 or not accept_verdict(n.get('verdict'),n['id'],len(p['required_facts'])):errors.append('negative_not_verified_none')
    if s['source_id']==p['positive_chunk_id'] or p['positive_chunk_id'] in s.get('equivalent_source_ids',[]) or s['runtime_passage']==p['passage']:errors.append('negative_positive_alias')
    try:errors.extend(check_provider_record(root,n['judge_provenance'],PROMPT,'verdicts',n['id'],_packet(n),n['verdict']))
    except (KeyError,TypeError):errors.append('negative_missing_packet')
    return errors


def coverage_cells(atoms,new_covered):
    cells=[]
    for axis in ('topic','source_id','source_group','canonical_pdf_id','vehicle','subject','conditions','exceptions','intent','risk'):
        groups=defaultdict(list)
        for a in atoms:groups[str(a.get(axis,'unknown'))].append(a)
        for key,rows in sorted(groups.items()):
            eligible=[a for a in rows if a.get('qualified') is True]
            covered=[a for a in eligible if a.get('coverage')=='covered' or a['atom_id'] in new_covered]
            missing=[a['atom_id'] for a in eligible if a not in covered]
            cells.append({'axis':axis,'key':key,'eligible_atoms':len(eligible),'covered_atoms':len(covered),
                          'missing_atom_ids':missing,'excluded_count':sum(a.get('qualified') is not True and a.get('coverage')!='uncertain' for a in rows),
                          'unresolved_count':sum(a.get('qualified') is not True and a.get('coverage')=='uncertain' for a in rows)})
    return cells


def jsonl(path,rows):path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')


def run():
    ROOT.mkdir(parents=True,exist_ok=True)
    base=lines(BASE/'frozen-draft.jsonl');oldneg=lines(BASE/'frozen-negatives.jsonl')
    combined=any((ROOT/name).exists() for name in ('combined-atoms.jsonl','combined-atom-summary.json','combined-scope.json'))
    atom_path=ROOT/('combined-atoms.jsonl' if combined else 'atoms.jsonl')
    positives=lines(ROOT/'positives-new.jsonl');negatives=lines(ROOT/'negative-new.jsonl');atoms=lines(atom_path)
    inventory={s['source_id']:s for s in lines(ROOT/'source-inventory.jsonl')}
    slots={s['slot_id']:s for s in read(ROOT/'slots.json',[])};state=read(ROOT/'generation-state.json',{})
    baseline_errors=verify_file_manifest(BASE,read(BASE/'frozen-manifest.json'))
    if len(base)!=378:baseline_errors.append('baseline_count_not378')
    immutable=read(ROOT/'atom-input.json',{}).get('files',{})
    for name,expected in immutable.items():
        if not Path(name).exists() or sha(Path(name))!=expected:baseline_errors.append('campaign_input_changed:'+name)
    if not immutable:baseline_errors.append('missing_campaign_input_manifest')
    structural=read(ROOT/'source-summary.json',{})
    if not structural.get('hashes'):baseline_errors.append('missing_source_summary_input_hashes')
    else:baseline_errors.extend(verify_file_manifest(Path('.'),structural['hashes']))
    if structural.get('source_inventory_sha256')!=sha(ROOT/'source-inventory.jsonl'):baseline_errors.append('source_inventory_summary_hash_changed')
    if combined:
        from tools.data.merge_coverage_atoms import audit_combined
        atomsummary=read(ROOT/'combined-atom-summary.json',{})
        atom_errors=audit_combined(ROOT)
    else:
        from tools.data.coverage_atoms import audit_artifacts
        atomsummary=read(ROOT/'atom-summary.json',{})
        atom_errors=audit_artifacts(ROOT)
    p0_errors=check_p0_gate(atomsummary,atom_errors)
    holdpath=ROOT/'source-integrity-hold.json';hold=read(holdpath,{})
    source_errors=['active_source_integrity_hold_requires_new_edition'] if holdpath.exists() else []
    if holdpath.exists():
        evidence=ROOT/hold.get('evidence_artifact','missing-evidence.json')
        if not evidence.resolve().is_relative_to(ROOT.resolve()) or not evidence.exists() or sha(evidence)!=hold.get('evidence_sha256'):
            source_errors.append('source_integrity_evidence_missing_or_changed')
    scope={'baseline_sha256':sha(BASE/'frozen-draft.jsonl'),'baseline_negative_sha256':sha(BASE/'frozen-negatives.jsonl'),
           'positives_sha256':campaign.digest(positives),'negatives_sha256':campaign.digest(negatives),
           'atoms_sha256':campaign.digest(atoms),'slots_sha256':campaign.digest(list(slots.values()))}
    packet={'scope':scope,'scope_sha256':campaign.digest(scope),'positives':positives,'negatives':negatives,
            'required_review':'positive_supported, semantic_novelty vs378/new/Gold, concrete hard negative IDs or exemption perquery; true reviewer/provenance only.'}
    campaign.write(ROOT/'final-review-packet.json',packet)
    review=read(ROOT/'final-review.json');review_errors,reviewed=check_final_review(review,packet['scope_sha256'],positives,negatives)
    prior_reviews=[]
    for path in sorted(ROOT.glob('*-codex-review.json')):
        name=path.name;prior=read(path)
        if prior.get('reviewer_type')!='Codex_manual':review_errors.append('invalid_prior_manual_reviewer:'+name)
        prior_reviews.append(prior)
        if (review or {}).get('references',{}).get(name)!=sha(path):review_errors.append('missing_prior_manual_reference:'+name)
    review_errors.extend(check_prior_manual_veto(review,positives,prior_reviews))
    semantic_errors,semantic_allowed=check_required_semantic_artifact(ROOT,review,positives,negatives)
    review_errors.extend(semantic_errors);reviewed.intersection_update(semantic_allowed)
    if review:
        references=review.get('references',{})
        if not isinstance(references,dict):review_errors.append('invalid_final_review_references')
        else:review_errors.extend(verify_file_manifest(ROOT,references))
    tok=Tokenizer.from_file(str(TOKENIZER));quarantine=[];good=[];goodneg=[]
    from tools.data.coverage_scope_review import verify_scope
    scope_errors,scope_decisions=verify_scope(ROOT)
    review_errors.extend(scope_errors)
    if not scope_errors:
        from tools.data.coverage_scope_flags import build_report
        risk_report=build_report(read(ROOT/'scope-packets.json',{}),scope_decisions)
        sampled=set((review or {}).get('sample_review_ids',[]))
        if not set(risk_report['mandatory_manual_review_ids'])<=sampled:
            review_errors.append('scope_flag_manual_review_incomplete')
    counts=Counter(p['id'] for p in positives);nc=Counter(n['id'] for n in negatives)
    query_seen={normalize(p['query']):p['id'] for p in base}
    atoms_byid={a['atom_id']:a for a in atoms}
    reviewed_rows={r['id']:r for r in (review or {}).get('judgments',[]) if isinstance(r,dict) and r.get('id')}
    for p in positives:
        errors=list(baseline_errors)+source_errors
        sd=scope_decisions.get(p['id'],{})
        if sd.get('positive_sha256')!=campaign.digest(p) or sd.get('admitted') is not True:
            errors.append('scope_review_not_admitted')
        if counts[p['id']]!=1:errors.append('duplicate_positive_id')
        if p['id'] in {b['id'] for b in base}:errors.append('positive_id_overwrites_baseline')
        norm=normalize(p.get('query',''))
        if norm in query_seen:errors.append('exact_query_duplicate_of:'+query_seen[norm])
        else:query_seen[norm]=p['id']
        try:errors.extend(audit_positive(p,inventory,slots,state,tok))
        except (KeyError,TypeError,ValueError):errors.append('malformed_positive')
        for aid in p.get('atom_ids',[]):
            a=atoms_byid.get(aid,{})
            if a.get('qualified') is not True or a.get('coverage')!='new' or a.get('source_id')!=p.get('positive_chunk_id'):
                errors.append('unqualified_or_wrong_source_atom:'+aid)
        ns=[];seen=set()
        for n in [n for n in negatives if n['query_id']==p['id']]:
            try:ne=audit_negative(n,p,inventory,tok)
            except (KeyError,TypeError,ValueError):ne=['malformed_negative']
            if nc[n['id']]!=1:ne.append('duplicate_negative_id')
            key=n.get('visible_sha256')
            if key in seen:ne.append('duplicate_negative_visible_content')
            if not ne:seen.add(key);ns.append(n)
            else:quarantine.append({'id':n['id'],'kind':'negative','reasons':ne})
        if len(ns)<2:errors.append('fewer_than2_verified_distinct_negatives')
        hard_ids=reviewed_rows.get(p['id'],{}).get('hard_negative_ids',[])
        if hard_ids and not set(hard_ids).intersection(n['id'] for n in ns):errors.append('no_audited_hard_negative')
        if p['id'] not in reviewed:errors.append('final_review_not_accepted')
        if errors:quarantine.append({'id':p['id'],'kind':'positive','reasons':errors})
        else:good.append(p);goodneg.extend(ns)
    # Any global integrity/review error blocks a final freeze. Valid individual
    # subsets are diagnostic until the whole final-review scope has been resolved.
    if review_errors or baseline_errors or p0_errors or source_errors:
        quarantine.extend({'id':p['id'],'kind':'positive','reasons':['global_audit_gate_blocked',*baseline_errors,*p0_errors,*source_errors,*review_errors]} for p in good)
        good=[];goodneg=[]
    # Preserve the first172 valid slots in their source-diverse planned order;
    # unused accepted candidates are explicitly held back instead of overshooting.
    good.sort(key=lambda p:list(slots).index(p['id']))
    aliases={alias:s['source_id'] for s in inventory.values() if s.get('status')=='structural_pending_semantic' for alias in [s['source_id'],*s.get('equivalent_source_ids',[])]}
    sc=Counter();fc=Counter();used_atoms=set();bounded=[]
    for p in base:
        sid=aliases.get(p['positive_chunk_id'],p['positive_chunk_id']);sc[sid]+=1
        fc[inventory.get(sid,{}).get('source_family') or family(sid)]+=1
    for p in good:
        sid=p['positive_chunk_id'];sf=inventory[sid].get('source_family') or family(sid);reasons=[]
        if sc[sid]>=3:reasons.append('final_source_cap')
        if fc[sf]>=8:reasons.append('final_family_cap')
        if used_atoms.intersection(p['atom_ids']):reasons.append('atom_reused_by_another_question')
        if reasons:quarantine.append({'id':p['id'],'kind':'positive','reasons':reasons})
        else:bounded.append(p);sc[sid]+=1;fc[sf]+=1;used_atoms.update(p['atom_ids'])
    good=bounded
    if len(good)>172:
        quarantine.extend({'id':p['id'],'kind':'positive','reasons':['target550_capacity_backlog']} for p in good[172:])
        good=good[:172]
    kept={p['id'] for p in good};goodneg=[n for n in goodneg if n['query_id'] in kept]
    final=base+good;allneg=oldneg+goodneg
    newcovered={aid for p in good for aid in p.get('atom_ids',[])}
    coverage_atoms=[{**a,'canonical_pdf_id':inventory.get(a.get('source_id'),{}).get('canonical_pdf_id','unknown')} for a in atoms]
    cells=coverage_cells(coverage_atoms,newcovered)
    campaign.write(ROOT/'coverage-matrix.json',cells)
    with (ROOT/'coverage-matrix.csv').open('w',encoding='utf-8-sig',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=['axis','key','eligible_atoms','covered_atoms','missing_atom_ids','excluded_count','unresolved_count']);writer.writeheader()
        writer.writerows({**r,'missing_atom_ids':';'.join(r['missing_atom_ids'])} for r in cells)
    jsonl(ROOT/'final-draft.jsonl',final);jsonl(ROOT/'verified-negatives.jsonl',allneg)
    campaign.write(ROOT/'quarantine.json',quarantine)
    campaign.write(ROOT/'uncovered-atoms.json',[a for a in atoms if a.get('qualified') is True and a.get('coverage')=='new' and a['atom_id'] not in newcovered])
    usage=campaign.usage();campaign.write(ROOT/'usage.json',usage)
    broader=(atomsummary['broader_sources_not_reviewed'] if combined and not p0_errors
             else sum(s.get('status')=='structural_pending_semantic' and not s.get('legacy_structural_pool') for s in inventory.values()))
    gate=('STOP_NOT_MET_SOURCE_INTEGRITY' if source_errors else 'STOP_NOT_MET_BASELINE_INTEGRITY' if baseline_errors else 'STOP_NOT_MET_P0' if p0_errors else 'STOP_NOT_MET_FINAL_REVIEW' if review_errors
          else 'PASS_TARGET550' if len(final)>=550 else 'STOP_NOT_MET_TARGET550')
    summary={'gate':gate,'baseline_retained':len(base),'new_candidates':len(positives),'new_audit_accepted':len(good),
             'final_draft':len(final),'verified_negatives':len(allneg),'quarantine_rows':len(quarantine),
             'baseline_errors':baseline_errors,'p0_errors':p0_errors,'final_review_errors':review_errors,'broader_sources_not_reviewed':broader,
             'source_integrity_errors':source_errors,
             'dataset_admission':'BLOCKED_BY_SOURCE_INTEGRITY' if source_errors else 'SOURCE_RELATIVE_DRAFT_ONLY',
             'baseline_status':'RETAINED_IMMUTABLY_NOT_RECERTIFIED' if source_errors else 'FROZEN_PRIOR_PROTOCOL',
             'source_integrity_hold_artifact':'source-integrity-hold.json' if source_errors else None,
             'more_atoms_possible_sources':atomsummary.get('more_atoms_possible_sources'),'atom_scope_gate':atomsummary.get('gate','NOT_RUN'),
             'new_topics':dict(Counter(p['topic'] for p in good)),
             'new_styles':dict(Counter(p['style'] for p in good)),
             'new_negative_mining':dict(Counter(n.get('mining_kind','unknown') for n in goodneg)),
             'new_queries_with_reviewed_hard_negative':sum(bool(reviewed_rows[p['id']].get('hard_negative_ids')) for p in good),
             'new_hard_exemptions':[{ 'id':p['id'],'reason':reviewed_rows[p['id']].get('hard_exemption_reason')} for p in good if not reviewed_rows[p['id']].get('hard_negative_ids')],
             'usage':usage,
             'train_ready':False,'train_admitted':0,'evaluation_ready':False,
             'baseline_new_sibling_scope_reaudit':'NOT_RUN; frozen378 remains reviewed under the earlier protocol, not silently recertified by the new gate.',
             'training_blockers':['Independent validation/test and same-protocol baseline remain required.',
                                  'Capture deployed final reranker query/passage contract before training.',
                                  'Reaudit frozen378 under the newly discovered scope/exception protocol before claiming all rows pass that protocol.'],
             'limitations':['Silver/source-relative only, not expert certification or present legal validity.',
                            'Candidate question counts and coverage are not Recall/MRR/nDCG measurements.',
                            'Broader pending sources and capped/truncated atom extraction prevent a whole-corpus coverage claim.',
                            'Subtopic, action, threshold, unit, polarity and outcome were not separately extracted; no coverage metric is claimed for those unavailable structured axes.',
                            'Baseline hard-negative exceptions0022/0265/0466 remain unchanged unless separately rejudged.']}
    campaign.write(ROOT/'audit-summary.json',summary)
    (ROOT/'review.html').write_text(render_review(summary,base+positives,atoms,inventory,
        {p['id'] for p in final},newcovered,quarantine),encoding='utf-8')
    report='# Coverage expansion audit\n\n'+ '\n'.join('- '+k+': '+json.dumps(v,ensure_ascii=False) for k,v in summary.items())+'\n\nNext locked action: resolve reported integrity/final-review gates before training; independent validation/test and baseline remain mandatory.\n'
    (ROOT/'REPORT.md').write_text(report,encoding='utf-8')
    # Includes raw API, receipts and actual manual final-review bytes. Manifest
    # excludes itself, so a recorded reviewer can never substitute untracked edits.
    names=[p for p in ROOT.rglob('*') if p.is_file() and p.name!='manifest.json']
    campaign.write(ROOT/'manifest.json',{'files':{str(p.relative_to(ROOT)).replace('\\','/'):sha(p) for p in sorted(names)},
                   'baseline_frozen_manifest_sha256':sha(BASE/'frozen-manifest.json'),'scope_sha256':packet['scope_sha256'],
                   'gate':gate,'train_ready':False})
    print(json.dumps(summary,ensure_ascii=False));return summary


if __name__=='__main__':run()
