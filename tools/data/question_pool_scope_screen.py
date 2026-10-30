"""High-recall review queue, never a semantic admission classifier."""
import argparse
import json
from pathlib import Path
import unicodedata
from tools.data.question_pool_campaign import rows,sha

AUTHORITIES=('Sở Giao thông vận tải','Bộ trưởng Bộ Y tế','Bộ Công an','Ủy ban nhân dân cấp tỉnh',
             'Hội đồng nhân dân','Cục Đường bộ Việt Nam','Cục Đăng kiểm Việt Nam')

def norm(s):return ' '.join(unicodedata.normalize('NFC',s).casefold().split())

def screen(packet):
    q=norm(packet['query']);visible=norm(packet['positive_visible']);flags=[]
    missing=[a for a in AUTHORITIES if norm(a) in q and norm(a) not in visible]
    if missing:flags.append('named_authority_not_visible')
    generic=[]
    for i,f in enumerate(packet['facts']):
        value=norm(f['fact'])
        if value.startswith(('quy cách và yêu cầu','quy định về','quy định mức thu','các quy định về')):
            generic.append(i)
    if generic:flags.append('topic_description_fact')
    return {'id':packet['id'],'packet_sha256':packet.get('packet_sha256'),'flags':flags,
            'missing_named_authorities':missing,'potential_generic_fact_indexes':generic,
            'semantic_verdict':None,'reviewer':'deterministic diagnostic only',
            'limitations':'Flags require contextual review; absence of a flag does not certify scope or facts.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    base=Path('reports/question-pool-semantic-review-v1/packets-v2');src=base/'packets.jsonl'
    bindings=rows(Path('reports/question-pool-source-rebind-v4/source-rebind.jsonl'))
    eligible={r['id'] for r in bindings if r['disposition'] in {'source_equal','rebound'}}
    result=[screen(p) for p in rows(src) if p['id'] in eligible]
    if a.output.exists():raise FileExistsError(a.output)
    a.output.mkdir(parents=True)
    flags=[r for r in result if r['flags']]
    (a.output/'screen.json').write_text(json.dumps({'screened':len(result),'flagged':flags,'semantic_stage_passed':False},ensure_ascii=False,indent=2),encoding='utf-8')
    (a.output/'manifest.json').write_text(json.dumps({'inputs':{str(src):sha(src)},'outputs':{'screen.json':sha(a.output/'screen.json')}},indent=2),encoding='utf-8')
    print(json.dumps({'screened':len(result),'flagged':len(flags)}))

if __name__=='__main__':main()
