"""Record the independent Codex semantic review of the fixed 12-question pilot."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

H = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
SOURCE = H/'source-relative-question-codex-v1/questions.jsonl'
OUTPUT = H/'source-relative-question-independent-review-v1'

# These are manual semantic judgments after reading each complete source passage,
# visible passage, query and atomic facts. This script only records/pins them.
REVIEWS = [
    ('PASS', 'Question explicitly asks according to the supplied amendment excerpt. The excerpt uses generic phương tiện and gives no vehicle subclass, so retaining generic wording avoids inventing vehicle scope. The requested copy/electronic copy of rental contract is exactly supported; no missing alternative or current-law claim.', ['Source-relative excerpt question only; vehicle subclass is not established by this runtime passage.']),
    ('PASS', 'Direct filing and incomplete dossier conditions are explicit. Same-working-day examination and written instructions to supplement/complete are both visible. Postal/online timing and complete-dossier handling are outside the asked branch.', []),
    ('PASS', 'The question names the motorcycle-testing training facility, asks data categories, retention duration and excluded case. Facts cover surveillance data, theory and in-yard practical results, three years and the exact Article5 clause2 exclusion. It does not infer the excluded case contents.', []),
    ('PASS', 'Question binds the date to the two database provisions specifically cited in Article18 clause2, not the whole decree. 01 July2027 is explicit. The abbreviated subject description remains identifiable through the exact cited clause and no current-validity conclusion is made.', []),
    ('PASS', 'Question explicitly excludes points b,c,d and asks the ordinary point-a commercial-vehicle rule. Repeated trips, no more than30 days each, and one year from issuance are all visible. It does not generalize across the omitted exceptions.', []),
    ('PASS', 'Query and fact preserve motor-vehicle-caused health/life damage,150 million VND, one person and one accident. It does not confuse property damage, total policy limit or payment entitlement.', []),
    ('PASS', 'Question asks the effective date stated by Article16 of this instrument. The fact exactly quotes01 July2026 and does not assert continuing current-law validity. The distribution/signature tail is irrelevant to the fact but should be excluded in a future passage-format revision.', ['Passage includes Nơi nhận/signature tail; no fact depends on it. Preserve current pinned bytes.']),
    ('PASS', 'The source-visible inherited heading establishes Sở Xây dựng. Query asks retention for the explicitly cross-referenced data at Article25 clause2 points a,b without inventing the data type. Minimum50 years is fully supported.', ['No claim about the unseen contents of Article25 points a,b.']),
    ('PASS', 'Query keeps open-bed unroofed truck, design cargo capacity at least5 tonnes and above-sideboard condition. Facts preserve secure lashing/blocking, maximum4.2m, and measurement from highest road-surface point. No lower-capacity branch is requested.', []),
    ('PASS', 'Question expressly limits itself to exception a at Article28 clause2. Fact preserves Ministry of Public Security reporting to Government for proposal and National Assembly decision extending application. It neither lists all exceptions nor asserts expiry happens unconditionally.', ['The phrase Điều này is preserved as the source writes it; no inferred correction.']),
    ('PASS', 'All three asked components are covered:100percent paid to central state budget, any interest on the related collection-account balance, and collection costs financed in the organization budget estimate under spending standards. It does not invent a deduction or retained percentage.', []),
    ('PASS', 'Question expressly restricts the enumeration to point a of Article38 clause2. All three cited decree symbols109/2009,30/2024 and80/2009 are visible and enumerated exactly. Commencement is tied to this decree effectiveness without inventing a calendar date or claiming the complete repeal list.', ['Source has apparent Kế/Từ OCR spelling; no relevant symbol/date/negation is changed by this review.']),
]


def run(root: Path) -> dict:
    source, output = root/SOURCE, root/OUTPUT
    if output.exists():
        raise FileExistsError(output)
    lines = source.read_bytes().splitlines()
    if len(lines) != 12:
        raise ValueError('pilot_row_count_changed')
    recorded = []
    for index, (raw, judgment) in enumerate(zip(lines, REVIEWS), 1):
        row = json.loads(raw)
        if row['case']['id'] != f'amendment-question-{index:03d}':
            raise ValueError('review_row_order_changed')
        facts = row['case']['required_facts']
        fact_bytes = json.dumps(facts,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
        if row['source_visible'] != row['packet']['source']['passage']:
            raise ValueError('source_visible_changed')
        for fact in facts:
            if fact['quote'] not in row['source_visible']:
                raise ValueError('review_quote_not_visible')
        verdict, reason, notes = judgment
        recorded.append({'id':row['case']['id'],'raw_row_sha256':hashlib.sha256(raw).hexdigest(),
                         'fact_sha256':hashlib.sha256(fact_bytes).hexdigest(),
                         'fact_hash_serialization':'utf8_json_ensure_ascii_false_sort_keys_compact',
                         'source_passage_sha256':hashlib.sha256(row['source_visible'].encode()).hexdigest(),
                         'reviewer':'Codex subagent','reviewer_agent':'/root/relation_gate_audit',
                         'review_method':'independent_manual_semantic_reading','verdict':verdict,
                         'reasons':[reason],'notes':notes,'source_relative_only':True,
                         'current_law_certified':False,'train_admitted':False})
    output.mkdir(parents=True)
    review_path=output/'reviews.jsonl'
    review_path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in recorded),encoding='utf-8')
    summary={'gate':'PASS_INDEPENDENT_SOURCE_RELATIVE_SEMANTIC_REVIEW','passed':True,
             'rows':12,'pass_count':12,'fail_count':0,'quarantined_ids':[],
             'source_relative_only':True,'current_law_certified':False,'train_admitted':False,
             'negative_labels_reviewed':0,'pair384_runtime_certified':False,
             'reviewer':'Codex subagent','reviewer_agent':'/root/relation_gate_audit'}
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    manifest={'schema':'independent-source-relative-review-v1','inputs':{str(SOURCE):sha(source),
              'tools/data/record_source_relative_independent_review.py':sha(Path(__file__))},
              'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    return summary


if __name__ == '__main__':
    print(json.dumps(run(Path(__file__).resolve().parents[2]),indent=2))
