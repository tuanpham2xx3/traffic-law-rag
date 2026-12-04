"""Create v4 from the immutable v3 draft after independent semantic review."""
from __future__ import annotations
import hashlib,json
from pathlib import Path
H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
PARENT='source-relative-question-next50-draft-v3'; REVIEW='source-relative-question-next50-review-v3'; OUTPUT='source-relative-question-next50-draft-v4'
FIXES={
 'next50-004':'Các báo cáo khảo sát đường bộ và hoàn thành gia cường được lập trước khi Thông tư này có hiệu lực có tiếp tục được dùng để phục vụ cấp giấy phép lưu hành xe không?',
 'next50-010':'“Thời gian lái xe an toàn” được định nghĩa dựa trên những điều kiện nào?',
 'next50-020':'Trong đoạn này, “đơn vị vận tải” được hiểu là ai?',
 'next50-036':'Hồ sơ nâng hạng giấy phép lái xe lên D1, D2 hoặc D phải có giấy tờ nào để chứng minh trình độ giáo dục trung học cơ sở trở lên?',
 'next50-038':'Giấy chứng nhận bảo hiểm điện tử phải đáp ứng yêu cầu gì về tuân thủ quy định giao dịch điện tử và nội dung thể hiện?',
 'next50-039':'Sau khi nhận đủ hồ sơ hợp lệ, việc gia hạn lưu hành cho phương tiện thuộc các hiệp định ASEAN mất bao lâu và được thực hiện thế nào; nếu không gia hạn thì cơ quan phải làm gì?',
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(root=None):
 root=root or Path(__file__).resolve().parents[2];base=root/H;parent=base/PARENT;review=base/REVIEW;out=base/OUTPUT
 if out.exists():raise FileExistsError(out)
 pm=json.loads((parent/'manifest.json').read_text(encoding='utf-8'));rm=json.loads((review/'manifest.json').read_text(encoding='utf-8'))
 for folder,manifest in ((parent,pm),(review,rm)):
  for name,digest in manifest.get('outputs',{}).items():
   p=folder/name
   if not p.exists() or sha(p)!=digest:raise ValueError({'parent_output_mismatch':str(p)})
 qpath=parent/'questions.jsonl';rows=[json.loads(x) for x in qpath.read_text(encoding='utf-8-sig').splitlines() if x.strip()]
 if len(rows)!=50:raise ValueError('parent_must_contain_50')
 seen=set()
 for r in rows:
  ident=r['case']['id']
  if ident in FIXES:r['case']['query']=FIXES[ident];r['semantic_review']='pending_independent_review_v4';seen.add(ident)
 if seen!=set(FIXES):raise ValueError({'missing_targets':sorted(set(FIXES)-seen)})
 from tokenizers import Tokenizer
 from tools.data.amendment_question_worker import validate_case
 tokenizer_path=next(Path(n) for n in pm['inputs'] if n.endswith('tokenizer.json'))
 tok=Tokenizer.from_file(str(tokenizer_path));tok.enable_truncation(max_length=384,strategy='longest_first')
 for r in rows:
  errors,visible=validate_case(r['packet'],r['case'],tok)
  if errors or visible!=r['source_visible']:raise ValueError({'local_gate_failed':r['case']['id'],'issues':errors,'visible_match':visible==r['source_visible']})
 out.mkdir(parents=True);target=out/'questions.jsonl';target.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows),encoding='utf-8',newline='\n')
 notes={'revision':OUTPUT,'parent':PARENT,'independent_review':REVIEW,'corrected_questions':sorted(FIXES),'provider_calls':0,'train_admitted':0,'notes':'Removed unsupported instrument identifiers; reframed the education requirement as a document question; broadened next50-039 so both required facts are within scope.'}
 (out/'revision-notes.json').write_text(json.dumps(notes,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
 inputs={str(qpath.resolve()):sha(qpath),str((parent/'manifest.json').resolve()):sha(parent/'manifest.json'),str((review/'reviews.jsonl').resolve()):sha(review/'reviews.jsonl'),str((review/'manifest.json').resolve()):sha(review/'manifest.json'),str(Path(__file__).resolve()):sha(Path(__file__).resolve())}
 for name,digest in pm['inputs'].items():
  p=Path(name)
  if p.exists() and sha(p)==digest:inputs[name]=digest
 outputs={p.name:sha(p) for p in out.iterdir() if p.is_file()}
 manifest={'inputs':inputs,'outputs':outputs,'parent':PARENT,'reviewed_parent':REVIEW,'train_admitted':False,'provider_calls':0}
 (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
 return {'revision':OUTPUT,'questions':len(rows),'corrected':len(seen),'local_pair384_pass':True,'train_admitted':0,'provider_calls':0}
if __name__=='__main__':print(json.dumps(build(),ensure_ascii=False))
