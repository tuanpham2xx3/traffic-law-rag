"""Author/review the 26 eligible families remaining after pilot-v3."""
from __future__ import annotations
import argparse,hashlib,json,re
from pathlib import Path
from typing import Any
from tokenizers import Tokenizer
from tools.data.amendment_authoring_pilot_v3 import build_rows,validate_reviewed_rows

def clean_article29_span(source:str)->str:
    match=re.search(r"(?m)^Điều 29\. Tổ chức thực hiện\s*\n(.*?)(?=^Nơi nhận:)",source,re.S)
    if not match:raise ValueError('article29_clean_boundary_missing')
    value=("Điều 29. Tổ chức thực hiện\n"+match.group(1).strip()).strip()
    if 'Phụ lục' in value or 'Nơi nhận:' in value:raise ValueError('article29_boundary_contaminated')
    return value

def audit_wave_scope(rows,*,eligible_families:set[str],pilot_families:set[str]):
    families=[r.get('canonical_family') for r in rows];issues=[]
    if len(rows)!=26 or len(set(families))!=26:issues.append('remaining_family_count_or_duplicate')
    if set(families)&pilot_families:issues.append('pilot_family_overlap')
    expected=eligible_families-pilot_families
    if set(families)!=expected:issues.append('remaining_family_set_mismatch')
    if any(r.get('train_admitted') is not False for r in rows):issues.append('premature_train_admission')
    return {'gate':'PASS_AUTHORING_WAVE_SCOPE' if not issues else 'STOP_NOT_MET_AUTHORING_WAVE_SCOPE',
            'passed':not issues,'remaining_families':len(set(families)),'issues':issues,'train_admitted':False}

def _jsonl(p):return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
def _sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def boundary_revision(source_path:Path,source_revision_sha256:str):
    passage=clean_article29_span(source_path.read_text(encoding='utf-8'))
    unit={'unit_id':'ND-156-2024::dieu_29::boundary_repair_v1','instrument':'ND-156-2024',
          'article_family':'ND-156-2024::dieu_29','text':passage,'topic':'state_management',
          'complexity_score':1,'complexity_flags':['enumeration'],'disposition':'normative_answer_unit'}
    chunk={'chunk_id':'ND-156-2024::dieu_29::boundary_repair_v1::0001','doc_id':'ND-156-2024','text':passage,
           'enriched_text':'ND-156-2024 | Điều 29\n'+passage,'source_revision_sha256':source_revision_sha256,
           'source_edition':'train-source-edition-v3','source_md':str(source_path),'page_start':13,'page_end':13,
           'article_path':{'article':'Điều 29','clause':None,'point':None},'level':'article',
           'content_hash':'sha256:'+hashlib.sha256(passage.encode()).hexdigest(),'train_admitted':False,
           'boundary_revision':'parser-boundary-repair-v1','ocr_content_changed':False}
    return unit,chunk

def export_wave(*,root:Path,output:Path,spec_paths:list[Path]):
    if output.exists():raise FileExistsError('create_only_output_exists:'+str(output))
    h=root/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
    coverage=h/'coverage-inventory-v2';eligibility=h/'authoring-eligibility-v1';chunks_dir=h/'train-chunk-revision-v2';pilot=h/'expansion-authoring-pilot-v3'
    units=_jsonl(coverage/'answer-units.jsonl');chunks=_jsonl(chunks_dir/'chunks.jsonl');eligible=_jsonl(eligibility/'eligible-authoring-families.jsonl')
    source=h/'train-source-edition-v3/documents/ND-156-2024.md'
    source_revision=next(c['source_revision_sha256'] for c in chunks if c.get('doc_id')=='ND-156-2024')
    repair_unit,repair_chunk=boundary_revision(source,source_revision);units.append(repair_unit);chunks.append(repair_chunk)
    specs=[]
    for path in spec_paths:specs.extend(json.loads(path.read_text(encoding='utf-8')))
    rows=build_rows(specs,units,chunks,eligible)
    elig_families={r['canonical_family'] for r in eligible};pilot_families={r['canonical_family'] for r in _jsonl(pilot/'reviewed-rows.jsonl')}
    scope=audit_wave_scope(rows,eligible_families=elig_families,pilot_families=pilot_families)
    tok_path=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json');tok_hash=_sha(tok_path)
    audit=validate_reviewed_rows(rows,Tokenizer.from_file(str(tok_path)),tokenizer_sha256=tok_hash,
        expected_tokenizer_sha256='344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7',expected_rows=26)
    if not scope['passed'] or not audit['passed']:raise RuntimeError(json.dumps({'scope':scope,'audit':audit},ensure_ascii=False))
    output.mkdir(parents=True)
    repair={'schema':'ND156-article29-parser-boundary-repair-v1','source_path':str(source.resolve()),'source_sha256':_sha(source),
            'source_revision_sha256':source_revision,'clean_span':repair_chunk['text'],'clean_span_sha256':hashlib.sha256(repair_chunk['text'].encode()).hexdigest(),
            'old_edition_mutated':False,'ocr_content_changed':False,'reason':'parser boundary included administrative footer and appendices'}
    repair_path=output/'article29-boundary-repair.json';repair_path.write_text(json.dumps(repair,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    rows_path=output/'reviewed-rows.jsonl';rows_path.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rows),encoding='utf-8')
    summary={'schema':'amendment-authoring-wave-summary-v1','gate':'PASS_AUTHORING_WAVE','passed':True,
             'pilot_rows':12,'wave_rows':26,'total_eligible_families_authored':38,'scope':scope,'review_audit':audit,
             'train_admitted':False}
    summary_path=output/'summary.json';summary_path.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    sources=[*spec_paths,source,coverage/'manifest.json',coverage/'answer-units.jsonl',eligibility/'manifest.json',eligibility/'eligible-authoring-families.jsonl',
             chunks_dir/'manifest.json',chunks_dir/'chunks.jsonl',pilot/'manifest.json',pilot/'reviewed-rows.jsonl',tok_path]
    manifest={'schema':'amendment-authoring-wave-manifest-v1','create_only':True,'gate':'PASS_AUTHORING_WAVE',
              'outputs':{p.name:_sha(p) for p in (repair_path,rows_path,summary_path)},'sources':{str(p.resolve()):_sha(p) for p in sources},
              'total_eligible_families_authored':38,'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--output',type=Path,required=True);p.add_argument('--specs',type=Path,nargs='+',required=True);a=p.parse_args()
    r=export_wave(root=a.root.resolve(),output=a.output.resolve(),spec_paths=[x.resolve() for x in a.specs]);print(json.dumps({'gate':r['gate'],'wave_rows':r['wave_rows'],'total':r['total_eligible_families_authored'],'train_admitted':r['train_admitted']},ensure_ascii=False))
if __name__=='__main__':main()
