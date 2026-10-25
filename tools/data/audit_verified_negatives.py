"""Independent mechanical verification of negative packets and exported labels."""
import hashlib
import html
import json
from collections import Counter

from tokenizers import Tokenizer

from tools.data.refill_reranker_500 import ROOT
from tools.data.pilot_synthetic_questions import CORPUS
from tools.data.repair_reranker_dataset import TOKENIZER,runtime_text_function
from tools.data.verify_reranker_negatives import accepts_negative,visible_passage
from tools.data.improve_synthetic_pilot import family


def main():
    report=json.loads((ROOT/'negative-summary.json').read_text(encoding='utf-8'))
    positives={r['id']:r for r in (json.loads(l) for l in (ROOT/'positive_candidates.jsonl').read_text(encoding='utf-8').splitlines() if l.strip())}
    negatives=[json.loads(l) for l in (ROOT/'verified-negatives.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    corpus={r['chunk_id']:r for r in (json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines() if l.strip())}
    textfn=runtime_text_function();tok=Tokenizer.from_file(str(TOKENIZER));errors=[]
    manifests=json.loads((ROOT.parent/'synthetic-500-20261025/split-manifest.json').read_text(encoding='utf-8'))
    group_split={g['id']:g['split'] for g in manifests['groups']}
    group_families={g['id']:set(g['families']) for g in manifests['groups']}
    mining=json.loads((ROOT/'negative-mining-manifest.json').read_text(encoding='utf-8'))
    if mining['corpus_sha256']!=hashlib.sha256(CORPUS.read_bytes()).hexdigest():
        errors.append({'error':'corpus_changed_since_mining'})
    if mining['positive_sha256']!=hashlib.sha256((ROOT/'positive_candidates.jsonl').read_bytes()).hexdigest():
        errors.append({'error':'positive_set_changed_since_mining'})
    seen=set()
    for n in negatives:
        if not accepts_negative(n['verdict']) or n['label']!=0:errors.append({'id':n['id'],'error':'invalid_verdict'})
        key=n['query_id'],n['candidate_chunk_id']
        if key in seen:errors.append({'id':n['id'],'error':'duplicate_pair'})
        seen.add(key)
        p=positives[n['query_id']]
        if p['positive_chunk_id']==n['candidate_chunk_id']:errors.append({'id':n['id'],'error':'positive_marked_negative'})
        if group_split[n['candidate_group']]!='train':errors.append({'id':n['id'],'error':'heldout_negative'})
        if family(n['candidate_chunk_id']) not in group_families[n['candidate_group']]:
            errors.append({'id':n['id'],'error':'candidate_not_in_claimed_group'})
        if n['query']!=p['query'] or n['required_facts']!=[f['fact'] for f in p['required_facts']]:
            errors.append({'id':n['id'],'error':'query_or_required_facts_changed'})
        text=textfn(corpus[n['candidate_chunk_id']])
        if text!=n['candidate_passage'] or hashlib.sha256(text.encode()).hexdigest()!=n['passage_sha256']:
            errors.append({'id':n['id'],'error':'passage_changed'})
        visible,tokens,end=visible_passage(tok,p['query'],text)
        if (visible,tokens,end)!=(n['candidate_passage_visible'],n['pair_tokens'],n['visible_char_end']):
            errors.append({'id':n['id'],'error':'token_packet_mismatch'})
        raw=json.loads((ROOT/n['judge_response']).read_text(encoding='utf-8'))
        matches=[v for v in raw.get('response',{}).get('verdicts',[]) if isinstance(v,dict) and v.get('id')==n['id']]
        if len(matches)!=1 or matches[0]!=n['verdict']:errors.append({'id':n['id'],'error':'judge_provenance_mismatch'})
    counts=Counter(n['query_id'] for n in negatives)
    output={'integrity_gate':'PASS' if not errors else 'FAIL','errors':errors,
         'verified_pairs':len(negatives),'queries_min2':sum(counts[k]>=2 for k in positives),
         'judgment_gate':report['gate'],'silver_labels_not_expert_certified':True,
         'train_ready':False,'remaining_blockers':['Live normalized query not captured; tokenizer/passage contract verified separately.','Independent validation/test deferred by user.','Semantic quality dispositions in STEP12_REPORT.md apply in addition to mechanical integrity.'],
         'verified_negatives_sha256':hashlib.sha256((ROOT/'verified-negatives.jsonl').read_bytes()).hexdigest()}
    (ROOT/'negative-integrity.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    state=json.loads((ROOT/'negative-state.json').read_text(encoding='utf-8'))
    by_query={key:[] for key in positives}
    for n in state['rows'].values():by_query[n['query_id']].append(n)
    cards=[]
    for qid,p in positives.items():
        body='<h3>Positive</h3><pre>'+html.escape(p['passage'])+'</pre>'
        for n in by_query[qid]:
            body+='<h3>'+html.escape(('NEGATIVE' if accepts_negative(n.get('verdict')) else 'UNLABELED')+' | '+n['mining_kind']+' | '+n['candidate_chunk_id'])+'</h3><pre>'+html.escape(n['candidate_passage_visible'])+'</pre><pre>'+html.escape(json.dumps(n['verdict'],ensure_ascii=False,indent=2))+'</pre>'
        cards.append('<details><summary>'+html.escape(qid+' | '+str(counts[qid])+' negative | '+p['query'])+'</summary>'+body+'</details>')
    (ROOT/'negative-review.html').write_text('<!doctype html><meta charset="utf-8"><title>Review nhãn negative</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto}pre{white-space:pre-wrap;line-height:1.5}details{border:1px solid #aaa;padding:15px;margin:10px}summary{cursor:pointer}input{padding:12px;width:90%}</style><h1>Negative Silver — chưa train</h1><pre>'+html.escape(json.dumps(output,ensure_ascii=False,indent=2))+'</pre><input id="search" placeholder="Tìm câu hỏi, ID hoặc nội dung"><section>'+''.join(cards)+'</section><script>document.getElementById("search").oninput=e=>document.querySelectorAll("details").forEach(d=>d.hidden=!d.textContent.toLocaleLowerCase().includes(e.target.value.toLocaleLowerCase()))</script>',encoding='utf-8')
    print(json.dumps(output,ensure_ascii=False))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
