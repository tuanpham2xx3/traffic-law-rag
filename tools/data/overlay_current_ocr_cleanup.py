"""Overlay current-draft cleanup receipts into a new unapproved revision.

Unlike original-raw line reviews, packet text here is the previous draft.
Original raw text stays immutable and issue offsets explicitly target that
previous draft. No saved page-result or qualified flag grants admission.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.data.overlay_ocr_review_drafts import load_drafts, verify_file
from tools.ops.run_ocr_draft_cleanup import build_page_result, text_sha, validate_task
from tools.ops.run_remaining_source_ocr_wave import digest, read
from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.gemini_ocr_review import OcrReviewError
from traffic_corpus.ingestion.line_ocr_review import make_packet
from traffic_corpus.ingestion.ocr_v2 import _page_png


class NoValidCleanupResponse(ValueError):
    """Source identity verified, but provider has no usable review response."""

    def __init__(self,rejected,inputs):
        super().__init__('No verifiable cleanup raw response')
        self.rejected=rejected
        self.inputs=inputs


def prepare_cleanup_page(folder):
    """Rebuild packet from pinned source; rejudge raw response, not old flags."""
    folder=Path(folder).resolve()
    binding_path=folder/'draft-binding.json';packet_path=folder/'source-packet.json'
    task=read(binding_path);packet=read(packet_path)
    validate_task(task)
    if folder.name!=f"p{task['page']:04d}" or folder.parent.name!=task['doc_id']:
        raise ValueError('Cleanup folder/page identity mismatch')
    rebuilt=make_packet(task['doc_id'],task['page'],task['current_draft_text'],
        _page_png(Path(task['source_pdf']),task['page'],dpi=160),task['source_sha256'],
        prompt_version=packet['prompt_version'])
    if json.dumps(rebuilt,sort_keys=True)!=json.dumps(packet,sort_keys=True):
        raise ValueError('Cleanup packet/current draft/PDF image mismatch')
    paths=sorted(list(folder.glob('attempt-*.response.json'))+[folder/'cache.response.json'],reverse=True)
    rejected=[];inputs={str(binding_path):digest(binding_path),str(packet_path):digest(packet_path)}
    for path in paths:
        if not path.is_file():continue
        inputs[str(path)]=digest(path)
        try:
            response=read(path);result=build_page_result(task,packet,response)
            result['receipt_provenance']=dict(binding_path=str(binding_path),binding_sha256=digest(binding_path),
                packet_path=str(packet_path),packet_sha256=digest(packet_path),response_path=str(path),response_sha256=digest(path))
            result['rejected_receipts']=rejected
            return result
        except (OcrReviewError,ValueError,KeyError,TypeError,IndexError) as error:
            rejected.append(dict(path=str(path),sha256=digest(path),error_type=type(error).__name__))
    raise NoValidCleanupResponse(rejected,inputs)


def verify_current_identity(current,result,root,expected_manifest):
    root=Path(root).resolve();doc,page=result['doc_id'],result['page']
    for key,value in [('doc_id',doc),('page',page),('source_sha256',result['source_sha256'])]:
        if type(current.get(key)) is not type(value) or current[key]!=value:
            raise ValueError('Current cleanup source/page identity mismatch')
    if Path(result['root']).resolve()!=root or result['root_manifest_sha256']!=expected_manifest:
        raise ValueError('Cleanup belongs to another parent revision')
    if (Path(result['draft_path']).resolve()!=root/doc/'review-draft.md'
            or Path(result['page_ledger_path']).resolve()!=root/doc/'page-ledger.jsonl'):
        raise ValueError('Cleanup draft path mismatch')
    if (current['raw_text']!=result['original_raw_text'] or text_sha(current['raw_text'])!=result['original_raw_sha256']
            or current['text']!=result['current_draft_text'] or text_sha(current['text'])!=result['current_draft_sha256']):
        raise ValueError('Original raw/current draft identity mismatch')
    if Path(current['source_pdf']).resolve()!=Path(result['source_pdf']).resolve():
        raise ValueError('Cleanup PDF path mismatch')


def overlay(root,expected_manifest,cleanup_root,expected_checkpoint,output):
    root,cleanup_root,output=map(lambda p:Path(p).resolve(),(root,cleanup_root,output))
    if output.exists() or any(output==p or output.is_relative_to(p) or p.is_relative_to(output) for p in (root,cleanup_root)):
        raise ValueError('New separate output revision required')
    manifest,docs=load_drafts(root,expected_manifest)
    checkpoint_path=verify_file(cleanup_root/'checkpoint.json',expected_checkpoint)
    checkpoint=read(checkpoint_path)
    if (checkpoint.get('schema_version')!='ocr-current-draft-cleanup-v1'
            or checkpoint.get('gate') not in ('PASS_CLEANUP_PROPOSALS_PENDING_SOURCE_REVIEW','STOP_NOT_MET_CLEANUP_PROTOCOL','STOP_TRANCHE_LIMIT')
            or type(checkpoint.get('train_admitted')) is not int or checkpoint['train_admitted']!=0):
        raise ValueError('Final unapproved cleanup checkpoint required')
    inputs={str(checkpoint_path):expected_checkpoint,str(root/'manifest.json'):expected_manifest}
    for path,sha in checkpoint.get('inputs',{}).items():verify_file(path,sha);inputs[path]=sha
    folders=sorted(p.parent for p in cleanup_root.glob('*/p*/draft-binding.json'))
    matched=0;applied=[];skipped=[];identities=set()
    for folder in folders:
        task=read(folder/'draft-binding.json');doc,page=task.get('doc_id'),task.get('page')
        if doc not in docs:continue
        if type(page) is not int or not 1<=page<=len(docs[doc]) or (doc,page) in identities:
            raise ValueError('Cleanup target page absent or duplicated')
        identities.add((doc,page));matched+=1
        current=docs[doc][page-1]
        # Fail closed on source/draft identity before classifying an API failure.
        validate_task(task);verify_current_identity(current,task,root,expected_manifest)
        try:
            result=prepare_cleanup_page(folder)
        except NoValidCleanupResponse as error:
            inputs.update(error.inputs)
            skipped.append(dict(doc_id=doc,page=page,status='not_applied_no_valid_response',
                unresolved=max(1,current.get('unresolved',0)),rejected_receipts=error.rejected,
                inputs=error.inputs))
            continue
        verify_current_identity(current,result,root,expected_manifest)
        provenance=result['receipt_provenance']
        for name in ('binding','packet','response'):
            inputs[provenance[name+'_path']]=provenance[name+'_sha256']
        if result['status']!='proposal_pending_source_review' or result['unresolved']!=0:
            skipped.append(dict(doc_id=doc,page=page,status='not_applied_unresolved',unresolved=result['unresolved']))
            continue
        history=current.get('overlay_history',[])+[dict(parent_manifest_sha256=expected_manifest,
            issues_offset_role='prior_current_draft',prior_ledger=current)]
        # Keep the complete checkpoint chain once in the output manifest. A
        # page carries only its own old lineage and directly relevant pins;
        # copying the global chain per page multiplies large ledgers/hashing.
        page_inputs={**current['inputs'],str(checkpoint_path):expected_checkpoint,
            str(root/'manifest.json'):expected_manifest}
        for name in ('binding','packet','response'):
            page_inputs[provenance[name+'_path']]=provenance[name+'_sha256']
        for path_name,sha_name in (('source_pdf','source_sha256'),('draft_path','draft_sha256'),
                                  ('page_ledger_path','page_ledger_sha256')):
            page_inputs[result[path_name]]=result[sha_name]
        docs[doc][page-1]={**current,'text':result['proposed_text'],'raw_text':current['raw_text'],
            'issues':result['issues'],'issues_offset_role':'prior_current_draft',
            'issues_source_text_sha256':result['current_draft_sha256'],'unresolved':0,'verdict':result['verdict'],
            'status':'proposal_pending_source_review','provenance':'current_draft_cleanup_raw_response',
            'reviewer':'Gemini raw-response current-draft cleanup','response_path':provenance['response_path'],
            'cleanup_binding_path':provenance['binding_path'],'cleanup_packet_path':provenance['packet_path'],
            'cleanup_checkpoint_path':str(checkpoint_path),'cleanup_proposed_text_sha256':result['proposed_text_sha256'],
            'inputs':page_inputs,'overlay_history':history,
            'manual_review_required':True,'train_admitted':0,'image_confirmed':False}
        applied.append(dict(doc_id=doc,page=page,reviewer=docs[doc][page-1]['reviewer']))
    if not matched:raise ValueError('No cleanup pages match this root')
    # Verify every pin again before publishing; input artifacts stay immutable.
    for path,sha in inputs.items():verify_file(path,sha)
    output.mkdir(parents=True,exist_ok=False)
    for doc,rows in docs.items():
        folder=output/doc;folder.mkdir()
        metadata=dict(doc_id=doc,source_pdf=rows[0]['source_pdf'],source_sha256=rows[0]['source_sha256'],
            page_count=len(rows),status='unapproved_current_draft_cleanup_overlay',manual_review_required=True,
            train_eligible=False,image_confirmed=False)
        body='\n\n'.join(f"<!-- tc_page: {r['page']} method: {r['method']} -->\n\n{r['text']}" for r in rows)
        (folder/'review-draft.md').write_text(build_markdown_file(metadata,body),encoding='utf-8')
        (folder/'page-ledger.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    rows=[r for pages in docs.values() for r in pages]
    summary=dict(gate='BLOCKED_PENDING_SOURCE_CLEANUP_AND_MANUAL_REVIEW',pages=len(rows),documents=len(docs),
        overlays=applied,skipped_unresolved=skipped,manual_review_required=True,train_admitted=0,clean_certified=False,
        inputs={**inputs,**{k:v for row in rows for k,v in row['inputs'].items()}},
        outputs={str(p.relative_to(output)):digest(p) for p in output.rglob('*') if p.is_file()})
    (output/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','cleanup-root','output'):parser.add_argument('--'+name,type=Path,required=True)
    for name in ('root-manifest-sha256','cleanup-checkpoint-sha256'):parser.add_argument('--'+name,required=True)
    args=parser.parse_args();result=overlay(args.root,args.root_manifest_sha256,args.cleanup_root,args.cleanup_checkpoint_sha256,args.output)
    print(json.dumps({k:result[k] for k in ('gate','pages','documents','train_admitted')}))


if __name__=='__main__':main()
