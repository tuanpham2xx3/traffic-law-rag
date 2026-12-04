"""Bind circular target articles to exact source editions, preserving holds."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def main():
    parent = ROOT/'reports/missing12-circular-relation-review-v1'
    tt65 = ROOT/'reports/missing12-source-corrections-v1/TT-65-2024-BCA'
    tt105 = ROOT/'reports/missing12-tt105-scopes-v2'
    for stage in (tt65,tt105):
        errors = _verify_stage_manifest(stage)
        if errors:
            raise ValueError(errors)
    units = load_jsonl(ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units/answer-units.jsonl')
    replacements = load_jsonl(tt65/'answer-units.jsonl')
    replacements += [u for u in load_jsonl(ROOT/'reports/missing12-relation-scopes-v1/root-bound-answer-units.jsonl') if u['instrument_id']=='TT-13-2025-BCA']
    replaced = {u['instrument_id'] for u in replacements}
    units = [u for u in units if u['instrument_id'] not in replaced] + replacements
    scopes = {r['outer_article']:r for r in load_jsonl(tt105/'source-scopes.jsonl')}
    receipts=[]; pins=set(); revised_reviews=[]
    for original in load_jsonl(parent/'source-target-scope-receipts.jsonl'):
        row=dict(original)
        if row['source_instrument']=='TT-105-2026-BCA':
            fresh=scopes[row['outer_article']]
            row.update({k:fresh[k] for k in ('source_id','source_md','source_sha256','source_char_start','source_char_end','source_quote_sha256','exact_source_scope')})
            row['source_scope_id']=fresh['scope_id']
            row['review_rebinding']='root_self_review_exact_scope_after_heading_only_correction'
        source=Path(row['source_md'])
        if not source.is_absolute(): source=ROOT/'data/laws/unified37/v1'/source
        pins.add(source); text=source.read_bytes().decode('utf-8-sig')
        quote=text[row['source_char_start']:row['source_char_end']]
        if sha_bytes(source.read_bytes())!=row['source_sha256'] or sha_bytes(quote.encode())!=row['source_quote_sha256']:
            raise ValueError('source_scope_binding_failed')
        revised_reviews.append(row)
        for target in row['targets']:
            for article in target['conservative_target_articles']:
                family=target['target_instrument']+'::dieu_'+article
                group=[u for u in units if u['family']==family]
                if not group or len({u['source_id'] for u in group})!=1:
                    raise ValueError('target_family_ambiguous:'+family)
                path=Path(group[0]['source_md'])
                if not path.is_absolute(): path=ROOT/'data/laws/unified37/v1'/path
                pins.add(path); data=path.read_bytes(); text=data.decode('utf-8-sig')
                if any(sha_bytes(data)!=u['source_sha256'] or text[u['char_start']:u['char_end']]!=u['raw_quote'] for u in group):
                    raise ValueError('target_source_span_failed:'+family)
                start=min(u['char_start'] for u in group); end=max(u['char_end'] for u in group)
                receipts.append(dict(source_scope_id=row['source_scope_id'], target_family=family,
                    target_source_id=group[0]['source_id'], target_source_md=str(path),
                    target_source_sha256=sha_bytes(data), target_char_start=start,target_char_end=end,
                    exact_target_article_scope=text[start:end], target_quote_sha256=sha_bytes(text[start:end].encode()),
                    target_unit_ids=[u['unit_id'] for u in group],
                    protected_target=target['target_instrument']=='TT-73-2024-BCA',
                    status='EXACT_ARTICLE_WITNESS_ONLY', clause_point_alignment_certified=False,
                    appendix_alignment_certified=False, authoring_authorized=False))
    summary=dict(gate='CIRCULAR_ARTICLE_WITNESSES_BOUND_SUBEFFECTS_PENDING',
        source_review_scopes=len(revised_reviews),target_witnesses=len(receipts),
        unique_target_families=len({r['target_family'] for r in receipts}),
        protected_witnesses=sum(r['protected_target'] for r in receipts),
        source_span_errors=0,authoring_authorized=0,train_admissions=0,
        limits=['Appendix/form effects remain unresolved','Full clause/point alignment not certified',
                'Article5 TT105 is new form issuance, separately quarantined'])
    write_stage(ROOT/'reports/missing12-circular-target-witnesses-v1',
        {'source-scope-rebindings.jsonl':revised_reviews,'target-article-witnesses.jsonl':receipts,'summary.json':summary},
        schema='missing12-circular-target-witnesses-v1',inputs=[parent/'source-target-scope-receipts.jsonl',
            tt65/'manifest.json',tt105/'manifest.json',Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
