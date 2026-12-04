"""Root's actual first12 mined-pair judgments; not an automatic judge."""
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.train432_normalize_metadata import digest

JUDGMENTS=[
 ('PASS_ZERO_FACT',[],'Drainage easement and compensation do not establish purposes of an intelligent traffic information system.'),
 ('PASS_ZERO_FACT',[],'A1 disability-training form choice does not identify the Government authority to detail other training forms.'),
 ('PASS_ZERO_FACT',[],'Administrative-centre bus-station construction says nothing about combining facilities with commercial services.'),
 ('PASS_ZERO_FACT',[],'International cooperation principles do not identify the Ministry of Public Security as lead actor.'),
 ('PASS_ZERO_FACT',[],'Regional network connectivity to parking facilities does not list locations where parking must fit parking demand.'),
 ('PASS_ZERO_FACT',[],'Vehicle inspection land area per additional line does not establish non-obstruction when motorcycle emissions area is shared with repairs.'),
 ('PASS_ZERO_FACT',[],'Freight operator lawful vehicle ownership/lease conditions do not impose packing or handover duties on the customer.'),
 ('HOLD',[],'Same expressway information recipients occur for a different maintenance actor. Potential subfact overlap; do not certify a zero-fact negative without actor-level entailment adjudication.'),
 ('PASS_ZERO_FACT',[],'Internal automobile freight driver checking duties do not establish the requested motorcycle cargo visibility, lights or plate requirements.'),
 ('PASS_ZERO_FACT',[],'Driving-licence renewal application procedure does not establish foreign persons/organizations assistance in emergency patrol.'),
 ('PASS_ZERO_FACT',[],'Exclusion of lifting/pressure-device inspection from vehicle inspection prices does not establish the same-day reinspection 50-percent cap.'),
 ('PASS_ZERO_FACT',[],'Alcohol/drug testing is a different investigation action and does not identify the vehicles or drivers to trace.'),
]


def main():
    source=ROOT/'reports/train432-pretrain-v2/03-negative-mining/primary-review.jsonl'
    jobs=load_jsonl(source)[:12];receipts=[]
    if len(jobs)!=len(JUDGMENTS):raise ValueError('pilot_count_changed')
    for job,(verdict,indices,reason) in zip(jobs,JUDGMENTS):
        receipts.append({'review_id':job['review_id'],'job_sha256':digest(job),'query_id':job['query_id'],
            'query_record_sha256':job['query_record_sha256'],'candidate_sha256':job['candidate_sha256'],
            'reviewer':'Codex/root','verdict':verdict,'supported_fact_indices':indices,
            'reason':reason,'review_basis':'Read actual query, all required facts, candidate passage; bounded TRAIN-only runtime retrieval.',
            'production_hardness_certified':False})
    write_stage(ROOT/'reports/train432-pretrain-v2/03-negative-mined-pilot-review',
        {'receipts.jsonl':receipts,'summary.json':{'actual_pairs_read':12,'pass_zero_fact':11,'hold':1,
            'new_train_admissions':0,'provider_calls':0}},schema='train432-mined-pilot-root-review-v1',
        inputs=[source,Path(__file__)],passed=False)


if __name__=='__main__':main()
