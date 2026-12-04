"""Opt-in exact reference-span correction, not a semantic/legal truth gate."""
from copy import deepcopy
import re
from traffic_rag.runtime.source_verification import normalize_text

VERSION='role-aware-law-title-year-v1'
NUMBER_CODE='legal_candidate_number_unsupported'


def numeric_values(text):
    return {str(int(v)) if v.isdigit() else v for v in re.findall(r'\b\d+(?:[.,]\d+)*\b',text)}


def reference_audit(answer, cited_chunks):
    folded=normalize_text(answer)
    answer_without_list_ordinals=re.sub(r'(?m)^\s*\d+[.)]\s+',' ',str(answer or ''))
    baseline=normalize_text(answer_without_list_ordinals)
    # Match the legacy guard's existing labelled symbol/location treatment.
    for c in cited_chunks:
        symbol=normalize_text(str(c.get('official_symbol') or ''))
        if symbol:
            baseline=re.sub(rf'\b(?:thong tu|nghi dinh|luat)(?: so)? {re.escape(symbol)}\b',' ',baseline)
        for part in str(c.get('chunk_id') or '').split('::'):
            loc=re.fullmatch(r'(dieu|khoan)_(\d+[a-z]?)',part)
            if loc:baseline=re.sub(rf'\b{loc[1]} {re.escape(loc[2])}\b',' ',baseline)
    masks=[]
    for c in cited_chunks:
        did=str(c.get('doc_id') or '')
        identity=re.fullmatch(r'LAW-[A-Z0-9-]+-(\d{4})(?:-P[12])?',did)
        symbol=re.fullmatch(r'\d+/(\d{4})/QH\d+',str(c.get('official_symbol') or ''))
        title=re.sub(r'\s*[-–]\s*phần\s+[12]\s*$','',str(c.get('title') or ''),flags=re.I)
        title=normalize_text(title)
        if (not identity or not symbol or identity[1]!=symbol[1]
                or not title.startswith('luat ') or re.search(r'\d',title)
                or len(title.split())<3 or len(title)>400):continue
        year=identity[1]
        for m in re.finditer(rf'\b{re.escape(title)} (?P<year>{year})\b',baseline):
            # A malformed phrase ending in a quantity unit is not exempted.
            if re.match(r'\s+(?:dong|vnd|trieu|ty|diem|phut|gio|tuoi|km|mg|nguoi|phan tram)\b',baseline[m.end():]):continue
            masks.append({'start':m.start('year'),'end':m.end('year'),
                          'year':year,'role':'cited_law_name_year',
                          'chunk_id':c['chunk_id'],'official_symbol':c['official_symbol'],
                          'full_normalized_reference':m[0]})
    chars=list(baseline)
    for m in masks:chars[m['start']:m['end']]=[' ']*(m['end']-m['start'])
    scoped=''.join(chars)
    body=normalize_text(' '.join(str(c.get(k) or '') for c in cited_chunks for k in ('text','content','excerpt')))
    evidence=numeric_values(body)
    return {'version':VERSION,'offset_space':'normalized-legacy-numeric-answer',
            'reference_masks':masks,'legacy_unsupported':sorted(numeric_values(baseline)-evidence),
            'role_aware_unsupported':sorted(numeric_values(scoped)-evidence),
            'semantic_quantities_verified':False}


def apply_numeric_roles(original, *, answer, citations, admitted_chunks):
    """Preserve every nonnumeric issue; requires recomputed legacy parity."""
    result=deepcopy(original)
    source_by_id={c['chunk_id']:c for c in admitted_chunks}
    cited=[source_by_id[s] for s in citations if s in source_by_id]
    audit=reference_audit(answer,cited)
    original_numeric=any(i['code']==NUMBER_CODE for i in original.get('issues',[]))
    parity=(bool(audit['legacy_unsupported'])==original_numeric
            and len(audit['legacy_unsupported'])==original.get('metrics',{}).get('legal_candidate_unsupported_number_count',0))
    changed=False
    if parity and original_numeric and audit['reference_masks'] and not audit['role_aware_unsupported']:
        result['issues']=[i for i in result['issues'] if i['code']!=NUMBER_CODE]
        result['metrics']['legal_candidate_unsupported_number_count']=0
        # Only this exact issue can be discharged. Other rejection reasons stay.
        if not result['issues'] and original['verdict']=='rejected' and cited and all(s in source_by_id for s in citations):
            result['verdict']='passed'
        changed=True
    result['numeric_role_audit']={**audit,'legacy_parity':parity,'numeric_issue_removed':changed}
    result['role_guard_version']=VERSION
    return result
