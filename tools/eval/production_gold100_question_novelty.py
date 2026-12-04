"""Lexical overlap audit; explicitly not semantic independence certification."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import yaml
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

def questions(obj):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k in {'question','query','sentence1'} and isinstance(v,str) and v.strip():yield v
            else:yield from questions(v)
    elif isinstance(obj,list):
        for v in obj:yield from questions(v)

def norm(text):return re.sub(r'\s+',' ',text.casefold()).strip()

def main():
    p=argparse.ArgumentParser();p.add_argument('--draft-dir',type=Path,required=True);p.add_argument('--cases-file',type=Path);a=p.parse_args();root=a.draft_dir
    target=root/'question-lexical-novelty.json'
    if target.exists():raise ValueError('immutable_novelty_output')
    manifest=json.loads((root/'draft-manifest.json').read_text(encoding='utf-8'));past=set()
    for file, expected_hash in manifest['exclusion_inputs'].items():
        path=Path(file)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected_hash:
            raise ValueError('historical_input_hash_mismatch: '+file)
        raw=path.read_text(encoding='utf-8')
        data=yaml.safe_load(raw) if path.suffix=='.yaml' else [json.loads(s) for s in raw.splitlines() if s.strip()]
        past.update(questions(data))
    past=sorted(past)
    rows=json.loads((a.cases_file or root/'provisional-gold100.json').read_text(encoding='utf-8'))
    current=[r.get('question','') for r in rows]
    vector=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5)).fit_transform(past+current)
    scores=cosine_similarity(vector[len(past):],vector[:len(past)])
    within=cosine_similarity(vector[len(past):],vector[len(past):])
    out=[]
    for i,row in enumerate(rows):
        j=int(scores[i].argmax());similar=float(scores[i,j]);duplicates=[rows[k]['id'] for k in range(len(rows)) if k!=i and within[i,k]>=.92]
        out.append({'id':row['id'],'question':current[i],'nearest_historical_question':past[j],'char_tfidf_similarity':similar,'exact_historical_collision':norm(current[i]) in {norm(q) for q in past},'high_lexical_similarity_review_required':similar>=.82,'within_batch_near_duplicate_ids':duplicates})
    report={'historical_questions':len(past),'rows':out,'semantic_novelty_certified':False,'method':'char_wb TFIDF3-5, diagnostic only, no fabricated semantic embeddings'}
    with target.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps({'historical_questions':len(past),'exact_collisions':sum(r['exact_historical_collision'] for r in out),'high_similarity_flags':sum(r['high_lexical_similarity_review_required'] for r in out)}))

if __name__=='__main__':main()
