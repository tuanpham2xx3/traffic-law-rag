"""Inventory and allocate a bounded next question wave from accepted source spans."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from functools import lru_cache

H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')


def norm(s): return ' '.join(s.split())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p): return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
def canonical(value):
    doc,tail=value.split('::',1)
    return re.sub(r'-PART\d+$','',doc)+'::'+tail


@lru_cache(maxsize=24)
def source_layout(source):
    normalized=norm(source)
    headings=[]
    for match in re.finditer(r'(?m)^Điều\s+(\d+[a-z]?)\.\s*[^\n]+',source,re.I):
        headings.append((len(norm(source[:match.start()])),match.group(1).lower(),match.group(0)))
    return normalized,headings


def inspect_unit(unit, chunk, eligibility, source_text, tokenizer):
    """Conservative source/context feasibility; final semantic/pair review stays pending."""
    reasons=[]
    if not eligibility: reasons.append('family_not_authoring_eligible')
    if unit.get('disposition')!='normative_answer_unit': reasons.append('not_normative_answer_unit')
    if not chunk: return reasons+['no_exact_chunk_match'],{}
    passage=chunk.get('text','')
    if not passage.strip():return reasons+['empty_passage'],{}
    normalized_source,headings=source_layout(source_text)
    location=normalized_source.find(norm(passage))
    if location<0: reasons.append('passage_not_contiguous_in_accepted_source')
    article=(chunk.get('article_path') or {}).get('article') or ''
    number=re.search(r'(\d+[a-z]?)',article,re.I)
    heading=None
    if number:
        match=re.search(r'(?m)^Điều\s+'+re.escape(number.group(1))+r'\.\s*[^\n]+',source_text)
        if match:heading=match.group(0)
    if not heading:reasons.append('canonical_article_heading_unverified')
    if heading and location>=0:
        heading_at=normalized_source.find(norm(heading))
        if heading_at>location:reasons.append('passage_precedes_canonical_heading')
        owners=[h for h in headings if h[0]<=location]
        if not owners or owners[-1][1]!=number.group(1).lower():
            reasons.append('containing_source_article_mismatch')
        next_heading=next((h[0] for h in headings if h[0]>location),len(normalized_source)+1)
        if location+len(norm(passage))>next_heading:
            reasons.append('passage_crosses_article_boundary')
        if normalized_source.find(norm(passage),location+1)>=0:
            reasons.append('ambiguous_repeated_source_span')
    if re.search(r'Nơi nhận:|KT\. BỘ TRƯỞNG|^\s*Phụ lục',passage,re.M):
        reasons.append('administrative_or_appendix_boundary')
    if '|' in passage or re.search(r'Các bước thực hiện|Các lỗi bị trừ điểm|Yêu cầu đạt được',passage,re.I):
        reasons.append('table_or_form_fragment_requires_separate_review')
    if re.search(r'cai nghiện ma túy|lực lượng tham gia bảo vệ an ninh|bảo hiểm cháy|phòng cháy và chữa cháy',passage,re.I):
        reasons.append('unrelated_or_mixed_domain_passage')
    # Bind domain to the actual source chapter rather than the document ID.
    chapter=''
    if location>=0:
        chapters=list(re.finditer(r'Chương\s+[IVX]+\b',normalized_source[:location]))
        if chapters:
            start=chapters[-1].start()
            chapter=normalized_source[start:location].split('Điều ',1)[0].strip()
    if re.search(r'BẢO HIỂM CHÁY|BẢO HIỂM BẮT BUỘC.*(?:CÔNG TRÌNH|ĐẦU TƯ XÂY DỰNG)',chapter,re.I):
        reasons.append('source_chapter_outside_road_traffic_domain')
    # A reserved 96-token query is a feasibility estimate, not a final runtime claim.
    token_count=len(tokenizer.encode(passage,add_special_tokens=False).ids)
    if token_count>280:reasons.append('passage_exceeds_280_token_feasibility_budget')
    if token_count<20:reasons.append('heading_or_fragment_too_short')
    if passage.rstrip().endswith(':'):reasons.append('open_enumeration_fragment')
    return sorted(set(reasons)),{'canonical_article_heading':heading,'source_chapter':chapter,
                                'passage_tokens':token_count,'reserved_query_tokens':96,
                                'semantic_scope_review_pending':True,'final_pair384_pending':True}


def allocate(candidates,size):
    remaining=list(candidates);selected=[];topics=Counter();docs=Counter();families=set()
    # Each selected family contributes a new answer-unit slot; topic balancing is
    # diagnostic allocation only, never a representativeness certification.
    while remaining and len(selected)<size:
        best=max(remaining,key=lambda c:(-topics[c['unit']['topic']],-docs[c['unit']['instrument']],
            int('amendment_or_validity' in c['unit'].get('complexity_flags',[])),
            c['unit'].get('complexity_score',0),-c['context']['passage_tokens'],c['unit']['unit_id']))
        selected.append(best);families.add(canonical(best['unit']['article_family']))
        topics[best['unit']['topic']]+=1;docs[best['unit']['instrument']]+=1
        remaining=[c for c in remaining if canonical(c['unit']['article_family']) not in families]
    return selected


def previously_authored_families(h):
    """Return canonical families already used by prior source-relative waves.

    Allocation plans are not questions; keep their families available until a
    question draft actually exists. The completed wave24 draft must be excluded
    alongside the earlier reviewed/drafted question artifacts.
    """
    previous={r['canonical_family'] for d in ('expansion-authoring-pilot-v3','expansion-authoring-wave-v1')
              for r in rows(h/d/'reviewed-rows.jsonl')}
    previous|={r['packet']['canonical_family'] for r in rows(h/'source-relative-question-codex-v1/questions.jsonl')}
    previous|={r['packet']['canonical_family'] for r in rows(h/'source-relative-question-wave24-draft-v1/questions.jsonl')}
    return previous


def run(root,output,tokenizer_path,size=24):
    if output.exists():raise FileExistsError(output)
    from tokenizers import Tokenizer
    from tools.data.amendment_train_promotion import _verify_manifest
    h=root/H;scope=h/'source-relative-authoring-eligibility-v2'
    prior_dirs=(h/'expansion-authoring-pilot-v3',h/'expansion-authoring-wave-v1',
                h/'source-relative-question-codex-v1',h/'source-relative-question-wave24-draft-v1')
    for folder in (scope,h/'coverage-inventory-v2',h/'train-chunk-revision-v2',*prior_dirs):
        issues=_verify_manifest(root,folder)
        if issues:raise ValueError(issues)
    eligible={r['canonical_family']:r for r in rows(scope/'eligible-authoring-families.jsonl')}
    previous=previously_authored_families(h)
    chunks=rows(h/'train-chunk-revision-v2/chunks.jsonl')
    chunk_map=defaultdict(list)
    for c in chunks:chunk_map[(re.sub(r'-PART\d+$','',c['doc_id']),c['text'])].append(c)
    tokenizer=Tokenizer.from_file(str(tokenizer_path));tokenizer.no_truncation()
    accepted_sources={};source_bindings=[]
    for e in eligible.values():
        for b in e['accepted_source_files']:
            p=root/b['path']
            if b['sha256'] not in accepted_sources:
                if sha(p)!=b['sha256']:raise ValueError('accepted_source_hash_mismatch')
                accepted_sources[b['sha256']]=p.read_text(encoding='utf-8');source_bindings.append(p)
    inventory=[];candidates=[]
    for unit in rows(h/'coverage-inventory-v2/answer-units.jsonl'):
        family=canonical(unit['article_family']);eligibility=eligible.get(family)
        matches=chunk_map.get((unit['instrument'],unit['text']),[])
        chunk=next((c for c in matches if c.get('source_revision_sha256') in accepted_sources),None)
        source=accepted_sources.get((chunk or {}).get('source_revision_sha256'),'')
        reasons,context=inspect_unit(unit,chunk,eligibility,source,tokenizer)
        if family in previous:reasons.append('family_already_authored')
        record={'unit_id':unit['unit_id'],'canonical_family':family,'topic':unit['topic'],
                'reasons':sorted(set(reasons)),'eligible_for_packet':not reasons,'context':context}
        inventory.append(record)
        if not reasons:candidates.append({'unit':unit,'chunk':chunk,'eligibility':eligibility,'context':context})
    selected=allocate(candidates,size)
    if len(selected)!=size:raise ValueError(f'insufficient_feasible_families:{len(selected)}')
    packets=[]
    for i,item in enumerate(selected,1):
        u,c=item['unit'],item['chunk']
        packets.append({'schema':'amendment-question-wave-packet-v1','packet_id':f'amendment-wave-{i:03d}',
            'canonical_family':canonical(u['article_family']),'answer_unit_id':u['unit_id'],
            'doc_id':u['instrument'],'topic':u['topic'],'complexity_flags':u.get('complexity_flags',[]),
            'assigned_style':['natural_language','direct','noisy','multi_intent'][(i-1)%4],
            'source':{'chunk_id':c['chunk_id'],'passage':c['text'],
                'passage_sha256':hashlib.sha256(c['text'].encode()).hexdigest(),
                **{k:c.get(k) for k in ('source_revision_sha256','source_edition','source_md','page_start','page_end','article_path')}},
            'context_preflight':item['context'],'eligibility':item['eligibility'],'train_admitted':False})
    output.mkdir(parents=True)
    def save_jsonl(name,data):(output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    save_jsonl('unit-feasibility.jsonl',inventory);save_jsonl('packets.jsonl',packets)
    feasible_families={canonical(c['unit']['article_family']) for c in candidates}
    selected_families={p['canonical_family'] for p in packets}
    family_rows=[]
    for f in sorted(eligible):
        family_rows.append({'canonical_family':f,'status':'already_authored' if f in previous else
            'selected_this_wave' if f in selected_families else 'feasible_unselected' if f in feasible_families else 'no_feasible_answer_unit'})
    save_jsonl('family-coverage.jsonl',family_rows)
    summary={'gate':'PASS_QUESTION_WAVE_ALLOCATION','passed':True,'source_eligible_families':len(eligible),
        'excluded_previously_authored_families':len(previous),'inventory_answer_units':len(inventory),
        'feasible_units':len(candidates),'feasible_new_families':len(feasible_families),
        'selected_new_families':len(selected_families),'selected_topic_counts':dict(Counter(p['topic'] for p in packets)),
        'selected_doc_counts':dict(Counter(p['doc_id'] for p in packets)),
        'exclusion_reason_counts':dict(Counter(r for x in inventory for r in x['reasons'])),
        'family_dispositions':dict(Counter(r['status'] for r in family_rows)),
        'representativeness_certified':False,'final_pair384_pending':True,'semantic_review_pending':True,'train_admitted':False}
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    inputs=[scope/'manifest.json',scope/'eligible-authoring-families.jsonl',h/'coverage-inventory-v2/answer-units.jsonl',
            h/'train-chunk-revision-v2/chunks.jsonl',tokenizer_path,*set(source_bindings)]
    inputs.extend(p for d in prior_dirs for p in (d/'manifest.json',d/'reviewed-rows.jsonl' if (d/'reviewed-rows.jsonl').exists() else d/'questions.jsonl'))
    manifest={'inputs':{str(p.resolve()):sha(p) for p in inputs},
              'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument('--output',type=Path,required=True);p.add_argument('--tokenizer',type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.root.resolve(),a.output.resolve(),a.tokenizer.resolve()),ensure_ascii=False))
