"""Create-only textual overlap dispositions and source-bound temporal schedules.

Clearing a coarse same-target/time diagnostic is not legal closure. All source,
target edition, transition and appendix obligations survive this audit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1'
PARENT=BASE/'amendment-harness-v1/integrated-v5/audit'


def sha(value):
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode('utf-8')).hexdigest()


def normalized(value):
    return ' '.join(value.split())


def term_pair(edge):
    old=edge.get('replacement_term_from'); new=edge.get('replacement_term_to')
    if old and new:return normalized(old),normalized(new)
    quote=normalized(edge['operative_quote'])
    match=re.search(r'Thay thế cụm từ [“\"](.+?)[”\"] bằng cụm từ [“\"](.+?)[”\"]',quote)
    return match.groups() if match else None


def replacement_payload(edge):
    quote=edge['operative_quote']
    # Source's outer replacement quotation begins after the operative directive.
    start=re.search(r'[“\"](?:[a-zđ]|\d+)\)',quote) or re.search(r'[“\"]\d+\.',quote)
    if not start:return None
    body=quote[start.start()+1:]
    point=re.search(r'điểm\s+([a-zđ])',edge['target_provisions'][0])
    if point:
        match=re.search(r'(?:^|[“\"\n])'+point[1]+r'\)',body)
        if not match:return None
        body=body[match.start():]
        # A sibling quoted point begins a different replacement payload.
        end=re.search(r'\n[“\"][a-zđ]\)',body[1:])
        if end:body=body[:end.start()+1]
    return normalized(body)


def classify_group(edges):
    phrases=[edge for edge in edges if edge['scope_kind']=='phrase' and edge['operation']=='replaces']
    pairs=[term_pair(edge) for edge in phrases]
    if len(phrases)==len(edges) and all(pairs):
        interaction=[]
        for i,(old,new) in enumerate(pairs):
            for j,(other_old,other_new) in enumerate(pairs):
                if i>=j:continue
                if old in other_old or other_old in old or old in other_new or other_old in new:
                    interaction.append([i,j])
        if not interaction:
            return 'compatible_distinct_phrase_substitutions',True,{
                'term_pairs':[{'from':old,'to':new} for old,new in pairs],
                'reason':'Each directive names a distinct non-overlapping old phrase; neither replacement introduces the old phrase of another directive. They can coexist on the same provision without different replacement values for one phrase.'}
    amendments=[edge for edge in edges if edge['operation']=='amends' and edge['scope_kind']=='provision']
    if len(amendments)==1 and len(phrases)==len(edges)-1 and all(pairs):
        body=replacement_payload(amendments[0])
        if body is not None:
            checks=[{'from':old,'to':new,'old_occurrences':body.count(old),'new_occurrences':body.count(new)} for old,new in pairs]
            if all(check['old_occurrences']==0 for check in checks):
                return 'compatible_replacement_body_supersedes_old_term',True,{
                    'replacement_body':body,'replacement_body_sha256':sha(body),'term_checks':checks,
                    'reason':'The quoted complete replacement provision no longer contains the old term. The same-instrument term substitution therefore has no additional remaining occurrence in that replacement payload; no competing text value is asserted. This does not settle applicability or target edition.'}
    repeals=[edge for edge in edges if edge['operation']=='repeals']
    if len(repeals)==1 and len(phrases)==len(edges)-1 and all(pairs):
        return 'terminal_repeal_with_immaterial_phrase_change',True,{
            'terminal_edge_id':repeals[0]['edge_id'],
            'reason':'The source expressly repeals the exact target provision at the same commencement. A phrase rename does not keep that provision in force. Preserve both historical directives; this disposition only clears a competing-current-text diagnostic.'}
    if any(edge['scope_kind']=='appendix' for edge in edges):
        return 'blocked_appendix_payload_composition',False,{
            'reason':'Whole appendix/form replacement overlaps a term substitution. The new appendix payload must be inspected to establish whether the old term survives or whether the new form already incorporates the terminology. Directive headings alone do not establish that composition.'}
    return 'blocked_textual_composition_requires_review',False,{
        'reason':'The quoted payload does not establish disjoint or idempotent composition under this bounded contract.'}


def nd236_schedules(edges,binding):
    source_quote='2. Quy định xây dựng Cơ sở dữ liệu về xe cơ giới nước ngoài do người nước ngoài điều khiển tham gia giao thông tại Việt Nam; Cơ sở dữ liệu về đơn vị kinh doanh vận tải và phù hiệu xe kinh doanh vận tải tại khoản 2 Điều 2 Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2027.'
    source_image=next(conflict['reviewed_images'][0] for conflict in binding['source_internal_reference_conflicts'])
    delayed={
        'a':'Cơ sở dữ liệu về xe cơ giới nước ngoài do người nước ngoài điều khiển tham gia giao thông tại Việt Nam',
        'b':'Cơ sở dữ liệu về đơn vị kinh doanh vận tải và phù hiệu xe kinh doanh vận tải'}
    rows=[]
    for edge in edges:
        if edge.get('temporal_binding_status')!='requires_phrase_schedule_split':continue
        target=edge['target_provisions'][0]
        point=target.rsplit('điểm',1)[1]
        quote=normalized(edge['operative_quote'])
        match=re.search(r'(?:[“\"]| )'+point+r'\) ',quote)
        assert match,edge['edge_id']
        tail=quote[match.start():]
        end=re.search(r' [bcd]\) ',tail[3:])
        payload=tail[:end.start()+3] if end else tail
        # Keep exact normalized point payload and explicitly split only the two
        # database descriptions that Article18(2) names, not entire points a/b.
        phrase=delayed.get(point)
        if phrase:assert phrase in payload
        segments=[{'effective_from':'2026-07-01','scope':'point payload excluding specifically delayed database phrase' if phrase else 'complete point payload',
                   'payload':payload,'excluded_exact_spans':[phrase] if phrase else []}]
        if phrase:segments.append({'effective_from':'2027-07-01','scope':'exact database phrase','payload':phrase})
        rows.append({'edge_id':edge['edge_id'],'target_provision':target,'source_provision':edge['source_provision'],
            'parent_quote_sha256':edge['operative_quote_sha256'],'point_payload':payload,
            'point_payload_sha256':sha(payload),'schedules':segments,
            'effective_source_provision':'ND-236-2026 Điều18(1),(2)','exception_quote':source_quote,
            'exception_quote_sha256':sha(source_quote),'exception_quote_origin':'Codex visual transcription of official PDF physical page14; whitespace normalized',
            'reviewed_image':source_image,'reviewer':'Codex','temporal_schedule_status':'phrase_scope_resolved',
            'source_internal_reference_conflict_separate':True,'full_closure':False,'admitted':False})
    return rows


def embedded_dates(edges):
    date_re=re.compile(r'(?:Từ ngày|từ ngày|chậm nhất[^\n.]*ngày)\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})')
    rows=[];seen=set()
    for edge in edges:
        for match in date_re.finditer(edge['operative_quote']):
            iso=f'{int(match[3]):04}-{int(match[2]):02}-{int(match[1]):02}'
            if iso==edge.get('effective_from'):continue
            key=(edge['edge_id'],iso,match.start())
            if key in seen:continue
            seen.add(key)
            rows.append({'edge_id':edge['edge_id'],'source_doc':edge['source_doc'],'source_provision':edge['source_provision'],
                'target_provision':edge['target_provisions'][0],'embedded_date':iso,'document_commencement':edge.get('effective_from'),
                'quote':match[0],'quote_start':match.start(),'operative_quote_sha256':edge['operative_quote_sha256'],
                'status':'requires_subprovision_schedule_review',
                'reason':'Date inside operative replacement payload may apply only to a sub-duty, not the entire provision. Do not propagate it to all target text.'})
    return rows


def resolve_embedded_date_scopes(edges,witnesses):
    """Keep enactment date separate from the start of a quoted sub-duty."""
    by_id={edge['edge_id']:edge for edge in edges}
    rows=[]
    for witness in witnesses:
        edge=by_id[witness['edge_id']]
        body=replacement_payload(edge)
        date_quote=normalized(witness['quote'])
        if body is None:
            status='blocked_replacement_payload_scope';applicable=None;duty=None
        elif date_quote not in body:
            status='unaffected_sibling_payload';applicable=False;duty=None
        else:
            status='subduty_schedule_source_bound';applicable=True
            start=witness['quote_start'];end=edge['operative_quote'].find('\n',start)
            end=len(edge['operative_quote']) if end<0 else end
            duty=edge['operative_quote'][start:end].strip()
            assert duty in edge['operative_quote']
        rows.append({'edge_id':edge['edge_id'],'source_doc':edge['source_doc'],
            'source_provision':edge['source_provision'],'target_provision':edge['target_provisions'][0],
            'parent_quote_sha256':edge['operative_quote_sha256'],'scoped_replacement_payload':body,
            'operation_effective_from':edge['effective_from'],'delayed_duty_applies_to_this_target':applicable,
            'obligation_effective_from':witness['embedded_date'] if applicable else None,
            'obligation_quote':duty,'obligation_quote_sha256':sha(duty) if duty else None,
            'status':status,'reason':
                'Date belongs to another quoted sibling point in the shared source packet; keep this target at the general commencement.' if applicable is False else
                'The source introduces/replaces this provision at general commencement but expressly starts only the quoted duty on its later date. Do not postpone unrelated duties or erase the amendment event.',
            'evidence':edge['evidence'],'reviewer':'Codex','full_closure':False,'admitted':False})
    return rows


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    registry_path=PARENT/'normalized-registry.json';results_path=PARENT/'edge-results.jsonl'
    registry=json.loads(registry_path.read_text(encoding='utf-8'))
    results=[json.loads(line) for line in results_path.read_text(encoding='utf-8').splitlines()]
    flagged={row['edge_id'] for row in results if 'same_target_time_conflict_requires_review' in row['issues']}
    groups=defaultdict(list)
    for edge in registry['edges']:
        if edge['edge_id'] in flagged:groups[(edge['target_doc'],edge['target_provisions'][0],edge['effective_from'])].append(edge)
    decisions=[];group_rows=[]
    for key,edges in sorted(groups.items()):
        disposition,clear,proof=classify_group(edges)
        group_id='overlap_'+sha(json.dumps(key,ensure_ascii=False))[:20]
        group_rows.append({'group_id':group_id,'target_doc':key[0],'target_provision':key[1],'effective_from':key[2],
            'edge_ids':[edge['edge_id'] for edge in edges],'disposition':disposition,'clear_coarse_overlap_flag':clear,
            'proof':proof,'reviewer':'Codex',
            'operative_sources':[{'edge_id':edge['edge_id'],'source_doc':edge['source_doc'],'source_provision':edge['source_provision'],
                'operative_quote':edge['operative_quote'],'operative_quote_sha256':edge['operative_quote_sha256'],'evidence':edge['evidence']} for edge in edges]})
        decisions.extend({'edge_id':edge['edge_id'],'group_id':group_id,'disposition':disposition,
            'clear_coarse_overlap_flag':clear,'full_closure':False,'admitted':False} for edge in edges)
    binding_path=BASE/'amendment-harness-v1/bca-source-binding-v1.json'
    schedules=nd236_schedules(registry['edges'],json.loads(binding_path.read_text(encoding='utf-8')))
    pending=embedded_dates(registry['edges'])
    embedded_schedules=resolve_embedded_date_scopes(registry['edges'],pending)
    assert {row['edge_id'] for row in decisions}==flagged
    assert len(decisions)==71 and len(schedules)==4
    summary={'schema':'amendment-overlap-temporal-audit-v1','reviewer':'Codex','overlap_edges':len(decisions),
        'overlap_groups':len(group_rows),'clear_coarse_overlap_edges':sum(row['clear_coarse_overlap_flag'] for row in decisions),
        'blocked_overlap_edges':sum(not row['clear_coarse_overlap_flag'] for row in decisions),
        'group_dispositions':dict(Counter(row['disposition'] for row in group_rows)),
        'nd236_schedules_resolved':len(schedules),'embedded_date_obligations':len(pending),
        'nd218_delayed_subduties':sum(row['delayed_duty_applies_to_this_target'] is True for row in embedded_schedules),
        'nd218_sibling_date_false_associations':sum(row['delayed_duty_applies_to_this_target'] is False for row in embedded_schedules),
        'source_internal_reference_conflict_preserved':True,'full_closure':False,'admitted':False,
        'inputs':[{'path':str(path.relative_to(ROOT)),'sha256':sha(path.read_bytes())} for path in [registry_path,results_path,binding_path]]}
    args.output.mkdir(parents=True,exist_ok=False)
    for name,data in [('summary',summary),('overlap-groups',group_rows),('decisions',decisions),('nd236-schedules',schedules),('embedded-date-obligations',pending),('nd218-schedules',embedded_schedules)]:
        (args.output/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()
