"""Exact reviewed amendment item scopes; unsupported targets remain unresolved."""
import json
import re
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_component_closure import provision_locator_witnesses


def numbered_items(text,count):
    matches=list(re.finditer(r'^(\d+)\.\s+[^\r\n]*',text,re.M))
    if [m.group(1) for m in matches]!=[str(i) for i in range(1,count+1)]:
        raise ValueError('ambiguous_numbered_effect_items')
    return [(m.group(1),m.start(),matches[i+1].start() if i+1<len(matches) else len(text),
             text[m.start():matches[i+1].start() if i+1<len(matches) else len(text)])
            for i,m in enumerate(matches)]


ND238_ITEMS=[
 ('insert_phrase',['điểm h khoản 3 Điều 6']),
 ('insert_phrase',['điểm a khoản 2 Điều 6','điểm g khoản 5 Điều 6','điểm e khoản 1 Điều 7','điểm h khoản 6 Điều 8']),
 ('insert_phrase',['điểm i khoản 5 Điều 6','điểm b khoản 6 Điều 7','điểm d khoản 6 Điều 8']),
 ('insert_phrase',['điểm c khoản 7 Điều 6','điểm b khoản 6 Điều 8']),
 ('insert_phrase',['điểm a khoản 6 Điều 14']),
 ('insert_phrase',['điểm d khoản 6 Điều 20','điểm b khoản 5 Điều 21']),
 ('insert_phrase',['khoản 11 Điều 26']),
 ('insert_phrase',['điểm h khoản 3 Điều 47']),
 ('insert_phrase',['khoản 1 Điều 53']),
 ('replace_phrase',['điểm p khoản 5 Điều 6']),
 ('replace_phrase',[
  'điểm q khoản 3 Điều 3','điểm r khoản 3 Điều 3','điểm d khoản 3 Điều 13','điểm b khoản 4 Điều 13',
  'điểm c khoản 3 Điều 18',
  *[f'điểm {p} khoản {k} Điều 21' for k,ps in [(2,'ad'),(5,'ad'),(6,'ab'),(7,'ab'),(8,'ab')] for p in ps],
  'điểm a khoản 1 Điều 26','khoản 3 Điều 26','khoản 5 Điều 26',
  'điểm b khoản 1 Điều 32','điểm d khoản 11 Điều 32','điểm h khoản 14 Điều 32',
  'điểm c khoản 18 Điều 32','điểm d khoản 18 Điều 32','điểm đ khoản 19 Điều 32','điểm g khoản 19 Điều 32',
  'khoản 20 Điều 32','điểm a khoản 4 Điều 40','khoản 3 Điều 48']),
 ('remove_phrase',['điểm b khoản 7 Điều 32','điểm d khoản 7 Điều 32','điểm đ khoản 18 Điều 32']),
 ('remove_phrase',['điểm c khoản 5 Điều 47']),
 ('remove_phrase',['điểm a khoản 1 Điều 48']),
 ('remove_phrase',['khoản 2 Điều 53']),
 ('remove_phrase',['Điều 55']),
 ('repeal',['điểm d khoản 17 Điều 32','điểm đ khoản 17 Điều 32','điểm e khoản 17 Điều 32','điểm g khoản 17 Điều 32']),
]

ND241_ITEMS=[
 ('replace_phrase',[
  'khoản 1 Điều 6','khoản 3 Điều 6','khoản 1 Điều 9','điểm a khoản 1 Điều 20','khoản 3 Điều 20',
  'điểm a khoản 2 Điều 26','khoản 3 Điều 28','khoản 6 Điều 58',
  *[f'khoản {k} Điều 60' for k in range(1,6)],'điểm c khoản 1 Điều 61','khoản 2 Điều 62',
  'điểm a khoản 5 Điều 69','điểm c khoản 5 Điều 69','điểm đ khoản 5 Điều 69']),
 ('replace_phrase',['khoản 1 Điều 60','khoản 2 Điều 60']),
 ('replace_phrase',['khoản 6 Điều 20','khoản 5 Điều 60']),
 ('replace_and_add_forms',['Phụ lục I','Phụ lục II','Phụ lục III','Phụ lục IV','Phụ lục V','Phụ lục VI','Phụ lục X']),
 ('repeal',['điểm d khoản 1 Điều 17'])]


def main():
    source_stage=ROOT/'reports/missing12-relation-scopes-v1'
    scopes=load_jsonl(source_stage/'source-scopes.jsonl')
    unit_file=ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units/answer-units.jsonl'
    units=load_jsonl(unit_file);rows=[];pins=set()
    for instrument,article,target,spec in [
        ('ND-238-2026','19','ND-168-2024',ND238_ITEMS),
        ('ND-241-2026','25','ND-165-2024',ND241_ITEMS)]:
        scope=next(r for r in scopes if r['instrument_id']==instrument and r['outer_article']==article)
        source=ROOT/'data/laws/unified37/v1'/scope['source_md']; pins.add(source)
        text=source.read_bytes().decode('utf-8-sig')
        if sha_bytes(source.read_bytes())!=scope['source_sha256']:raise ValueError('source_changed')
        for (item,lo,hi,quote),(operation,locators) in zip(numbered_items(scope['exact_source_scope'],len(spec)),spec):
            start=scope['source_char_start']+lo;end=scope['source_char_start']+hi
            if text[start:end]!=quote:raise ValueError('item_span_mismatch')
            witnesses=[];missing=[]
            for locator in locators:
                found=provision_locator_witnesses(target,[locator],units)
                if found:witnesses.extend(found)
                else:missing.append(locator)
            for witness in witnesses:
                for u in units:
                    if u['unit_id'] in witness['unit_ids']:
                        path=ROOT/'data/laws/unified37/v1'/u['source_md'];pins.add(path)
                        raw=path.read_bytes()
                        if sha_bytes(raw)!=u['source_sha256'] or raw.decode('utf-8-sig')[u['char_start']:u['char_end']]!=u['raw_quote']:
                            raise ValueError('target_source_binding_failed')
            rows.append(dict(effect_id=scope['scope_id']+'::item_'+item,source_instrument=instrument,
                source_md=scope['source_md'],source_sha256=scope['source_sha256'],source_char_start=start,
                source_char_end=end,exact_source_quote=quote,source_quote_sha256=sha_bytes(quote.encode()),
                target_instrument=target,operation=operation,reviewed_target_locators=locators,
                target_locator_witnesses=witnesses,unresolved_target_locators=missing,
                review_kind='root_self_review_of_literal_supplied_item',
                clause_point_bindings_complete=not missing,
                appendix_form_subeffects_complete=False if operation=='replace_and_add_forms' else None,
                full_declaration_complete=False,authoring_authorized=False))
    summary=dict(gate='ITEM_SCOPES_REVIEWED_NO_AUTHORING',effect_items=len(rows),
        target_locators=sum(len(r['reviewed_target_locators']) for r in rows),
        bound_locators=sum(len(r['target_locator_witnesses']) for r in rows),
        unresolved_locators=sum(len(r['unresolved_target_locators']) for r in rows),
        source_span_errors=0,authoring_authorized=0,train_admissions=0,
        limits=['Literal source-relative effects; no current-law certification',
                'Appendix identities do not certify form rows or blank-form facts',
                'Only the two explicitly reviewed mixed amendment articles are covered'])
    write_stage(ROOT/'reports/missing12-mixed-effect-items-v1',{'effect-items.jsonl':rows,'summary.json':summary},
        schema='missing12-exact-mixed-effect-items-v1',inputs=[source_stage/'manifest.json',unit_file,Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
