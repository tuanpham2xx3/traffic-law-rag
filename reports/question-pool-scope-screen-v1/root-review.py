"""Persist root's independent contextual reading of all ten flagged packets."""
import json
from pathlib import Path
from tools.data.question_pool_campaign import rows, sha
base=Path('reports/question-pool-semantic-review-v1/packets-v2')
packets={r['id']:r for r in rows(base/'packets.jsonl')}
ids=['s500_0010','s500_0017','s500_0116','s500_0172','s500_0257','s500_0297','s500_0342','s500_0423','s500_0436','s500_0472']
reviews=[]
for identifier in ids:
    p=packets[identifier]
    generic=identifier=='s500_0472'
    reason=('The sole required fact names the topic rather than answering it. The visible quote actually requires compact arrangement, secure restraint, no danger, no obstruction of driver view and no obscuring lights or plate; those concrete facts must replace the generic fact in a new revision.' if generic else
            'Independently read query, every fact and full positive_visible: the question names a specific responsible authority, but the visible passage only contains its numbered duty without naming that authority. Query wording or unverified external heading cannot supply the missing subject. Preserve original text; require verified parent-context assembly or a revised bounded query.')
    reviews.append({'id':identifier,'packet_sha256':p['packet_sha256'],'fact_revision_sha256':p['fact_revision_sha256'],
        'reviewer':'Codex /root','positive_pass':False,'reason':reason,
        'classification':'generic_required_fact' if generic else 'subject_not_runtime_supported',
        'source_text_changed':False,'new_revision_required':True})
output=Path(__file__).parent/'root-independent-rejections.json'
assert not output.exists()
output.write_text(json.dumps({'reviews':reviews,'wave_locked':True,'semantic_stage_passed':False,
  'packet_file_sha256':sha(base/'packets.jsonl'),'rejected_count':10,
  'limitations':'Ten contextual rejections confirmed. Unflagged rows are not automatically approved; whole-wave rejudge remains required.'},ensure_ascii=False,indent=2),encoding='utf-8')
print('10 root contextual rejections recorded')
