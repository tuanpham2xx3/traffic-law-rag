"""Source-relative TT105 effects, preserving the explicit 2026/2027 exception."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage,normalized
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def select_units(units,doc,article,clause=None,point=None):
    matches=[u for u in units if u['instrument_id']==doc and u.get('article')==article
             and (clause is None or u.get('clause')==clause)
             and (point is None or u.get('point')==point)]
    if not matches:raise ValueError('unbound_locator:'+str((doc,article,clause,point)))
    return matches


def main():
    s105=ROOT/'reports/missing12-tt105-scopes-v2'
    s65=ROOT/'reports/missing12-source-corrections-v1/TT-65-2024-BCA'
    s13=ROOT/'reports/missing12-relation-scopes-v1'
    for stage in (s105,s65,s13):
        errors=_verify_stage_manifest(stage)
        if errors:raise ValueError(errors)
    units=load_jsonl(s105/'answer-units.jsonl')+load_jsonl(s65/'answer-units.jsonl')
    units += [u for u in load_jsonl(s13/'root-bound-answer-units.jsonl') if u['instrument_id']=='TT-13-2025-BCA']
    pins=set()

    def witness(doc,article,clause=None,point=None):
        rows=select_units(units,doc,article,clause,point)
        if len({u['source_id'] for u in rows})!=1:raise ValueError('ambiguous_target_edition')
        path=Path(rows[0]['source_md'])
        if not path.is_absolute():path=ROOT/'data/laws/unified37/v1'/path
        pins.add(path);data=path.read_bytes();text=data.decode('utf-8-sig')
        if any(sha_bytes(data)!=u['source_sha256'] or text[u['char_start']:u['char_end']]!=u['raw_quote'] for u in rows):
            raise ValueError('source_span_changed')
        lo=min(u['char_start'] for u in rows);hi=max(u['char_end'] for u in rows)
        return dict(instrument_id=doc,article=article,clause=clause,point=point,
            source_id=rows[0]['source_id'],source_md=str(path),source_sha256=sha_bytes(data),
            char_start=lo,char_end=hi,exact_quote=text[lo:hi],quote_sha256=sha_bytes(text[lo:hi].encode()),
            unit_ids=[u['unit_id'] for u in rows])

    effects=[]
    def add(kind,source,target,date=None,until=None,condition=None):
        effects.append(dict(effect_id='TT105-reviewed-effect-'+str(len(effects)+1).zfill(3),
            operation=kind,source=witness('TT-105-2026-BCA',*source),target=witness(*target),
            effective_from=date,effective_through_inclusive=until,condition=condition,
            time_basis='literal supplied TT105 Article6; not an exhaustive current-law determination',
            semantic_reviewer='Codex /root',review_kind='self_review',authoring_authorized=False))

    # Replacement graph is separate from the provision-specific time graph.
    for article,target in [('1',('TT-65-2024-BCA','6')),('2',('TT-65-2024-BCA','7')),
                           ('3',('TT-65-2024-BCA','8','4'))]:
        add('replace_rule_scope',(article,),target,
            date='2026-07-01' if article!='1' else None,
            condition='Article1 clauses1–3 deferred to2027-07-01; do not assign one date to whole Article1' if article=='1' else None)
    add('replace_phrase',('4','1'),('TT-65-2024-BCA','4','2'),date='2026-07-01')
    old='Phòng Cảnh sát giao thông Công an tỉnh, thành phố trực thuộc trung ương'
    if old.casefold() not in normalized(effects[-1]['target']['exact_quote']).casefold():
        raise ValueError('old_phrase_not_in_article4_clause2')

    for target in [('TT-13-2025-BCA','6','1','b'),('TT-65-2024-BCA','6','2','b'),
                   ('TT-65-2024-BCA','6','4'),('TT-65-2024-BCA','6','5','b')]:
        add('ceases_effect',('6','2'),target,date='2026-07-01')
    for target in [('TT-13-2025-BCA','6','1','a'),('TT-65-2024-BCA','6','2','a'),
                   ('TT-65-2024-BCA','6','3'),('TT-65-2024-BCA','6','5','a'),
                   ('TT-105-2026-BCA','6','5')]:
        add('continues_temporarily',('6','3'),target,until='2027-06-30')
    for clause in ('1','2','3'):
        add('deferred_commencement',('6','6'),('TT-105-2026-BCA','1',clause),date='2027-07-01')
    for point in ('c','d','đ','e'):
        add('conditional_theory_pass_reference',('6','5'),('TT-65-2024-BCA','6','3',point),
            date='2026-07-01',until='2027-06-30',condition='person holding automobile driving licence with all points deducted')
    add('pending_application_transition',('6','4'),('TT-65-2024-BCA','7'),date='2026-07-01',
        condition='registered under TT65 before TT105 commencement but examination held afterwards; follow TT105')

    # Explicitly retained, not silently swallowed by the restored Article5.
    held=[dict(source=witness('TT-105-2026-BCA','4','2'),operation='repeal_appendix_and_forms',
               target_instrument='TT-65-2024-BCA',target_forms=['01','02'],
               disposition='HOLD_APPENDIX_TARGET_UNIT_WITNESS_ABSENT'),
          dict(source=witness('TT-105-2026-BCA','5'),operation='issue_forms',target_forms=['01','02'],
               disposition='EXCLUDE_BLANK_FORMS_FROM_NORMATIVE_FACT_AUTHORING')]
    # Date literals must be in their actual source scopes, not inferred from metadata.
    for e in effects:
        q=normalized(e['source']['exact_quote'])
        if e['operation']=='deferred_commencement' and '01 tháng 7 năm 2027' not in q:
            raise ValueError('deferred_date_not_literal')
        if e['operation']=='continues_temporarily' and '30 tháng 6 năm 2027' not in q:
            raise ValueError('temporary_end_not_literal')
    summary=dict(gate='TT105_SOURCE_RELATIVE_TYPED_EFFECTS_REVIEWED_FOR_CLOSURE',
        effects=len(effects),held_form_scopes=len(held),source_span_errors=0,
        deferred_provisions=3,current_law_certified=False,full_relation_closed=False,
        authoring_authorized=0,train_admissions=0)
    write_stage(ROOT/'reports/missing12-tt105-typed-effects-v1',
        {'typed-effects.jsonl':effects,'held-form-scopes.jsonl':held,'summary.json':summary},
        schema='missing12-tt105-source-relative-typed-effects-v1',
        inputs=[s105/'manifest.json',s65/'manifest.json',s13/'manifest.json',Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
