"""Export the separate reviewer's manual r26 judgments with byte-bound receipts."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARENT = ROOT / 'reports/all33-r26-next50-label-proposal-v1'
OUT = ROOT / 'reports/all33-r26-independent-review-v1'
AGENT = '/root/review_r26_train_labels'

# Written after separately reading all 50 questions, complete positive passages,
# all 100 pair assignments and the three unique full negative passages.
REASONS = [
 'Planning connection locations are exactly cities, localities, areas and bus stations in point a clause5.',
 'Daily10h, weekly48h and continuous4h limits and Labour Code proviso all occur in the same clause.',
 'Session definition refers to auctions organized within an approved organization plan, as answered.',
 'Article1 clause2 explicitly includes organization and operation of inspection facilities.',
 'The Ministry budgeting rule explicitly invokes state-budget rules for security and social order/safety activities.',
 'The subjects clause explicitly covers cargo loading and overloaded-vehicle circulation permits; no permit condition is invented.',
 'The new claim concerns roof type and design cargo capacity in the inspection certificate, not the previously trained cargo-securing fact.',
 'Clause3 explicitly includes other related organizations and individuals; the answer adds no eligibility condition.',
 'The provision replaces the old circular tariff with the tariff attached to TT55, as answered.',
 'Inspection recipients owe payment to the inspection unit; actor and service categories match clause1.',
 'Irrigation overlap, no adverse operation/safety impact and remediation responsibilities are supported by the complete clause.',
 'An immobile vehicle outside the emergency lane requires emergency lights, a warning at least150m behind and prompt notification to either named authority.',
 'Auction costs of10thousand for cars and2thousand for motorcycles/mopeds are preserved; these are not dossier fees.',
 'The20-year term is counted from production year and applies to the asked at-least9-person category excluding driver.',
 'Vehicle mass composition preserves own mass, optional special equipment, persons, luggage, cargo and securing equipment.',
 'Motorcycles/mopeds are explicitly excluded while specialized machines are included in clause1.',
 'The01January2017 date is in the original-rule text; the answer explicitly avoids treating it as present validity of every consolidated provision.',
 'The database list includes infrastructure already put into operation at point c.',
 'The asked powered four-wheel freight vehicle permits at most5 persons excluding driver and at most2 seat rows.',
 'Before15January, previous-year list and all three recipient authorities match the inspection-facility duty.',
 'The Ministry actor is supplied by Article5 heading; entry15 expressly permits data-entry expenditure.',
 'The circular scope expressly covers oversized/heavy cargo transport and vehicle cargo loading.',
 'Scope is inspection/first-inspection exemption for motor vehicles excluding motorcycles/mopeds and specialized machines.',
 'Urban road location is inner-city/inner-town administrative limits and all enumerated forms are preserved.',
 'The date is strictly before01July2012 and the text encourages exchange rather than making it mandatory.',
 'Dossier sale prices100thousand/car and50thousand/motorcycle or moped are distinct from auction bid steps/costs.',
 'Revocation condition preserves OR between at-least5 suspension occasions and at-least3 certificate withdrawals during12continuous months.',
 'The local-government actor is explicit in Article6 heading and entry14 permits data-entry expenditure.',
 'The1000m ordinary spacing and greater/lesser special-case exception are both stated.',
 'The carriageway definition is exactly the road portion used by road vehicles to travel.',
 'The source explicitly names Articles37and38 of the2024 road-traffic-order law.',
 'January reporting preserves distinct traffic-police recipient for expired-life lists and environmental recipient for emissions results.',
 'Freight operator must inspect/confirm consignment declaration and issue2copies, one per party.',
 'Only-one-row vehicle exception and suitable child restraint duty match the conjunctive age/height condition in the query.',
 'The dossier acceptance window begins at auction publication and ends2days before opening.',
 'Each additional inspection line beginning with the third requires625square metres, preserving the threshold.',
 'The support amount is capped by both10percent of administrative fine and5million per case.',
 'The three local road-management bodies are exactly provincial specialized body, district specialized body and commune People committee.',
 'At-least29seats excluding driver and at-least27preschool/primary pupils requires at-least2managers.',
 'Selected auction organization and selected auctioneer are explicit subjects in clause2; unlike the previous TRAIN participant-actor fact.',
 'Policy is social resource mobilization and diversification of infrastructure investment/building/management/operation/exploitation/maintenance methods.',
 'The law scope expressly includes patrol, inspection and traffic accident resolution.',
 'Development according to planning, efficient resources, intermodal connection and advanced science/technology requirements are all present.',
 'Natural-drainage easement, no obstruction, damage minimization and compensation duties are preserved.',
 'Illegal road connections and unauthorized dismantling/movement/distortion of road works are expressly prohibited.',
 'The road law scope is road activities and state management of those activities.',
 'The rule requires gradual investment/building/upgrading/renovation to meet road technical standards; no deadline is invented.',
 'Urban transportation land share11to26percent and conformity with the urban infrastructure/landscape standards are stated.',
 'Corridor begins at outer protection/maintenance-land edge on both sides, for safety, visibility and limiting environmental impact.',
 'Axle load is total vehicle mass distributed on each axle or axle group, not a numerical maximum weight limit.',
]

NEGATIVE_TOPICS = {
 'au::3841f8f77aeb9de0888a6464': 'only defines the carriageway as the road portion used by vehicles for travel',
 'au::7ca19a3c9f3681e125cebc07': 'only sets625square metres for each additional inspection line from the third onward',
 'au::0beb5f77c5fa10a6a65de7dd': 'only requires planning connections between cities, areas/localities and bus stations',
}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def main():
    if OUT.exists(): raise ValueError('immutable_review_exists')
    read=lambda p:[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x]
    questions=read(PARENT/'questions.jsonl'); negatives=read(PARENT/'negative-proposals.jsonl')
    if len(questions)!=50 or len(negatives)!=100 or len(REASONS)!=50:raise ValueError('review_count_mismatch')
    qreviews=[]; nreviews=[]
    by_id={q['id']:q for q in questions}
    source_issues=[]
    for q,reason in zip(questions,REASONS):
        raw=(ROOT/'data/laws/unified37/v1'/q['source_md']).read_bytes()
        span=raw.decode('utf-8-sig')[q['source_char_start']:q['source_char_end']]
        if hashlib.sha256(raw).hexdigest()!=q['source_sha256'] or hashlib.sha256(span.encode()).hexdigest()!=q['source_quote_sha256']:
            source_issues.append(q['id'])
        qreviews.append({'query_id':q['id'],'verdict':'HOLD' if q['id'] in source_issues else 'PASS',
                         'reason':reason,'question_sha256':digest(q),'reviewer_agent':AGENT,
                         'scope':'source-relative query/answer/complete positive evidence entailment; not legal-current validity'})
    for n in negatives:
        q=by_id[n['query_id']]
        if n['candidate_unit_id'] not in NEGATIVE_TOPICS:raise ValueError('negative_text_not_read')
        nreviews.append({'query_id':q['id'],'candidate_unit_id':n['candidate_unit_id'],
            'verdict':'PASS_ZERO_FACT_NEGATIVE','reason':'Candidate '+NEGATIVE_TOPICS[n['candidate_unit_id']]+'. It supplies none of the requested answer facts for: '+q['query'],
            'candidate_passage_sha256':hashlib.sha256(n['candidate_passage'].encode()).hexdigest(),
            'reviewer_agent':AGENT,'supported_fact_indexes':[], 'uncertain':False})
    OUT.mkdir(parents=True)
    payload={'question-reviews.jsonl':qreviews,'negative-reviews.jsonl':nreviews,
             'summary.json':{'questions_reviewed':50,'positive_semantic_pass':50-len(source_issues),'source_binding_issues':source_issues,
                             'negative_pairs_reviewed':100,'negative_zero_fact_pass':100,'negative_unique_passages':3,
                             'confirmed_remaining_train_duplicate':0,'novelty_review_scope':'All332 TFIDF screen; top1 nearest query/facts manually read for each50; not exhaustive semantic proof.',
                             'carried_aliases_checked':5,'all_carried_alias_pairs_same_component':True,
                             'carried_alias_components_quarantined':True,'protected_active_split_components':0,
                             'train_admitted':False,'scope_limits':['Negatives are easy and use only three distinct passages; no hard-negative quality claim.',
                                                                     'Source-relative semantic review; not independent PDF visual/OCR or current-law certification.',
                                                                     'This review cannot certify the entire all33 denominator or new blind evaluation split.']}}
    outputs=[]
    for name,value in payload.items():
        text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in value) if name.endswith('.jsonl') else json.dumps(value,ensure_ascii=False,indent=2)+'\n'
        (OUT/name).write_text(text,encoding='utf-8')
        outputs.append({'path':name,'sha256':hashlib.sha256(text.encode()).hexdigest()})
    manifest={'schema':'r26-independent-semantic-review-v1','reviewer_agent':AGENT,'train_admitted':False,
              'files':outputs,'inputs':[{'path':str(p.resolve()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [PARENT/'questions.jsonl',PARENT/'negative-proposals.jsonl',Path(__file__)]]}
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(payload['summary.json'],ensure_ascii=False,indent=2))


if __name__=='__main__':main()
