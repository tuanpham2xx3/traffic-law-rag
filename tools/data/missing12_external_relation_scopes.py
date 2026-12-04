"""Localize external replacement scopes; never invent absent target witnesses."""
import json
import re
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.missing12_effect_items import numbered_items


def lettered_items(text,expected):
    # This parser is for a reviewed, flat list only. Fail closed on another list.
    end_match=re.search(r'^2\.\s',text,re.M)
    end=end_match.start() if end_match else len(text)
    matches=list(re.finditer(r'^([a-zđ])\)\s',text[:end],re.M))
    if [m.group(1) for m in matches]!=expected:
        raise ValueError('ambiguous_lettered_effect_items')
    return [(m.group(1),m.start(),matches[i+1].start() if i+1<len(matches) else end,
             text[m.start():matches[i+1].start() if i+1<len(matches) else end]) for i,m in enumerate(matches)]


def main():
    parent=ROOT/'reports/missing12-relation-scopes-v1'
    scopes=load_jsonl(parent/'source-scopes.jsonl')
    reg_file=ROOT/'reports/all33-coverage-v2/01-registry/source-files.jsonl'
    represented={r['instrument_id'] for r in load_jsonl(reg_file)}
    rows=[];pins=set()

    def add(scope,start,end,quote,target,operation,target_scope,domain):
        path=ROOT/'data/laws/unified37/v1'/scope['source_md'];pins.add(path)
        data=path.read_bytes();text=data.decode('utf-8-sig')
        lo=scope['source_char_start']+start;hi=scope['source_char_start']+end
        if sha_bytes(data)!=scope['source_sha256'] or text[lo:hi]!=quote:
            raise ValueError('source_binding_failed')
        if target in represented:
            raise ValueError('expected_external_target_is_in_corpus:'+target)
        rows.append(dict(relation_id=scope['scope_id']+'::external_'+str(len(rows)+1),
            source_instrument=scope['instrument_id'],source_md=scope['source_md'],source_sha256=scope['source_sha256'],
            source_char_start=lo,source_char_end=hi,exact_source_quote=quote,source_quote_sha256=sha_bytes(quote.encode()),
            target_instrument=target,operation=operation,literal_target_scope=target_scope,domain=domain,
            target_source_available_in_registry=False,target_witness_complete=False,
            disposition='QUARANTINE_EXACT_SOURCE_SCOPE_TARGET_NOT_IN_CORPUS',
            review_kind='root_self_review_literal_source',authoring_authorized=False,
            limits='Source-relative declaration only; no claim to verify external target text or current validity'))

    scope=next(s for s in scopes if s['instrument_id']=='TT-47-2024-BGTVT' and s['outer_article']=='35')
    specs=[('TT-16-2021-BGTVT','entire instrument'),('TT-02-2023-BGTVT','entire instrument'),
           ('TT-08-2023-BGTVT','entire instrument'),('TT-30-2024-BGTVT','entire instrument'),
           ('TT-85-2014-BGTVT','entire instrument'),('TT-42-2018-BGTVT','Điều 2'),
           ('TT-26-2020-BGTVT','Điều 2; Điều 3; Điều 5; khoản 1, khoản 3, khoản 4 Điều 7'),
           ('TT-16-2022-BGTVT','Điều 7'),('TT-43-2023-BGTVT','entire instrument')]
    for (label,start,end,quote),(target,locator) in zip(lettered_items(scope['exact_source_scope'],list('abcdđ eghi'.replace(' ',''))),specs):
        symbol=target.split('-')[1].lstrip('0')+'/'+target.split('-')[2]
        if not re.search(r'\b0?'+re.escape(symbol)+r'/TT-',quote):raise ValueError('external_target_not_literal:'+target)
        add(scope,start,end,quote,target,'replace',locator,'road_inspection')

    scope=next(s for s in scopes if s['instrument_id']=='ND-241-2026' and s['outer_article']=='26')
    item=numbered_items(scope['exact_source_scope'],2)[1]
    add(scope,*item[1:],'ND-140-2025','repeal','khoản 2; khoản 3; khoản 4; khoản 5; khoản 6; khoản 7 Điều 23','road_administration')

    # Outer scopes are pinned even for unrelated railway/waterway amendments.
    # They cannot be silently treated as road-law facts or as resolved targets.
    targets={1:('TT-34-2018-BCA','railway'),2:('TT-64-2020-BCA','waterway'),
             3:('TT-36-2023-BCA','waterway'),4:('TT-26-2024-BCA','mixed_accident_database'),
             5:('TT-63-2024-BCA','railway'),7:('TT-66-2024-BCA','police_internal_driving'),
             8:('TT-67-2024-BCA','police_technical_equipment'),9:('TT-69-2024-BCA','traffic_direction'),
             10:('TT-72-2024-BCA','road_accident_investigation'),13:('TT-02-2024-BCA','security_documents')}
    for article,(target,domain) in targets.items():
        scope=next(s for s in scopes if s['instrument_id']=='TT-13-2025-BCA' and s['outer_article']==str(article))
        symbol=target.split('-')[1]+'/'+target.split('-')[2]+'/TT-BCA'
        if symbol not in scope['exact_source_scope'][:900]:raise ValueError('external_target_not_heading:'+target)
        add(scope,0,len(scope['exact_source_scope']),scope['exact_source_scope'],target,'amend_multiple',
            'entire supplied source amendment article; target subeffects not yet certified',domain)
    summary=dict(gate='EXTERNAL_SOURCE_SCOPES_LOCALIZED_TARGETS_QUARANTINED',relations=len(rows),
                 unique_external_targets=len({r['target_instrument'] for r in rows}),
                 source_span_errors=0,authoring_authorized=0,train_admissions=0,
                 declaration_pairs_closed=0)
    write_stage(ROOT/'reports/missing12-external-relation-scopes-v1',
                {'external-relation-scopes.jsonl':rows,'summary.json':summary},
                schema='missing12-external-relation-scopes-v1',inputs=[parent/'manifest.json',reg_file,Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
