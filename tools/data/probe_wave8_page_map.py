import json,re,sys,unicodedata
from pathlib import Path
import fitz,pytesseract
from rapidfuzz import fuzz
root=Path(__file__).resolve().parents[2]
h=root/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
idx=int(sys.argv[1])-1
x=json.loads((h/'source-relative-question-wave8-plan-v3/packets.jsonl').read_text(encoding='utf8').splitlines()[idx])
md=root/x['source']['source_md']; text=md.read_text(encoding='utf8')
m=re.search(r'(?m)^source_pdf:\s*(.*?)\s*$',text)
pdf=Path(m.group(1).strip().strip('"')); d=fitz.open(pdf)
quote=x['source']['passage']
def n(s):return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFD',s.casefold()) if unicodedata.category(c)!='Mn')).strip()
qn=n(quote); a=max(1,x['source']['page_start']-18); b=min(len(d),x['source']['page_start']+18)
print(x['canonical_family'],pdf,'pages',len(d),'source-md-page-range',x['source']['page_start'],x['source']['page_end'],'scan',a,b)
out=[]
for num in range(a,b+1):
 pix=d[num-1].get_pixmap(matrix=fitz.Matrix(1.3,1.3),alpha=False)
 txt=pytesseract.image_to_string(pix.pil_image(),lang='vie',config='--psm 6')
 score=fuzz.partial_ratio(qn,n(txt))
 out.append((score,num,txt))
for score,num,txt in sorted(out,reverse=True)[:8]:print('\nPAGE',num,'SCORE',score,'\n',txt[:1400])
