"""Create a metadata-only topic derivative; preserve all training labels and sources."""
import json, hashlib
from pathlib import Path
from collections import Counter
H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
SRC=H/'source-relative-question-next50-followon-train-admission-v2'
OUT=H/'source-relative-question-train232-topics-v1'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 if OUT.exists(): raise FileExistsError(OUT)
 rows=[json.loads(x) for x in (SRC/'train.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
 overrides={}
 groups={
 'licensing_training':['coverage_47ddfd200ee160a0','s500_0193','s500_0243','s500_0343','s500_0476','s500_0110','s500_0278','s500_0400'],
 'transport_business':['coverage_e5011d79e583e973','s500_0146','s500_0289','s500_0447','s500_0469'],
 'state_management':['coverage_7693d9d003e094a7','s500_0089','s500_0253','s500_0018','s500_0205','s500_0293','s500_0323','s500_0440','s500_0468'],
 'fees_finance':['s500_0090'],
 'procedures_documents':['s500_0046','s500_0068','s500_0106','s500_0313','s500_0437','s500_0466','s500_0492'],
 'traffic_rules':['s500_0011','s500_0054','s500_0096','s500_0173','s500_0211','s500_0248','s500_0303','s500_0318','s500_0424','s500_0460','s500_0494']}
 for topic,ids in groups.items():
  for ident in ids:
   if ident in overrides: raise ValueError('duplicate override')
   overrides[ident]=topic
 aliases={'road_infrastructure':'infrastructure_safety','fees':'fees_finance','inspection':'inspection_technical','insurance_motor_liability':'fees_finance'}
 reviews=[]; result=[]
 for row in rows:
  raw=row.get('topic') or row.get('positive',{}).get('topic')
  if not raw: raise ValueError('topic_missing:'+row['id'])
  topic=overrides.get(row['id'],aliases.get(raw,raw))
  if raw=='traffic_rules' and row['id'] not in overrides: raise ValueError('legacy broad topic not reviewed:'+row['id'])
  new={**row,'topic':topic,'topic_original':raw,'topic_metadata_revision':'train232-topics-v1'}
  if {k:v for k,v in new.items() if k not in {'topic','topic_original','topic_metadata_revision'}} != {k:v for k,v in row.items() if k!='topic'}: raise ValueError('training_fields_changed')
  result.append(new)
  reviews.append({'id':row['id'],'original_topic':raw,'normalized_topic':topic,'origin':'row.topic' if row.get('topic') else 'positive.topic','reviewer':'Codex /root','method':'restored original metadata; legacy broad topics reviewed by query intent; existing current topics retained except explicit insurance alias','training_labels_changed':False})
 if len(result)!=232 or sum(not r.get('topic') for r in rows)!=58: raise ValueError('unexpected input counts')
 OUT.mkdir(parents=True)
 for name,values in [('train.jsonl',result),('topic-reviews.jsonl',reviews)]:
  (OUT/name).write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in values),encoding='utf-8')
 (OUT/'training-pairs.jsonl').write_bytes((SRC/'training-pairs.jsonl').read_bytes())
 summary={'gate':'PASS_METADATA_TOPIC_RESTORATION','queries':232,'restored_top_level_topics':58,'missing_topics':0,'topic_counts':dict(Counter(r['topic'] for r in result)),'all_232_topics_semantically_reaudited':False,'scope':'58 legacy query intents reviewed; existing174 topic assignments retained except insurance alias','training_pairs_byte_identical':True,'model_trained':False,'provider_calls':0}
 (OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 inputs=[SRC/'manifest.json',SRC/'train.jsonl',SRC/'training-pairs.jsonl',Path(__file__)]
 manifest={'inputs':{str(p.resolve()):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in OUT.iterdir()},'metadata_only':True,'provider_calls':0}
 (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':run()
