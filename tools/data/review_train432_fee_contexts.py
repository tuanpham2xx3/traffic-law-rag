"""Root's finite independent review of nine TT155 context repairs read in full."""
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.train432_normalize_metadata import digest

REASONS={
90:'RegionII explicitly references regionI; adding the exact Hanoi/HoChiMinh rule and special-zone exception resolves the boundary without changing it.',
93:'The grouped-service definition identifies exchange/reissuance; the exact lead-in prevents mistaking this item for first registration.',
94:'The residual registered-vehicle service excludes both exact points a and b; both exclusions are carried, not inferred.',
102:'The car row excludes I2 passenger cars and I3 separate trailers. Both exclusion rows, region columns and currency-per-vehicle units are bound.',
103:'The <=9-seat passenger-car including pickup row maps regionI to14million andII to140thousand; header, regions and units make columns unambiguous.',
104:'The separately registered trailer/semitrailer row maps140thousand/105thousand to regionsI/II respectively.',
105:'Motorcycle value<=15million row maps700thousand/105thousand to regionsI/II, preserving inclusive upper threshold.',
106:'Motorcycle value>15million and<=40million maps1.4million/105thousand, preserving both boundary polarities.',
107:'Motorcycle value>40million maps2.8million/105thousand; regiondefinitions and header keep the two amounts distinct.'}


def main():
    p=ROOT/'reports/train432-pretrain-v3/eval-source-context-repairs/context-proposals.jsonl'
    proposals=[r for r in load_jsonl(p) if 'TT-155' in r['source_md']];receipts=[]
    for r in proposals:
        if r['packet_index'] not in REASONS:raise ValueError('unexpected_fee_context')
        for w in r['source_witnesses_to_add']:
            path=ROOT/w['resolved_source_path'];raw=path.read_bytes();text=raw.decode('utf-8-sig')
            if sha_bytes(raw)!=w['source_sha256'] or text[w['char_start']:w['char_end']]!=w['raw_quote']:
                raise ValueError('source_context_changed')
            if sha_bytes(w['raw_quote'].encode('utf8'))!=w['quote_sha256']:raise ValueError('quote_hash_changed')
        receipts.append({'scope_id':r['scope_id'],'original_scope_digest':r['original_scope_digest'],
            'proposal_digest':digest(r),'reviewer':'Codex/root','decision':'PASS_CONTEXT_REPAIR_ONLY',
            'reason':REASONS[r['packet_index']],'train_overlap_decisions_unchanged':True,
            'evaluation_authorized':False})
    if len(receipts)!=9:raise ValueError('expected9feecontexts')
    write_stage(ROOT/'reports/train432-pretrain-v3/eval-fee-context-review',
        {'reviews.jsonl':receipts,'summary.json':{'reviewed':9,'pass_context':9,'evaluation_authorized':False}},
        schema='train432-fee-context-independent-review-v1',inputs=[p,Path(__file__)],passed=True)


if __name__=='__main__':main()
