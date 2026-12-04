"""Bind every reviewed target article to exact pinned source-edition bytes."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,normalized,write_stage


def main():
    parent=ROOT/'reports/missing12-decree-relation-review-v1'
    review=load_jsonl(parent/'article-scope-reviews.jsonl')
    units=load_jsonl(ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units/answer-units.jsonl')
    source_root=ROOT/'data/laws/unified37/v1';cache={};receipts=[];pins=set()
    for row in review:
        for family in row['target_families']:
            group=[u for u in units if u['family']==family]
            sources={u['source_id'] for u in group}
            if len(sources)!=1:raise ValueError('target_family_not_single_source:'+family)
            md={u['source_md'] for u in group};hashes={u['source_sha256'] for u in group}
            if len(md)!=1 or len(hashes)!=1:raise ValueError('target_edition_ambiguous:'+family)
            path=source_root/next(iter(md));pins.add(path)
            if path not in cache:
                data=path.read_bytes();cache[path]=(sha_bytes(data),data.decode('utf-8-sig'))
            sha,text=cache[path]
            if sha!=next(iter(hashes)):raise ValueError('target_source_changed:'+family)
            start=min(u['char_start'] for u in group);end=max(u['char_end'] for u in group);quote=text[start:end]
            if any(text[u['char_start']:u['char_end']]!=u['raw_quote'] for u in group):raise ValueError('target_unit_offset_mismatch:'+family)
            title=next((u['heading_context'] for u in group if u['heading_context']),None)
            if not title or normalized(title) not in normalized(quote):raise ValueError('target_heading_not_in_scope:'+family)
            receipts.append({'source_scope_id':row['scope_id'],'target_family':family,'target_source_id':next(iter(sources)),
                             'target_source_md':next(iter(md)),'target_source_sha256':sha,
                             'target_char_start':start,'target_char_end':end,'target_raw_quote_sha256':sha_bytes(quote.encode()),
                             'exact_target_article_scope':quote,'target_heading':title,
                             'target_unit_ids':[u['unit_id'] for u in group],'target_physical_pages':sorted({p for u in group for p in u['physical_pages']}),
                             'status':'PASS_EXACT_TARGET_ARTICLE_WITNESS','clause_point_effects_certified':False,
                             'appendix_effects_certified':False,'authoring_authorized':False})
    summary={'gate':'EXACT_TARGET_ARTICLE_WITNESSES_BOUND_SUBEFFECTS_PENDING','witness_rows':len(receipts),
             'unique_target_families':len({r['target_family'] for r in receipts}),
             'source_editions':len(pins),'source_offset_hash_errors':0,'authoring_authorized':0,'train_admissions':0}
    write_stage(ROOT/'reports/missing12-decree-target-witnesses-v1',{'target-article-witnesses.jsonl':receipts,'summary.json':summary},
                schema='missing12-exact-target-article-witnesses-v1',inputs=[parent/'manifest.json',Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
