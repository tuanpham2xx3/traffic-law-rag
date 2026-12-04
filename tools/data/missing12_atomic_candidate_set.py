"""Freeze reviewed claim candidates and exact full context, not authoring slots."""
import json
import re
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage,normalized
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data import missing12_atomic_review as original_claims


def main():
    base=ROOT/'reports/missing12-source-revision-bundle-v2'
    focus_stage=ROOT/'reports/missing12-fact-focus-review-v2'
    locator_stage=ROOT/'reports/missing12-fact-locators-v1'
    for s in (base,focus_stage,locator_stage):
        if issues:=_verify_stage_manifest(s):raise ValueError(issues)
    units=load_jsonl(base/'answer-units.jsonl');uid={u['unit_id']:u for u in units}
    facts=load_jsonl(focus_stage/'refined-fact-foci.jsonl')
    locators={r['fact_review_id']:r for r in load_jsonl(locator_stage/'fact-locators.jsonl')}
    rows=[];pins=set()
    for index,f in enumerate(facts):
        u=uid[f['unit_id']];path=Path(f['source_md']);pins.add(path);data=path.read_bytes();text=data.decode('utf-8-sig')
        if sha_bytes(data)!=f['source_sha256'] or text[u['char_start']:u['char_end']]!=u['raw_quote']:raise ValueError('candidate_source_binding')
        same=[v for v in units if v['source_id']==u['source_id'] and v.get('article')==u.get('article')]
        heading=min(same,key=lambda v:v['char_start'])
        if heading.get('clause') is not None:raise ValueError('missing_complete_article_heading')
        heading_text=re.sub(r'<!--.*?-->','',heading['raw_quote'],flags=re.S).strip()
        parent=None
        if u.get('point'):
            parents=[v for v in same if v.get('clause')==u.get('clause') and v.get('point') is None and v['char_start']<u['char_start']]
            if parents:parent=max(parents,key=lambda v:v['char_start'])
        loc=dict(locators[f['fact_review_id']])
        if loc['unit_id']!=u['unit_id']:
            if f['instrument_id']!='ND-168-2024':raise ValueError('unexpected_locator_rebinding')
            loc=dict(fact_review_id=f['fact_review_id'],unit_id=u['unit_id'],source_id=u['source_id'],
                source_sha256=u['source_sha256'],source_container=dict(instrument_id=u['instrument_id'],article=u['article'],clause=u.get('clause'),point=u.get('point')),
                quoted_target=None,locator_kind='ordinary_source_provision',authoring_authorized=False)
        if loc['quoted_target']:
            # Parser inherited clauses may belong to a quoted target. Use the
            # explicitly reviewed source operation as the amendment context.
            inherited=loc['amendment_lead_witness']['exact_quote']
        else:inherited=parent['raw_quote'] if parent else ''
        passage='\n'.join(dict.fromkeys(normalized(x) for x in (heading_text,inherited,u['raw_quote']) if x))
        claim=f.get('reviewed_atomic_claim') or original_claims.CLAIMS[index]
        witness=dict(source_md=str(path),source_sha256=sha_bytes(data),char_start=u['char_start'],char_end=u['char_end'],
                     raw_quote=u['raw_quote'],quote_sha256=u['quote_sha256'])
        rows.append(dict(fact_id=f['fact_review_id'],unit_id=u['unit_id'],instrument_id=u['instrument_id'],
            source_id=u['source_id'],family=u['family'],atomic_claim=claim,focus=f['reviewed_focus'],
            source=witness,complete_heading_unit_id=heading['unit_id'],complete_heading=heading['raw_quote'],
            parent_unit_id=parent['unit_id'] if parent else None,locator=loc,passage=passage,
            passage_sha256=sha_bytes(passage.encode()),physical_pages=u['physical_pages'],pdf_bindings=u['pdf_bindings'],
            review_kind='root_source_context_and_atomic_claim_reading; original43 independent_agent_authored_descriptions_retained',
            semantic_source_reviewed=True,version_scope='frozen supplied edition only; never a consolidated current-law claim',
            protected_and_relation_closure_reviewed=False,split_authorized=False,authoring_authorized=False,
            positive_negative_labels_reviewed=False,train_admitted=False))
    if len(rows)!=50 or len({r['unit_id'] for r in rows})!=50:raise ValueError('candidate_set_not50')
    summary=dict(gate='SOURCE_CONTEXT_ATOMIC_CANDIDATES_NOT_AUTHORING',claims=50,source_context_errors=0,
        complete_headings_retained=True,source_and_quoted_locators_separated=True,authoring_slots=0,questions=0,admissions=0)
    write_stage(ROOT/'reports/missing12-atomic-candidates-v1',{'atomic-candidates.jsonl':rows,'summary.json':summary},
        schema='missing12-source-context-atomic-candidate-set-v1',
        inputs=[base/'manifest.json',focus_stage/'manifest.json',locator_stage/'manifest.json',Path(original_claims.__file__),Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
