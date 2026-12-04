"""Separate amendment containers from the provisions quoted inside them."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data.missing12_relation_scopes import root_headings


# focus number -> source amendment item/point, quoted target, exact lead-in.
MAP={
 33:(None,None,('TT-65-2024-BCA','7','5',None),'Điều 2. Sửa đổi, bổ sung Điều 7'),
 34:(None,None,('TT-65-2024-BCA','7','7',None),'Điều 2. Sửa đổi, bổ sung Điều 7'),
 35:(None,None,('TT-65-2024-BCA','7','8',None),'Điều 2. Sửa đổi, bổ sung Điều 7'),
 37:('1',None,('TT-79-2024-BCA','3','8',None),'1. Sửa đổi, bổ sung khoản 8 Điều 3 như sau:'),
 38:('2',None,('TT-79-2024-BCA','3','9',None),'2. Sửa đổi, bổ sung khoản 9 Điều 3 như sau:'),
 39:('4',None,('TT-79-2024-BCA','4','4','a'),'4. Sửa đổi, bổ sung khoản 4 Điều 4 như sau:'),
 40:('5',None,('TT-79-2024-BCA','4','5','a'),'5. Sửa đổi, bổ sung khoản 5 Điều 4 như sau:'),
 41:('1','a',('TT-79-2024-BCA','3','8',None),'a) Sửa đổi, bổ sung khoản 8 Điều 3 như sau:'),
 42:('1','b',('TT-79-2024-BCA','3','9',None),'b) Sửa đổi, bổ sung khoản 9 Điều 3 như sau:'),
 43:('2','b',('TT-79-2024-BCA','4','4',None),'b) Sửa đổi, bổ sung khoản 4 Điều 4 như sau:'),
 44:('1',None,('ND-168-2024','6','1a',None),'1. Bổ sung khoản 1a vào trước khoản 1 như sau:'),
 45:('1','a',('ND-168-2024','20','5','đ'),'a) Sửa đổi, bổ sung điểm đ như sau:'),
 46:('1','b',('ND-168-2024','20','5','g'),'b) Sửa đổi, bổ sung điểm g như sau:'),
 47:('1','c',('ND-168-2024','20','5','l'),'c) Sửa đổi, bổ sung điểm l, điểm m như sau:'),
 48:(None,None,('ND-165-2024','52a','2',None),'Điều 21. Bổ sung Điều 52a vào sau Điều 52'),
 49:(None,None,('ND-165-2024','52a','3',None),'Điều 21. Bổ sung Điều 52a vào sau Điều 52'),
 50:(None,None,('ND-165-2024','52a','4',None),'Điều 21. Bổ sung Điều 52a vào sau Điều 52'),
}


def main():
    bundle=ROOT/'reports/missing12-source-revision-bundle-v2'
    parent=ROOT/'reports/missing12-fact-novelty-review-v1'
    for stage in (bundle,parent):
        errors=_verify_stage_manifest(stage)
        if errors:raise ValueError(errors)
    units=load_jsonl(bundle/'answer-units.jsonl');uid={u['unit_id']:u for u in units}
    rows=[];pins=set()
    for number,fact in enumerate(load_jsonl(parent/'refined-fact-foci.jsonl'),1):
        u=uid[fact['unit_id']];path=Path(fact['source_md']);pins.add(path)
        data=path.read_bytes();text=data.decode('utf-8-sig')
        if sha_bytes(data)!=fact['source_sha256'] or text[fact['char_start']:fact['char_end']]!=fact['raw_quote']:
            raise ValueError('fact_source_changed')
        result=dict(fact_review_id=fact['fact_review_id'],unit_id=u['unit_id'],source_id=u['source_id'],
            source_sha256=u['source_sha256'],source_container=dict(instrument_id=u['instrument_id'],article=u['article']),
            quoted_target=None,locator_kind='ordinary_source_provision',review_kind='root_self_review',
            authoring_authorized=False)
        if number in MAP:
            item,point,target,lead=MAP[number]
            hs=root_headings(text,markdown_only=u['instrument_id']=='TT-13-2025-BCA')
            index=next(i for i,h in enumerate(hs) if h.group('number')==u['article'])
            lo=hs[index].start();hi=hs[index+1].start() if index+1<len(hs) else len(text)
            scope=text[lo:hi]
            if scope.count(lead)!=1:raise ValueError('lead_not_unique_in_outer_scope:'+fact['fact_review_id'])
            anchor=lo+scope.index(lead)
            if anchor>u['char_start']:raise ValueError('lead_after_claim')
            result.update(locator_kind='amendment_container_and_quoted_target',
                quoted_target=dict(instrument_id=target[0],article=target[1],clause=target[2],point=target[3]),
                amendment_lead_witness=dict(char_start=anchor,char_end=anchor+len(lead),exact_quote=lead,
                                           quote_sha256=sha_bytes(lead.encode())))
            result['source_container'].update(amendment_item=item,amendment_point=point)
            if number==44:result['new_provision_parent']=dict(instrument_id='ND-168-2024',article='6')
            if number>=48:result['new_provision_parent']=dict(instrument_id='ND-165-2024',article='52')
        else:
            result['source_container'].update(clause=u.get('clause'),point=u.get('point'))
        if u.get('point') and number not in MAP:
            parents=[r for r in units if r['source_id']==u['source_id'] and r.get('article')==u.get('article')
                     and r.get('clause')==u.get('clause') and r.get('point') is None and r['char_start']<u['char_start']]
            if not parents:raise ValueError('ordinary_point_missing_clause_parent')
            p=max(parents,key=lambda r:r['char_start'])
            result['parent_clause_witness']=dict(unit_id=p['unit_id'],char_start=p['char_start'],char_end=p['char_end'],
                                               exact_quote=p['raw_quote'],quote_sha256=p['quote_sha256'])
        rows.append(result)
    summary=dict(gate='SOURCE_CONTAINER_QUOTED_TARGET_LOCATORS_BOUND_NOT_SPLIT_AUTHORIZATION',
        fact_foci=len(rows),amendment_foci=len(MAP),ordinary_source_foci=len(rows)-len(MAP),
        source_lead_errors=0,authoring_authorized=0,train_admissions=0,
        limitations=['This separates source and quoted locators; target relation components still require closure',
                     'Newly added provisions use an existing parent, not a fabricated old target quote'])
    write_stage(ROOT/'reports/missing12-fact-locators-v1',{'fact-locators.jsonl':rows,'summary.json':summary},
        schema='missing12-source-container-and-quoted-target-locators-v1',
        inputs=[bundle/'manifest.json',parent/'manifest.json',Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
