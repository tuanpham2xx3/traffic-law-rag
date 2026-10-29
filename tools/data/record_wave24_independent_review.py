"""Record independent Codex semantic judgments pinned to the exact draft bytes.

This is a recorder of manual source reading, not an automatic semantic judge.
"""
import hashlib
import json
from pathlib import Path

H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
EXPECTED='9856b90cb17cea5384de44fc93cf30a971f4ebe4ae4636d4c56d2e4005ee0263'
REASONS=[
 'The question asks only the refusal-response branch of certificate reissue. The source names the training institution head or Department of Construction, and requires a written response stating reasons. The two-working-day issuance branch is not requested.',
 'The source explicitly applies the one-working-day deadline from receipt of a complete valid dossier to extension of circulation for GMS-country vehicles. The question does not ask the length of the extended permit or invent an extension duration.',
 'Ownership transfer while the insurance certificate remains effective and the old owner are explicit in both question and passage. The right is termination under Article11, not automatic transfer, refund amount or unconditional termination procedure.',
 'The question expressly limits itself to point a after driving-training licence revocation and asks the deadline. The visible inherited opening establishes the facility duty. Ten days from effectiveness of the revocation decision is exact; other duties are not asked.',
 'The question expressly asks only the ratio to whole-vehicle length. The source supports a ceiling of1.1 times. The20m and10percent limits and container-like-device branch are not represented as absent or overridden; they are outside this narrow question.',
 'The question is limited to point a and the cross-referenced nonmotorized-vehicle group. The source supports an effective braking system/component. It does not purport to enumerate all operating conditions or identify unseen vehicle subtypes.',
 'Type E, passenger transport and repeated trips in a year appear explicitly. The fact preserves the periodic qualification. The question does not broaden the answer to other permit types, routes or a universal international-transport entitlement.',
 'The question limits itself to point a: a car towing a one-cluster trailer and a coupling-to-cluster distance at least3.7m. The full passage defines that measurement and supports total combination mass at most45 tonnes. No other axle configuration is asked.',
 'The direct-submission branch is explicit. The fact covers both requested parts: a photo taken directly at the receiving location and fee completion when the dossier is accepted. Online payment obligations and submission channels are not mistakenly substituted.',
 'The replacement passage is about motor-vehicle insurance, not construction/fire insurance. The question preserves premium adjustment based on claims/accident history, and the fact states a maximum15percent relative to AppendixI rates.',
 'The question chooses the already-received pre-effectiveness dossier branch and asks the governing time. The source says the law effective at the time the dossier was received. It does not ask or infer the decree effective calendar date or every postal case.',
 'The source explicitly states that a refusal to extend circulation for Chinese vehicles must be answered in writing with reasons. The question selects that branch only. The duplicated source words about vehicles do not change the asked refusal duty.',
 'The question preserves the previously licensed operator and missing Article11 clause1 requirement. The fact gives01 January2026 as the date the requirement must be met. It does not claim the unseen substantive Article11 condition or current validity.',
 'The question asks the symbol of the circular repealed by this source clause. The full visible sentence names35/2024/TT-BGTVT and its subject. This is a source-relative repeal statement, not a certification of the entire present legal regime.',
 'The passage establishes the directly managing/operating authority and requires synchronization with the road-traffic-order-and-safety database. The fact identifies that database. It does not invent the contents of Article10 clause3.',
 'The question preserves trailers/semitrailers pulled by cars without containers and asks which transport phenomena securing cargo must prevent. The visible source supports no shifting or spilling. It does not ask unseen height figures from Article16 clauses1/2.',
 'The source permits up to5percent reduction of property-damage compensation for the accident-notification failure, which the question explicitly selects. The answer does not apply the deduction to bodily injury or state that deduction is automatic.',
 'The source-visible opening identifies the tandem axle cluster and distance between its two axle centres. The question retains distance below1.0m and asks the ceiling only. The fact preserves the at-most11tonnes operator and unit.',
 'The question asks only the minimum theory-time proportion in point b, not all graduation conditions. The source explicitly says at least70percent. Practical-distance/time requirements remain visible but outside the narrowed question.',
 'The source expressly lets previously absent/failed examinees retain already-passed components for registration after effectiveness. The question asks that right only; it does not invent expiry of retained results or the unseen conversion licence category.',
 'The passage is road-traffic education despite the multipurpose parent decree. It expressly makes compliance one criterion for student conduct evaluation/classification. The question does not claim that this is the only criterion or infer other curriculum duties.',
 'The extension branch explicitly applies to Cambodian vehicles and requires returning the Cambodia-Vietnam inter-transport permit. The question asks that document only, not the extension deadline or a permit from a different bilateral route.',
 'The question selects the dossier-repair/supplement notification branch and asks the deadline from receipt. The passage supports one working day. It does not confuse the deadline with a complete-dossier decision or claim a sole notification channel.',
 'The source explicitly lists both asset value used to calculate registration fee and the fee amount among vehicle registration-fee information. The question asks whether those two entries are included, not an exhaustive list; the fact covers both.'
]


def run(root):
    source=root/H/'source-relative-question-wave24-draft-v1/questions.jsonl'
    raw_bytes=source.read_bytes()
    sha=lambda value:hashlib.sha256(value).hexdigest()
    if sha(raw_bytes)!=EXPECTED:raise ValueError('manually_reviewed_input_changed')
    output=root/H/'source-relative-wave24-independent-v1'
    if output.exists():raise FileExistsError(output)
    lines=raw_bytes.splitlines()
    if len(lines)!=len(REASONS):raise ValueError('review_count_changed')
    reviews=[]
    for i,(raw,reason) in enumerate(zip(lines,REASONS,strict=True),1):
        row=json.loads(raw);case=row['case'];packet=row['packet']
        if case['id']!=f'amendment-wave-{i:03d}':raise ValueError('id_changed')
        full=packet['source']['passage'];visible=row['source_visible']
        if visible!=full:raise ValueError('manual_visibility_changed')
        facts=case['required_facts']
        if any(f['quote'] not in visible for f in facts):raise ValueError('quote_not_visible')
        fact_bytes=json.dumps(facts,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
        notes=[]
        if i==9:notes.append('The single fact contains both requested obligations; split into atomic facts before per-fact negative mining.')
        if i==24:notes.append('The single fact lists two requested fields; split into atomic facts if label mining evaluates them separately.')
        reviews.append({'id':case['id'],'raw_row_sha256':sha(raw),'fact_sha256':sha(fact_bytes),
            'source_passage_sha256':sha(full.encode()),'visible_passage_sha256':sha(visible.encode()),
            'reviewer':'Codex subagent','reviewer_agent':'/root/review_wave24_now',
            'review_method':'independent_manual_full_source_query_fact_reading',
            'verdict':'PASS','reasons':[reason],'notes':notes,'source_relative_only':True,
            'current_law_certified':False,'train_admitted':False})
    output.mkdir(parents=True)
    p=output/'reviews.jsonl';p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in reviews),encoding='utf-8')
    summary={'gate':'PASS_INDEPENDENT_WAVE24_SEMANTIC_REVIEW','passed':True,'rows':24,'pass_count':24,'fail_count':0,
        'reviewer':'Codex subagent','reviewer_agent':'/root/review_wave24_now','source_relative_only':True,
        'current_law_certified':False,'negative_labels_reviewed':0,'train_admitted':False,
        'limitations':['Semantic source-relative review only; final source-family split and negative labels require separate gates.',
                       'Questions009 and024 have composite fact strings; split before atomic-fact negative mining if needed and rejudge that fact revision.']}
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    recorder=Path(__file__).resolve()
    manifest={'schema':'independent-wave24-review-v1','inputs':{str(source.relative_to(root)):EXPECTED,
        str(recorder.relative_to(root)):sha(recorder.read_bytes())},
        'outputs':{p.name:sha(p.read_bytes()) for p in output.iterdir() if p.is_file()},'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':print(json.dumps(run(Path(__file__).resolve().parents[2]),indent=2))
