import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.data import coverage_atoms as atoms
from tools.data.coverage_atoms import valid_indices,source_qualified,valid_review


class AtomQualificationTests(unittest.TestCase):
    def test_boolean_or_duplicate_indices_rejected(self):
        self.assertFalse(valid_indices([{'index':False}],1))
        self.assertFalse(valid_indices([{'index':0},{'index':0}],2))
        self.assertTrue(valid_indices([{'index':1},{'index':0}],2))

    def test_extractor_context_rejection_cannot_be_overridden(self):
        good={'source_complete':True,'needs_external_context':False}
        self.assertTrue(source_qualified(good,good))
        self.assertFalse(source_qualified(dict(good,needs_external_context=True),good))
        self.assertFalse(source_qualified(good,dict(good,source_complete=False)))

    def test_cached_string_false_or_unknown_coverage_rejected(self):
        row={'source_complete':True,'needs_external_context':False,'reason':'explicit','atoms':[{'index':0,'accepted':True,'coverage':'new','covered_by':[],'reason':'distinct rule'}]}
        self.assertTrue(valid_review(row,1,set()))
        row['atoms'][0]['accepted']='false'
        self.assertFalse(valid_review(row,1,set()))
        row['atoms'][0].update(accepted=True,coverage='covered',covered_by=['invented'])
        self.assertFalse(valid_review(row,1,set()))


class AtomArtifactAuditTests(unittest.TestCase):
    def fixture(self,root,source_complete=True,model=None):
        model=model or atoms.MODEL
        def write(name,value,jsonl=False):
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text((json.dumps(value,ensure_ascii=False)+'\n') if jsonl else json.dumps(value,ensure_ascii=False),encoding='utf-8')
        source={'source_id':'s','status':'structural_pending_semantic','legacy_structural_pool':True,
                'runtime_passage':'Thu 50%.','source_group':'g','doc_id':'d'}
        packet={'id':'s','full_passage':source['runtime_passage'],'visible_passage':source['runtime_passage'],
                'source_group':'g','doc_id':'d','existing_questions':[],'passage_truncated':False}
        fact={'fact':'Thu 50%.','quote':'Thu 50%.','intent':'Xác định mức thu','reason':'Mức thu rõ trong nguồn',
              'subject':'unknown','vehicle':'unknown','conditions':'unknown','exceptions':'unknown',
              'coverage':'new','covered_by':[],'topic':'fees','risk':'normal'}
        extraction={'id':'s','source_complete':source_complete,'needs_external_context':not source_complete,
                    'more_atoms_possible':False,'reason':'Nguồn đã kiểm','atoms':[fact]}
        def provenance(name,prefix,request_packet,response):
            prompt=prefix+json.dumps([request_packet],ensure_ascii=False)
            prompt_hash=hashlib.sha256(prompt.encode()).hexdigest()
            write('raw/'+name+'.json',{'ok':True,'model':model,'response':{'sources':[response]}})
            write('raw/'+name+'.request.json',{'model':model,'prompt':prompt,'prompt_sha256':prompt_hash})
            return {'raw':'raw/'+name+'.json','prompt_sha256':prompt_hash,'model_requested':model}
        ex={'packet':packet,'extraction':extraction,**provenance('extract',atoms.EXTRACT,packet,extraction)}
        verdict={'id':'s','source_complete':True,'needs_external_context':False,'reason':'Judge checked',
                 'atoms':[{'index':0,'accepted':True,'coverage':'new','covered_by':[],'reason':'Exact quote'}]}
        review={'verdict':verdict,'extraction_raw':ex['raw'],**provenance('judge',atoms.JUDGE,{'id':'s',**ex},verdict)}
        state={'extracts':{'s':ex},'reviews':{'s':review}}
        exported={**fact,'atom_id':'atom_'+atoms.digest(['s',fact['fact'],fact['quote']])[:16],
                  'source_id':'s','source_group':'g','doc_id':'d','qualified':source_complete,
                  'qualification_reason':'Exact quote','extract_provenance':{k:ex[k] for k in ('raw','prompt_sha256','model_requested')},
                  'judge_provenance':review}
        write('source-inventory.jsonl',source,True)
        write('atom-input.json',{'files':{},'jobs_sha256':atoms.digest([packet])})
        write('atom-prompts.json',{'extract_sha256':hashlib.sha256(atoms.EXTRACT.encode()).hexdigest(),
                                  'judge_sha256':hashlib.sha256(atoms.JUDGE.encode()).hexdigest()})
        write('atom-jobs.json',[packet]);write('atom-state.json',state)
        write('atoms.jsonl',exported,True);write('atom-source-dispositions.json',[{'source_id':'s'}])
        return state,exported

    def test_matching_raw_consensus_export_passes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            with patch.object(atoms,'ROOT',root):
                self.assertEqual(atoms.audit_artifacts(root),[])

    def test_stale_qualified_export_cannot_override_extractor_context_veto(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);state,exported=self.fixture(root,source_complete=False)
            exported['qualified']=True
            (root/'atoms.jsonl').write_text(json.dumps(exported)+'\n',encoding='utf-8')
            with patch.object(atoms,'ROOT',root):
                self.assertIn('atom_export_not_derived_from_raw_consensus',atoms.audit_artifacts(root))

    def test_missing_review_id_blocks_scope_audit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);state,_=self.fixture(root);state['reviews']={}
            (root/'atom-state.json').write_text(json.dumps(state),encoding='utf-8')
            with patch.object(atoms,'ROOT',root):
                self.assertIn('atom_review_scope_incomplete',atoms.audit_artifacts(root))

    def test_consistent_stale_model_raw_and_receipt_still_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root,model='another-model')
            with patch.object(atoms,'ROOT',root):
                self.assertIn('atom_artifact_invalid:ValueError',atoms.audit_artifacts(root))
