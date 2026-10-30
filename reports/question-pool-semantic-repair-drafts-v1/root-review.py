"""Root's independent review of ten source-verified repairs, not TRAIN admission."""
import json,re
from pathlib import Path
from tools.data.question_pool_campaign import rows,sha,digest
root=Path(__file__).parent
drafts=rows(root/'repair-drafts.jsonl')
specific={
 's500_0010':'Named SởGTVT now visible in verified Article24; clause3b supplies both technical-condition and metrology checks.',
 's500_0017':'Verified Article22 names CụcĐK; clause2 explicitly shares motor-vehicle and specialized-vehicle registration databases.',
 's500_0116':'Verified Article24 supplies SởGTVT; clause3a states decree/regulation bases and conditional conformity certification.',
 's500_0172':'Article22 supplies CụcĐK; visible recipients are functional agencies and stated purpose is coordinated management.',
 's500_0257':'Same source scope, with both recipients and coordination purpose directly present; preserved as a variant pending dedup.',
 's500_0297':'Article24 subject plus clause3b supports both regulatory conditions and emissions-meter calibration/inspection results.',
 's500_0342':'Two required facts answer separate bases and conformity-result limbs under the verified Article24 actor.',
 's500_0423':'Verified Article24 and clause3b support condition review and using metrology inspection/calibration results.',
 's500_0436':'Verified Article24 actor plus clause3a supports conditional use of conformity-assessment certification.',
 's500_0472':'Five revised facts exhaust pointd requirements: compact arrangement, secure restraint, no danger, no view obstruction and no obscured lights/plate; parent clause supplies vehicle categories.'}
reviews=[]
for d in drafts:
    s=d['source_revision'];path=Path(s['source_file'])
    assert sha(path)==s['source_file_sha256']
    text=path.read_text(encoding='utf-8')
    for span in s['source_spans']:
        assert text[span['start']:span['end']]==span['text']
        if span['role']=='verified_parent_article':
            following=re.search(r'^##\s+Điều\s+\d+',text[span['end']:],re.M)
            end=span['end']+following.start() if following else len(text)
            assert all(span['end']<=b['start']<b['end']<=end for b in s['source_spans'] if b['role']=='canonical_body_segment')
    assert d['query_complete'] is True and d['pair_tokens']<=384
    assert all(f['quote'] in d['positive_visible'] for f in d['required_facts'])
    reviews.append({'id':d['id'],'draft_sha256':d['draft_sha256'],'fact_revision_sha256':d['fact_revision_sha256'],
        'source_assembly_revision_sha256':d['source_assembly_revision_sha256'],'reviewer':'Codex /root',
        'positive_pass':True,'reason':specific[d['id']],'negative_rejudge_required':True,'train_admitted':False})
out=root/'root-independent-review.json';assert not out.exists()
out.write_text(json.dumps({'reviews':reviews,'draft_file_sha256':sha(root/'repair-drafts.jsonl'),
 'review_count':10,'source_span_verification':True,'semantic_positive_repairs_passed':True,
 'train_admitted':0,'new_census_revision_required':True},ensure_ascii=False,indent=2),encoding='utf-8')
print('10/10 source spans and independently reviewed repaired positives pass')
