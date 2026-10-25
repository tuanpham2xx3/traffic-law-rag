import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.data import recheck_baseline_hard as stage


class LegacyHardReviewTests(unittest.TestCase):
    def test_score_vector_is_used_for_each_of_three_queries(self):
        sources=[{'source_id':str(i),'runtime_passage':'Nội dung nguồn khác '+str(i),
                  'split':'train','status':'structural_pending_semantic','source_group':str(i),'doc_id':'doc'} for i in range(4)]
        positives=[{'id':'s500_'+i,'query':'Hỏi quy định thủ tục xe '+i,'required_facts':[{'fact':'Nghĩa vụ','quote':'Nghĩa vụ'}],
                    'positive_chunk_id':'positive'+i,'passage':'Nghĩa vụ','source_group':'positive'} for i in ('0022','0265','0466')]
        def request(prompt,*args):
            packets=json.loads(prompt[len(stage.PROMPT_HARD):])
            return {'ok':True,'response':{'verdicts':[{'id':p['id'],'support':'none','supported_fact_indices':[],
                'uncertain':False,'needs_external_context':False,'reason':'Different scope','confusable':False,
                'confusion_reason':'Unrelated rule'} for p in packets]}},{'raw':'mock-api-not-written'}
        with tempfile.TemporaryDirectory() as d,patch.object(stage.campaign,'ROOT',Path(d)),patch.object(stage,'readlines',side_effect=lambda p:positives if p.name=='frozen-draft.jsonl' else sources),patch.object(stage.campaign,'request',side_effect=request):
            report=stage.run()
            self.assertEqual(report['queries'],3)
            self.assertEqual(len(report['pairs']),9)
            self.assertEqual(report['labels_promoted_to_final_edition'],0)
