"""Read-only source classification for coverage expansion, never semantic admission."""
import argparse
import hashlib
import json
import re
from collections import Counter,defaultdict
from pathlib import Path

from tools.data.improve_synthetic_pilot import family
from tools.data.repair_reranker_dataset import CORPUS,runtime_text_function
from tools.data.synthetic_500 import tt13_roots

ROOT=Path('reports/reranker-coverage-20261026')
BASE=Path('reports/reranker-ready-20261025/semantic-audit-v1/frozen-draft.jsonl')
SPLITS=Path('reports/synthetic-500-20261025/split-manifest.json')
LINKS=Path('reports/synthetic-500-20261025/citation-links.json')
LEGACY=Path('reports/reranker-ready-20261025/coverage-plan-baseline-20261026.json')

TABLE_MARKER=re.compile(r'\[Bảng tại PDF trang[^\]]*đã được chuyển[^\]]*\]',re.I)
SUBSTANTIVE=re.compile(r'\b(?:phải|không được|được miễn|miễn thu|thu bằng|tối thiểu|tối đa|có trách nhiệm|được tính|tính giá|bị phạt|phạt tiền|giá chỉ tính)\b',re.I)
IMPLEMENTATION=re.compile(r'hiệu lực thi hành|chịu trách nhiệm thi hành|nơi nhận|nếu có vướng mắc|nếu phát sinh vướng mắc',re.I)


def classify_content(text):
    """Content heuristics only; pending rows still need semantic/page qualification."""
    clean=text.strip()
    flags={'has_table_placeholder':bool(TABLE_MARKER.search(clean)),
           'mentions_form':bool(re.search(r'Mẫu\s+số|biểu mẫu|mẫu phiếu',clean,re.I)),
           'contains_external_reference':bool(re.search(r'Điều này|khoản \d+ Điều|theo quy định tại',clean,re.I))}
    if not clean:return 'empty','empty runtime passage',flags
    if all(not line.strip() or re.match(r'^\s*#{1,6}\s+',line) for line in clean.splitlines()):
        return 'heading_only','heading without rule body',flags
    has_blank=bool(re.search(r'\[Cần điền thông tin\]|\.{5,}|…{3,}',clean,re.I))
    starts_form=bool(re.match(r'^[\s#*]*(?:Mẫu\s+số\s*\S+|PHỤ LỤC[^\n]*\n[^\n]*(?:MẪU|PHIẾU))',clean,re.I))
    if has_blank and (flags['mentions_form'] or starts_form):return 'blank_form','form fields/blanks; not a legal rule',flags
    if starts_form and re.search(r'Họ và tên|Họ tên|Địa chỉ|Người đề nghị|Kính gửi',clean,re.I):
        return 'form_description','form content needs separate form-assistance qualification',flags
    if flags['has_table_placeholder']:
        residual=TABLE_MARKER.sub('',clean)
        if SUBSTANTIVE.search(residual):return 'normative_table_notes','explicit notes remain, but table cell values are unavailable',flags
        return 'table_placeholder','table-conversion marker is not numeric cell evidence',flags
    if re.search(r'(?m)^\s*\|.*\|.*\|',clean):
        return 'normative_table_pending','visible table needs row/column/unit/source-span verification',flags
    if IMPLEMENTATION.search(clean) and not SUBSTANTIVE.search(IMPLEMENTATION.sub('',clean)):
        return 'implementation_boilerplate','implementation/effective-date/contact material outside primary rule task',flags
    if re.search(r'thành phần hồ sơ|hồ sơ gồm|thủ tục|nộp hồ sơ|văn bản đề nghị|theo Mẫu số',clean,re.I):
        return 'normative_procedure','procedure wording; a form reference is not itself a blank form',flags
    return 'normative_rule_pending','requires source-relative semantic/subject/context qualification',flags


def classify_unit(chunk,passage,groups,existing,heldout_hashes,locators,tt13_root,source_revision=None):
    cid=chunk['chunk_id'];fam=family(cid);group=groups.get(fam)
    kind,kind_reason,flags=classify_content(passage)
    digest=hashlib.sha256(passage.encode()).hexdigest()
    locator=locators.get(chunk['doc_id'],{})
    url=locator.get('url');url=url.split('#')[0] if url else None
    page=chunk.get('page_start')
    if not group:
        status='excluded_unassigned_or_gold';reason='source family is outside frozen train/validation/test assignment; no automatic new split'
    elif group['split']!='train':
        status='excluded_heldout_split';reason='frozen '+group['split']+' group, never training positive or negative'
    elif digest in heldout_hashes:
        status='blocked_cross_split_exact_duplicate';reason='runtime passage exactly matches an outside-train passage'
    elif chunk['doc_id']=='TT-13-2025-BCA-P1' and tt13_root not in {6,7,9,10,11,12}:
        status='excluded_nonroad_or_mixed_domain';reason='TT13 root article outside road-only allowlist'
    elif not isinstance(page,int) or isinstance(page,bool) or page<1:
        status='excluded_missing_page';reason='no valid original PDF page locator'
    elif kind in {'empty','heading_only','blank_form','form_description','table_placeholder','implementation_boilerplate'}:
        status='excluded_'+kind;reason=kind_reason
    else:
        status='structural_pending_semantic';reason=kind_reason+'; this is NOT semantic qualification'
    question_ids=existing.get(cid,[])
    return {'source_id':cid,'chunk_id':cid,'doc_id':chunk['doc_id'],'source_family':fam,
            'source_group':group['id'] if group else None,'split':group['split'] if group else 'unassigned_or_gold',
            'source_kind':kind,'status':status,'qualification':status,'semantic_qualified':False,
            'qualification_reason':reason,'reasons':[reason],'content_flags':flags,
            'runtime_passage':passage,'passage_hash':digest,'source_revision':source_revision or chunk.get('content_hash'),
            'page_start':page,'page_end':chunk.get('page_end'),'source_md':chunk.get('source_md'),
            'canonical_pdf_id':url or chunk.get('source_pdf'),'source_pdf_hash':chunk.get('source_pdf_hash'),
            'pdf_url':url+'#page='+str(page) if url and page else None,
            'pdf_locator_provenance':'Existing citation mapping; no network/PDF-content hash validation in this read-only inventory.',
            'existing_question_ids':question_ids,'source_used':bool(question_ids),
            'tt13_root_article':tt13_root if chunk['doc_id']=='TT-13-2025-BCA-P1' else None,
            'semantic_risks':['subject/condition/exception completeness not yet judged','near-duplicate/related-rule leakage beyond exact text not yet assessed']}


def prepare():
    ROOT.mkdir(parents=True,exist_ok=True)
    chunks=[json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines() if l.strip()]
    base=[json.loads(l) for l in BASE.read_text(encoding='utf-8').splitlines() if l.strip()]
    split=json.loads(SPLITS.read_text(encoding='utf-8'));groups={f:g for g in split['groups'] for f in g['families']}
    roots=tt13_roots(chunks);textfn=runtime_text_function()
    passages={c['chunk_id']:textfn(c) for c in chunks}
    outside_hashes={hashlib.sha256(passages[c['chunk_id']].encode()).hexdigest() for c in chunks
                    if family(c['chunk_id']) not in groups or groups[family(c['chunk_id'])]['split']!='train'}
    existing=defaultdict(list)
    for q in base:existing[q['positive_chunk_id']].append(q['id'])
    locators={r['doc_id']:r for r in json.loads(LINKS.read_text(encoding='utf-8'))['links'] if r.get('url')}
    revision=hashlib.sha256(CORPUS.read_bytes()).hexdigest()
    rows=[classify_unit(c,passages[c['chunk_id']],groups,existing,outside_hashes,locators,roots.get(c['chunk_id']),revision) for c in chunks]
    legacy=json.loads(LEGACY.read_text(encoding='utf-8'))
    legacy_ids=set(legacy['unused_chunk_ids'])|set(existing)
    for r in rows:r['legacy_structural_pool']=r['chunk_id'] in legacy_ids
    # Preserve an existing positive source as canonical before an unused alias.
    candidates=sorted((r for r in rows if r['status']=='structural_pending_semantic'),key=lambda r:(not r['source_used'],r['chunk_id']))
    canonical={}
    for r in candidates:
        prior=canonical.get(r['passage_hash'])
        if prior:
            r.update(status='duplicate_train_content',qualification='duplicate_train_content',
                     canonical_source_id=prior['source_id'],qualification_reason='identical runtime passage to canonical train source',
                     reasons=['identical runtime passage to '+prior['source_id']])
            prior.setdefault('equivalent_source_ids',[]).append(r['source_id'])
        else:canonical[r['passage_hash']]=r
    pending=[r for r in rows if r['status']=='structural_pending_semantic']
    (ROOT/'source-inventory.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    summary={'gate':'PASS_STRUCTURAL_INVENTORY_ONLY','corpus_chunks':len(chunks),'inventory_rows':len(rows),
             'base_questions':len(base),'base_positive_chunks':len(existing),'all_dispositions':dict(Counter(r['status'] for r in rows)),
             'all_content_kinds':dict(Counter(r['source_kind'] for r in rows)),
             'train_family_chunks':sum(r['split']=='train' for r in rows),'unique_pending_sources':len(pending),
             'pending_used_sources':sum(r['source_used'] for r in pending),'pending_unused_sources':sum(not r['source_used'] for r in pending),
             'legacy_pool_rows':sum(r['legacy_structural_pool'] for r in rows),
             'pending_legacy_pool_sources':sum(r['legacy_structural_pool'] for r in pending),
             'pending_by_doc':dict(Counter(r['doc_id'] for r in pending)),
             'unmapped_pdf_locators':sum(not r['canonical_pdf_id'] for r in rows),
             'semantic_qualified_sources':0,'generation_calls':0,
             'next_locked_action':'Semantically qualify candidate facts, subject/condition completeness and cross-source relations before creating any generation slot.',
             'alias_coverage_note':'existing_question_ids refers to this exact chunk; include queries of equivalent_source_ids when assessing canonical-source novelty.',
             'hashes':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [CORPUS,BASE,SPLITS,LINKS]},
             'source_inventory_sha256':hashlib.sha256((ROOT/'source-inventory.jsonl').read_bytes()).hexdigest(),
             'limitations':['Structural/content heuristic dispositions only; no legal completeness certification.',
                            'Exact cross-split duplicates blocked; near similarity, semantic equivalence and amendment relationships still need qualification.',
                            'Unassigned/Gold sources never granted train membership automatically.',
                            'PDF URLs copied from prior registry, no network validation or invented PDF hashes.',
                            'Normative table notes may support their visible notes; missing table cell data cannot be inferred.']}
    (ROOT/'source-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    assert len(rows)==len(chunks) and len({r['source_id'] for r in rows})==len(rows)
    assert all(r['split']=='train' and r['semantic_qualified'] is False for r in pending)
    print(json.dumps(summary,ensure_ascii=False))
    return rows,summary


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prepare'],nargs='?',default='prepare')
    parser.parse_args();prepare()


if __name__=='__main__':main()
