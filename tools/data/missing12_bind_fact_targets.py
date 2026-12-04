"""Bind quoted targets or explicitly justified insertion/replacement parents."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data.all33_component_closure import provision_locator_witnesses


def main():
    bundle=ROOT/'reports/missing12-source-revision-bundle-v2'
    locator_stage=ROOT/'reports/missing12-fact-locators-v1'
    for stage in (bundle,locator_stage):
        errors=_verify_stage_manifest(stage)
        if errors:raise ValueError(errors)
    units=load_jsonl(bundle/'answer-units.jsonl');by_id={u['unit_id']:u for u in units}
    rows=[];pins=set()
    for r in load_jsonl(locator_stage/'fact-locators.jsonl'):
        target=r['quoted_target']
        if target is None:continue
        doc=target['instrument_id'];article=target['article']
        locator=('điểm '+target['point']+' ' if target.get('point') else '')
        locator+=('khoản '+target['clause']+' ' if target.get('clause') else '')+'Điều '+article
        witnesses=provision_locator_witnesses(doc,[locator],units)
        basis='EXISTING_EXACT_TARGET_PROVISION'
        if not witnesses and r.get('new_provision_parent'):
            parent=r['new_provision_parent'];witnesses=provision_locator_witnesses(parent['instrument_id'],['Điều '+parent['article']],units)
            basis='NEW_PROVISION_EXISTING_INSERTION_PARENT'
        if not witnesses and r['source_container']['instrument_id']=='TT-105-2026-BCA':
            # Only explicit whole-article replacement leads justify this fallback.
            lead=r['amendment_lead_witness']['exact_quote']
            if 'Sửa đổi, bổ sung Điều '+article in lead:
                witnesses=provision_locator_witnesses(doc,['Điều '+article],units)
                basis='EXPLICIT_WHOLE_ARTICLE_REPLACEMENT_PARENT'
        for w in witnesses:
            for uid in w['unit_ids']:
                u=by_id[uid];path=Path(u['source_md'])
                if not path.is_absolute():path=ROOT/'data/laws/unified37/v1'/path
                pins.add(path);data=path.read_bytes()
                if sha_bytes(data)!=u['source_sha256'] or data.decode('utf-8-sig')[u['char_start']:u['char_end']]!=u['raw_quote']:
                    raise ValueError('target_source_witness_changed')
        rows.append(dict(fact_review_id=r['fact_review_id'],source_unit_id=r['unit_id'],quoted_target=target,
            requested_locator=locator,binding_basis=basis if witnesses else 'UNRESOLVED',target_witnesses=witnesses,
            target_old_quote_absence_expected=basis in ('NEW_PROVISION_EXISTING_INSERTION_PARENT','EXPLICIT_WHOLE_ARTICLE_REPLACEMENT_PARENT'),
            source_and_target_same_claim_certified=False,authoring_authorized=False,
            disposition='EXACT_TARGET_OR_PARENT_BOUND' if witnesses else 'HOLD_TARGET_BINDING'))
    summary=dict(gate='FACT_TARGET_BINDINGS_NOT_COMPONENT_CLOSURE',amendment_foci=len(rows),
        bound=sum(bool(r['target_witnesses']) for r in rows),
        held=[r['fact_review_id'] for r in rows if not r['target_witnesses']],
        insertion_or_replacement_parent_bindings=sum(r['target_old_quote_absence_expected'] for r in rows),
        authoring_authorized=0,train_admissions=0)
    write_stage(ROOT/'reports/missing12-fact-targets-v1',{'fact-target-bindings.jsonl':rows,'summary.json':summary},
        schema='missing12-exact-fact-target-and-parent-binding-v1',
        inputs=[bundle/'manifest.json',locator_stage/'manifest.json',Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
