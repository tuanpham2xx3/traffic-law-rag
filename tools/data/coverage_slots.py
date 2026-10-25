"""Deterministic source-diverse slots for qualified novel atoms, without API calls.

Lexical neighbors screen possible equivalence; they do not certify semantic novelty.
Generation judges and final whole-edition dedup remain mandatory.
"""
import hashlib
import json
from collections import Counter, defaultdict, deque

from sklearn.feature_extraction.text import TfidfVectorizer

from tools.data import coverage_campaign as campaign
from tools.data.improve_synthetic_pilot import family, normalize, gold_inventory

ROOT=campaign.ROOT
BASE=campaign.BASE
STYLE_TARGET={'natural_language':.5,'direct':.3,'multi_intent':.1,'noisy':.1}


def readlines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def check_existing_slots(previous,slots):
    current={s['slot_id']:campaign.digest(s) for s in slots}
    if len(current)!=len(slots):raise ValueError('Duplicate slot IDs')
    if any(current.get(s['slot_id'])!=campaign.digest(s) for s in previous):
        raise ValueError('Existing slot changed or deleted; use an explicit new edition')


def neighbor_text(row):
    return row.get('query',row.get('question',''))+' '+ ' '.join(
        f['fact'] if isinstance(f,dict) else str(f) for f in row.get('required_facts',[]))


def build_slots(atoms,inventory,base,gold,max_slots=200):
    if not 1<=max_slots<=200:raise ValueError('Slot budget must be1..200')
    sources={s['source_id']:s for s in inventory}
    if len(sources)!=len(inventory):raise ValueError('Duplicate source IDs')
    alias={alias:s['source_id'] for s in inventory if s.get('status')=='structural_pending_semantic'
           for alias in [s['source_id'],*s.get('equivalent_source_ids',[])]}
    for sid in sources:alias.setdefault(sid,sid)
    source_counts=Counter();family_counts=Counter();styles=Counter()
    for row in base:
        sid=alias.get(row['positive_chunk_id'],row['positive_chunk_id'])
        source_counts[sid]+=1
        family_counts[sources.get(sid,{}).get('source_family',family(sid))]+=1
        if row.get('style') in STYLE_TARGET:styles[row['style']]+=1
    existing_fact={normalize(f['fact']) for row in base for f in row.get('required_facts',[]) if isinstance(f,dict) and f.get('fact')}
    existing_quote={normalize(f['quote']) for row in base for f in row.get('required_facts',[]) if isinstance(f,dict) and f.get('quote')}
    neighbors=[{'id':str(r.get('id','gold_'+campaign.digest(r)[:12])),
                'query':r.get('query',r.get('question','')),
                'required_facts':r.get('required_facts',[])} for r in [*base,*gold]]
    vec=None;matrix=None
    if neighbors:
        vec=TfidfVectorizer(analyzer='char',ngram_range=(3,5))
        try:matrix=vec.fit_transform([neighbor_text(n) for n in neighbors])
        except ValueError:vec=None
    dispositions={};eligible=[];seen_facts=set();seen_quotes=set()
    ids=[a.get('atom_id') for a in atoms]
    if any(not isinstance(i,str) or not i for i in ids) or len(set(ids))!=len(ids):raise ValueError('Missing or duplicate atom IDs')
    # Prefer high-risk atoms deterministically; no source-name-derived topic assignment.
    ordered=sorted(atoms,key=lambda a:(a.get('risk')!='high',a.get('source_id',''),a['atom_id']))
    for atom in ordered:
        aid=atom['atom_id'];s=sources.get(atom.get('source_id'));status=None
        if atom.get('qualified') is not True:status='unqualified'
        elif atom.get('coverage')!='new':status='already_covered'
        elif not s or s.get('split')!='train' or s.get('status')!='structural_pending_semantic':status='nontrain_or_excluded_source'
        elif atom.get('source_group')!=s.get('source_group') or atom.get('doc_id')!=s.get('doc_id'):status='source_identity_mismatch'
        elif not isinstance(atom.get('fact'),str) or not atom['fact'].strip() or not isinstance(atom.get('quote'),str) or not atom['quote'] or atom['quote'] not in s['runtime_passage']:status='invalid_fact_quote'
        elif atom.get('topic') not in campaign.TOPICS:status='invalid_topic'
        else:
            nf,nq=normalize(atom['fact']),normalize(atom['quote'])
            if nf in existing_fact or nq in existing_quote:status='existing_exact_fact_or_quote'
            elif nf in seen_facts or nq in seen_quotes:status='duplicate_atom'
            else:seen_facts.add(nf);seen_quotes.add(nq)
        if status:dispositions[aid]={'status':status};continue
        eligible.append(atom)
    # One atom per topic per pass, with first40 favoring distinct sources.
    queues=defaultdict(deque)
    for a in eligible:queues[a['topic']].append(a)
    round_robin=[]
    while any(queues.values()):
        for topic in sorted(queues):
            if queues[topic]:round_robin.append(queues[topic].popleft())
    unique=[];later=[];seen_source=set()
    for a in round_robin:
        target=later if a['source_id'] in seen_source else unique
        target.append(a);seen_source.add(a['source_id'])
    candidates=unique+later;consumed=set();slots=[]
    for atom in candidates:
        aid=atom['atom_id']
        if aid in consumed:continue
        s=sources[atom['source_id']];sid=s['source_id'];sf=s.get('source_family',family(sid))
        if len(slots)>=max_slots:dispositions[aid]={'status':'slot_budget_backlog'};continue
        if source_counts[sid]>=3:dispositions[aid]={'status':'source_cap'};continue
        if family_counts[sf]>=8:dispositions[aid]={'status':'family_cap'};continue
        companion=next((a for a in candidates if a['atom_id'] not in consumed and a['atom_id']!=aid and a['source_id']==sid),None)
        n=sum(styles.values())+1
        allowed=[style for style in STYLE_TARGET if style!='multi_intent' or companion]
        style=max(allowed,key=lambda st:(STYLE_TARGET[st]*n-styles[st],STYLE_TARGET[st],st))
        selected=[atom,companion] if style=='multi_intent' else [atom]
        atom_ids=[a['atom_id'] for a in selected]
        qtext=' '.join(a['fact']+' '+a.get('intent','') for a in selected)
        nearest=[]
        if vec is not None:
            scores=(vec.transform([qtext])@matrix.T).toarray()[0]
            nearest=[{**neighbors[int(i)],'lexical_neighbor_score':round(float(scores[i]),6)} for i in scores.argsort()[::-1][:12]]
        else:nearest=neighbors[:12]
        slot_id='coverage_'+campaign.digest(atom_ids)[:16]
        slot={'slot_id':slot_id,'atom_ids':atom_ids,'source_id':sid,'source_group':s['source_group'],
              'doc_id':s['doc_id'],'runtime_passage':s['runtime_passage'],'style':style,'topic':atom['topic'],
              'facts':[{'fact':a['fact'],'quote':a['quote']} for a in selected],
              'priority':'high' if any(a.get('risk')=='high' for a in selected) else 'normal',
              'generation_reason':'Qualified new fact/intent; exact dedup passed. Semantic novelty remains a judge gate.',
              'existing_neighbors':nearest,
              'source_locator':{k:s.get(k) for k in ('page_start','page_end','pdf_url','canonical_pdf_id','source_pdf_hash','source_revision','pdf_locator_provenance')}}
        slots.append(slot);source_counts[sid]+=1;family_counts[sf]+=1;styles[style]+=1
        for a in selected:
            consumed.add(a['atom_id']);dispositions[a['atom_id']]={'status':'assigned','slot_id':slot_id}
    report={'slots':len(slots),'target_new_accepted':172,'max_new_slot_budget':max_slots,
            'planned_atoms':len(consumed),'dispositions':dispositions,
            'disposition_counts':dict(Counter(d['status'] for d in dispositions.values())),
            'slot_styles':dict(Counter(s['style'] for s in slots)),
            'slot_topics':dict(Counter(s['topic'] for s in slots)),
            'combined_planned_styles':dict(styles),'baseline_queries':len(base),'train_ready':False,
            'limitations':['Atom new verdicts compare source-group neighbors; cross-family lexical neighbors are screening, not semantic proof.',
                           'Slots are candidates, not accepted questions; generation judges and final dedup/negative audit remain required.',
                           '200 slots permit bounded replacement toward172 accepted; stop selection when550 total pass audit.',
                           'Style targets may be infeasible due source/family capacity or lack of two distinct atoms in one passage.']}
    return slots,report


def main():
    combined=any((ROOT/name).exists() for name in ('combined-atoms.jsonl','combined-atom-summary.json','combined-scope.json'))
    if combined:
        from tools.data.merge_coverage_atoms import audit_combined
        errors=audit_combined(ROOT)
        if errors:raise ValueError('Combined atom integrity failed: '+','.join(errors))
    atom_path=ROOT/('combined-atoms.jsonl' if combined else 'atoms.jsonl')
    summary_path=ROOT/('combined-atom-summary.json' if combined else 'atom-summary.json')
    summary=json.loads(summary_path.read_text(encoding='utf-8'))
    if summary.get('gate')!='PASS_ATOM_SCOPE':raise ValueError('Atom source-scope qualification is not complete')
    paths=[atom_path,ROOT/'source-inventory.jsonl',BASE/'frozen-draft.jsonl']
    atoms,inventory,base=[readlines(p) for p in paths]
    gold,_,gold_inputs=gold_inventory()
    manifest={'files':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
              'gold_inputs':gold_inputs,'target_new_accepted':172,'max_slots':200,'source_cap':3,'family_cap':8,
              'policy':'One atom once; lexical screening plus later semantic judge; no train admission.'}
    campaign.lock_json(ROOT/'slots-input.json',manifest)
    slots,report=build_slots(atoms,inventory,base,gold)
    path=ROOT/'slots.json'
    if path.exists():check_existing_slots(json.loads(path.read_text(encoding='utf-8')),slots)
    campaign.write(path,slots);campaign.write(ROOT/'slots-summary.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='dispositions'},ensure_ascii=False))


if __name__=='__main__':main()
