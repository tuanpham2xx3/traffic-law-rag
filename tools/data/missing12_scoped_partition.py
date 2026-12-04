"""Prove selected fact/context disjointness from retained unresolved scopes.

This is a new bounded disposition proof. It does not suppress the original
all33 whole-declaration STOP, resolve form contents or grant authoring slots.
"""
import json
import re
from pathlib import Path
from collections import defaultdict
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_component_closure import UnionFind
from tools.data.all33_bounded_revision import PROTECTED_INSTRUMENTS
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def overlaps(a,b,c,d):return a<d and c<b


def target_touches_family(target,family):
    doc,kind=family.split('::',1)
    if doc!=target['instrument_id']:return False
    if target['kind']=='whole_instrument':return True
    if target['kind']=='form_or_appendix':return not kind.startswith('dieu_') and kind!='preamble'
    raise ValueError('unknown_target_namespace')


def main():
    bundle=ROOT/'reports/missing12-source-revision-bundle-v2'
    selected=ROOT/'reports/missing12-atomic-candidates-v1'
    reviewed=ROOT/'reports/missing12-relation-completion-v2'
    old=ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/03-components'
    edge_stage=ROOT/'reports/missing12-relation-completion-v1'
    for s in (bundle,selected,reviewed,old,edge_stage):
        if errors:=_verify_stage_manifest(s):raise ValueError(errors)
    units=load_jsonl(bundle/'answer-units.jsonl');by_id={u['unit_id']:u for u in units}
    registry=load_jsonl(bundle/'source-files.jsonl');docs={r['instrument_id'] for r in registry}
    families={u['family'] for u in units};uf=UnionFind(families)
    edges=[]

    def union(fs,kind,receipt):
        fs=sorted(set(fs))
        if not set(fs)<=families:raise ValueError('relation_family_missing:'+str(fs))
        for f in fs[1:]:uf.union(fs[0],f)
        edges.append(dict(families=fs,kind=kind,receipt=receipt))
    # Carry existing grouping, not its old broad declaration dispositions.
    for c in load_jsonl(old/'components.jsonl'):union(c['families'],'prior_component_group',c['component_id'])
    for e in load_jsonl(edge_stage/'proposal-edges.jsonl'):
        union([e['left_family'],e['right_family']],'reviewed_conservative_article_witness',e.get('source_scope_id',e.get('kind')))
    aliases=load_jsonl(reviewed/'carried-semantic-alias-receipts.jsonl')
    for a in aliases:
        for side in ('left','right'):
            u=by_id[a[side+'_unit_id']]
            if u['family']!=a[side+'_family'] or u['quote_sha256']!=a[side+'_quote_sha256']:raise ValueError('stale_known_alias')
        union([a['left_family'],a['right_family']],'known_semantic_alias',a['reason'])
    for e in load_jsonl(reviewed/'carried-typed-effects.jsonl'):
        fs=[w['instrument_id']+'::dieu_'+w['article'] for w in (e['source'],e['target'])]
        union(fs,'source_relative_temporal_or_replacement_effect',e['effect_id'])

    residual=[];pins=set();accounted=[]
    def add(index,source,targets,kind):
        path=Path(source['source_md'])
        if not path.is_absolute():path=ROOT/'data/laws/unified37/v1'/path
        pins.add(path);data=path.read_bytes();text=data.decode('utf-8-sig')
        lo=source.get('char_start',source.get('source_char_start'));hi=source.get('char_end',source.get('source_char_end'))
        quote=source.get('exact_quote',source.get('exact_source_quote'))
        digest=source.get('quote_sha256',source.get('source_quote_sha256'))
        if sha_bytes(data)!=source['source_sha256'] or text[lo:hi]!=quote or sha_bytes(quote.encode())!=digest:
            raise ValueError('residual_source_binding_failed:'+str(index))
        for t in targets:
            if kind=='external_target_absent' and t['instrument_id'] in docs:raise ValueError('claimed_external_target_in_registry')
        residual.append(dict(residual_id='bounded-residual-'+str(len(residual)+1),original_receipt=index,
            source_md=str(path),source_sha256=sha_bytes(data),char_start=lo,char_end=hi,exact_quote=quote,
            quote_sha256=digest,targets=targets,kind=kind,disposition='NO_AUTHORING_RETAINED_UNRESOLVED',
            legal_effect_content_certified=False))

    obligations=load_jsonl(reviewed/'reviewed-operative-item-obligations.jsonl')
    originals=load_jsonl(reviewed/'residual-obligations.jsonl')
    for i,r in enumerate(originals):
        kind=r['kind']
        if kind=='mixed_appendix_target_witness_absent':
            add(i,r,[dict(instrument_id=r['target_instrument'],kind='form_or_appendix')],kind)
        elif kind=='tt105_held_form_scope':
            e=r['evidence'];src=e['source']
            add(i,src,[dict(instrument_id=e.get('target_instrument','TT-105-2026-BCA'),kind='form_or_appendix')],kind)
        elif kind=='external_target_absent':
            e=r['evidence'];e=dict(e,exact_source_quote=e.get('exact_source_quote'))
            add(i,e,[dict(instrument_id=e['target_instrument'],kind='whole_instrument')],kind)
        elif kind=='circular_appendix_or_form_effect':
            scope=r['source_scope']
            if scope.startswith('TT-51-2025-BCA::') or scope.startswith('TT-13-2025-BCA::outer_article_12'):
                doc='TT-51-2025-BCA' if scope.startswith('TT-51') else 'TT-13-2025-BCA'
                wanted=['3','4','6'] if doc.startswith('TT-51') else ['12']
                sub=[x for x in obligations if x['source_instrument']==doc and x['source_item'] in wanted]
                if len(sub)!=len(wanted):raise ValueError('missing_reviewed_form_subpartitions')
                for x in sub:add(i,x,[dict(instrument_id=r['target_instrument'],kind='form_or_appendix')],'reviewed_exact_form_subpartition')
                # Check every strong form marker in the old aggregate envelope.
                for m in re.finditer(r'Phụ lục|ĐKX\d+',r['exact_quote'],re.I):
                    absolute=r['char_start']+m.start()
                    if not any(x['char_start']<=absolute<x['char_end'] for x in sub):raise ValueError('unaccounted_form_marker_in_aggregate')
            elif scope.startswith('TT-105') and scope.endswith('outer_article_2'):
                sub=[u for u in units if u['instrument_id']=='TT-105-2026-BCA' and u.get('article')=='2'
                     and ((u.get('clause')=='1' and u.get('point')=='a') or u.get('clause')=='9')]
                if len(sub)!=2:raise ValueError('missing_application_or_record_reference_scope')
                for u in sub:
                    add(i,dict(source_md=u['source_md'],source_sha256=u['source_sha256'],char_start=u['char_start'],char_end=u['char_end'],
                               exact_quote=u['raw_quote'],quote_sha256=u['quote_sha256']),
                        [dict(instrument_id=d,kind='form_or_appendix') for d in ('TT-65-2024-BCA','TT-105-2026-BCA')],
                        'form_reference_only_no_form_content_in_selected_claim')
                for m in re.finditer(r'Mẫu số',r['exact_quote']):
                    absolute=r['char_start']+m.start()
                    if not any(u['char_start']<=absolute<u['char_end'] for u in sub):raise ValueError('unaccounted_tt105_form_reference')
            else:
                target_kind='whole_instrument' if r.get('protected') else 'form_or_appendix'
                add(i,r,[dict(instrument_id=r['target_instrument'],kind=target_kind)],kind)
        else:raise ValueError('unknown_residual_kind:'+kind)
        accounted.append(i)
    if accounted!=list(range(len(originals))):raise ValueError('residual_receipt_omitted')

    # Existing base editions also declare external replacements/amendments.
    extra=[('TT-79-2024-BCA','38','2',['TT-24-2023-BCA','TT-28-2024-BCA']),
           ('ND-168-2024','52',None,['ND-100-2019','ND-123-2021']),
           ('ND-165-2024','68','3',['ND-11-2010','ND-100-2013','ND-64-2016','ND-125-2018','ND-117-2021','ND-01-2024','ND-32-2014','ND-25-2023']),
           ('ND-165-2024','68','4',['ND-70-2022'])]
    for doc,article,clause,targets in extra:
        group=[u for u in units if u['instrument_id']==doc and u.get('article')==article and (clause is None or u.get('clause')==clause)]
        if not group:raise ValueError('missing_base_outgoing_effect')
        u=group[0];path=Path(u['source_md'])
        if not path.is_absolute():path=ROOT/'data/laws/unified37/v1'/path
        text=path.read_bytes().decode('utf-8-sig');lo=min(u['char_start'] for u in group);hi=max(u['char_end'] for u in group)
        add('base-outgoing:'+doc+':'+article,dict(source_md=str(path),source_sha256=u['source_sha256'],char_start=lo,char_end=hi,
            exact_quote=text[lo:hi],quote_sha256=sha_bytes(text[lo:hi].encode())),
            [dict(instrument_id=t,kind='whole_instrument') for t in targets],'external_target_absent')

    grouped=defaultdict(list)
    for f in families:grouped[uf.find(f)].append(f)
    ownership={f:fs for fs in grouped.values() for f in fs}
    facts=load_jsonl(selected/'atomic-candidates.jsonl');receipts=[]
    for fact in facts:
        fs=ownership[fact['family']];protected=sorted({f.split('::')[0] for f in fs}&PROTECTED_INSTRUMENTS)
        contexts=[by_id[x] for x in (fact['unit_id'],fact['complete_heading_unit_id'],fact.get('parent_unit_id')) if x]
        hits=[]
        for r in residual:
            if any(c['source_sha256']==r['source_sha256'] and overlaps(c['char_start'],c['char_end'],r['char_start'],r['char_end']) for c in contexts):
                hits.append(r['residual_id']+':source_context_overlap')
            if any(target_touches_family(t,f) for t in r['targets'] for f in fs):hits.append(r['residual_id']+':reachable_target_overlap')
        receipts.append(dict(fact_id=fact['fact_id'],unit_id=fact['unit_id'],family=fact['family'],
            reachable_families=sorted(fs),protected_instruments=protected,residual_hits=hits,
            status='PASS_BOUNDED_RESIDUAL_DISJOINTNESS' if not protected and not hits else 'HOLD_SCOPED_DEPENDENCY',authoring_authorized=False))
    summary=dict(gate='BOUNDED_DISPOSITION_PROOF_REQUIRES_INDEPENDENT_REVIEW',selected_facts=len(facts),
        residual_receipts_accounted=len(accounted),retained_residual_ranges=len(residual),
        passed=sum(r['status'].startswith('PASS') for r in receipts),
        held=[dict(fact_id=r['fact_id'],protected=r['protected_instruments'],hits=r['residual_hits']) for r in receipts if r['status'].startswith('HOLD')],
        known_aliases_carried=len(aliases),original_all33_gate_changed=False,full_declarations_certified=False,
        authoring_authorized=0,train_admissions=0,
        limits=['Finite source-relative selected-fact dependency disposition, not global legal or semantic completeness',
                'Form/external content remains unresolved and retained; no authoring from residual scopes'])
    write_stage(ROOT/'reports/missing12-scoped-partition-proof-v1',
        {'retained-residuals.jsonl':residual,'fact-disjointness.jsonl':receipts,'closure-edges.jsonl':edges,
         'family-groups.jsonl':[dict(families=sorted(fs)) for fs in grouped.values()],'summary.json':summary},
        schema='missing12-bounded-selected-fact-disposition-proof-v1',
        inputs=[s/'manifest.json' for s in (bundle,selected,reviewed,old,edge_stage)]+[Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
