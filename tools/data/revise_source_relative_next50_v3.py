"""Create v3 from the immutable next50 v2 draft after local scope audit."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
PARENT='source-relative-question-next50-draft-v2'
OUTPUT='source-relative-question-next50-draft-v3'
FIXES={
 'next50-032':'Theo điểm a, giấy tờ nào về xe được nêu trong nhóm tài liệu liên quan đến xe cơ giới?',
 'next50-045':'Xe ô tô kinh doanh vận tải hành khách theo hợp đồng có niên hạn tối đa bao lâu theo cự ly hành trình; riêng xe dưới 8 chỗ, không kể chỗ người lái, dùng hợp đồng điện tử thì sao?',
}
def sha(p:Path)->str:return hashlib.sha256(p.read_bytes()).hexdigest()
def build(root:Path|None=None)->dict:
 root=root or Path(__file__).resolve().parents[2]
 base=root/H; parent=base/PARENT; out=base/OUTPUT
 if out.exists():raise FileExistsError(out)
 pm=json.loads((parent/'manifest.json').read_text(encoding='utf-8'))
 for name,digest in pm['outputs'].items():
  p=parent/name
  if not p.exists() or sha(p)!=digest:raise ValueError({'parent_output_mismatch':name})
 qpath=parent/'questions.jsonl'; rows=[json.loads(x) for x in qpath.read_text(encoding='utf-8-sig').splitlines() if x.strip()]
 if len(rows)!=50:raise ValueError('expected_50_parent_questions')
 seen=set()
 for row in rows:
  ident=row['case']['id']
  if ident in FIXES:
   row['case']['query']=FIXES[ident]
   row['semantic_review']='pending_independent_review_v3'
   row['train_admitted']=False;row['packet']['train_admitted']=False;row['packet']['eligibility']['train_admitted']=False
   seen.add(ident)
 if seen!=set(FIXES):raise ValueError({'missing_targets':sorted(set(FIXES)-seen)})
 from tokenizers import Tokenizer
 from tools.data.amendment_question_worker import validate_case
 tokenizer_path=next(Path(n) for n in pm['inputs'] if n.endswith('tokenizer.json'))
 tokenizer=Tokenizer.from_file(str(tokenizer_path));tokenizer.enable_truncation(max_length=384,strategy='longest_first')
 for row in rows:
  errors,visible=validate_case(row['packet'],row['case'],tokenizer)
  if errors or visible!=row['source_visible']:raise ValueError({'local_gate_failed':row['case']['id'],'issues':errors,'visible_match':visible==row['source_visible']})
 out.mkdir(parents=True)
 target=out/'questions.jsonl';target.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows),encoding='utf-8',newline='\n')
 notes={'revision':OUTPUT,'parent':PARENT,'corrected_questions':sorted(FIXES),'reason':{'next50-032':'removed unsupported purpose “giải quyết bảo hiểm”; question now asks only about vehicle documents listed in the source','next50-045':'clarified seat count excludes driver to remove ambiguity'},'parent_semantic_review':'not completed; v2 was superseded before independent review','provider_calls':0,'train_admitted':0}
 (out/'revision-notes.json').write_text(json.dumps(notes,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
 inputs={str(qpath.resolve()):sha(qpath),str((parent/'manifest.json').resolve()):sha(parent/'manifest.json'),str(Path(__file__).resolve()):sha(Path(__file__).resolve())}
 for name,digest in pm['inputs'].items():
  p=Path(name)
  if p.exists() and sha(p)==digest:inputs[name]=digest
 outputs={p.name:sha(p) for p in out.iterdir() if p.is_file()}
 manifest={'inputs':inputs,'outputs':outputs,'parent':PARENT,'train_admitted':False,'provider_calls':0}
 (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
 return {'revision':OUTPUT,'questions':len(rows),'corrected':len(seen),'local_pair384_pass':True,'train_admitted':0,'provider_calls':0}
if __name__=='__main__':print(json.dumps(build(),ensure_ascii=False))

