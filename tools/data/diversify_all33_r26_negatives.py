"""Create balanced-use negative proposals for independent semantic review."""
import json
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage


def main():
    parent=ROOT/'reports/all33-r26-next50-label-proposal-v1'
    questions=load_jsonl(parent/'questions.jsonl')
    tokenizer=ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'
    tok=Tokenizer.from_file(str(tokenizer));tok.no_truncation();tok.no_padding()
    usage=Counter();negatives=[]
    for q in questions:
        used_components=set()
        for _ in range(2):
            eligible=[n for n in questions if n['instrument_id']!=q['instrument_id']
                      and n['component_id']!=q['component_id'] and n['component_id'] not in used_components
                      and len(tok.encode(q['query'],n['positive_passage']).ids)<=384]
            n=min(eligible,key=lambda n:(usage[n['unit_id']],n['id']))
            usage[n['unit_id']]+=1;used_components.add(n['component_id'])
            negatives.append({'query_id':q['id'],'candidate_unit_id':n['unit_id'],'candidate_component_id':n['component_id'],
                'candidate_source_id':n['source_id'],'candidate_source_sha256':n['source_sha256'],
                'candidate_family':n['canonical_family'],'candidate_passage':n['positive_passage'],
                'proposed_label':'negative','mining_kind':'balanced_use_cross_document_proposal',
                'reviewed':False,'train_admitted':False})
    summary={'gate':'HOLD_INDEPENDENT_LABEL_REVIEW','questions':50,'negative_proposals':len(negatives),
             'unique_negative_units':len(usage),'max_candidate_reuse':max(usage.values()),'train_admissions':0}
    write_stage(ROOT/'reports/all33-r26-next50-label-proposal-v2',{'questions.jsonl':questions,
                'negative-proposals.jsonl':negatives,'summary.json':summary},schema='all33-r26-diversified-label-proposals-v2',
                inputs=[parent/'manifest.json',tokenizer,Path(__file__)],passed=False)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
