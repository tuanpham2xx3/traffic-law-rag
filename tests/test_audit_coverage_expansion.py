import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from tools.data.audit_coverage_expansion import check_final_review, check_provider_record, verify_file_manifest, coverage_cells,audit_negative,check_semantic_decisions,check_required_semantic_artifact,check_p0_gate
from tools.data.coverage_campaign import digest
from tools.data.audit_coverage_expansion import check_prior_manual_veto


class CoverageAuditTests(unittest.TestCase):
    def test_final_review_cannot_erase_same_revision_manual_veto(self):
        p={'id':'q','query':'broad question'}
        prior={'decisions':[{'id':'q','positive_sha256':digest(p),'positive_supported':False}]}
        manual={'judgments':[{'id':'q','positive_supported':True}]}
        self.assertIn('prior_manual_veto_overridden:q',check_prior_manual_veto(manual,[p],[prior]))
        changed={**p,'query':'explicitly narrow new revision'}
        self.assertEqual(check_prior_manual_veto(manual,[changed],[prior]),[])
        prior['decisions'][0].update(positive_supported=True,verdict='NEEDS_REVIEW_OR_REPAIR')
        self.assertIn('prior_manual_veto_overridden:q',check_prior_manual_veto(manual,[p],[prior]))
    def test_missing_or_stale_final_review_never_admits(self):
        self.assertIn('missing_final_review',check_final_review(None,'scope',[{'id':'q'}],[])[0])
        review={'reviewer':'Codex','reviewer_type':'Codex_manual','scope_sha256':'old'}
        self.assertIn('final_review_scope_changed',check_final_review(review,'new',[{'id':'q'}],[])[0])

    def test_final_review_requires_explicit_hard_evidence_or_exemption(self):
        positive={'id':'q','query':'question'}
        row={'id':'q','positive_sha256':digest(positive),'positive_supported':True,'semantic_novelty':True,'reason':'quote verified','hard_negative_ids':[],'hard_exemption_reason':''}
        review={'reviewer':'Codex','reviewer_type':'Codex_manual','scope_sha256':'scope','sample_review_ids':['q'],'global_dedup':{'completed':True,'method':'cross-group semantic review','limitations':'LLM review'},'judgments':[row]}
        errors,accepted=check_final_review(review,'scope',[positive],[])
        self.assertIn('hard_negative_review_missing:q',errors)
        row['hard_exemption_reason']='No confusable passage among bounded mined candidates after review.'
        self.assertEqual(check_final_review(review,'scope',[positive],[]),([],{'q'}))
        row['positive_supported']=1
        self.assertNotIn('q',check_final_review(review,'scope',[positive],[])[1])

    def test_duplicate_judgments_rejected(self):
        p={'id':'q'};r={'id':'q','positive_sha256':digest(p),'positive_supported':True,'semantic_novelty':True,'reason':'checked','hard_negative_ids':[],'hard_exemption_reason':'no confusable candidate'}
        review={'reviewer':'Codex','reviewer_type':'Codex_manual','scope_sha256':'s','sample_review_ids':['q'],'global_dedup':{'completed':True,'method':'semantic','limitations':'same model'},'judgments':[r,r]}
        self.assertIn('final_review_ids_mismatch',check_final_review(review,'s',[p],[])[0])

    def test_reviewed_duplicate_is_quarantined_without_invalidating_other_decisions(self):
        p={'id':'q'};r={'id':'q','positive_sha256':digest(p),'positive_supported':True,'semantic_novelty':False,'reason':'Same legal intent asold','hard_negative_ids':[]}
        review={'reviewer':'Codex','reviewer_type':'Codex_manual','scope_sha256':'s','sample_review_ids':['q'],'global_dedup':{'completed':True,'method':'semantic','limitations':'same model'},'judgments':[r]}
        self.assertEqual(check_final_review(review,'s',[p],[]),([],set()))

    def test_provider_receipt_hash_and_unique_raw_verdict(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);packet={'id':'q','query':'source question'};verdict={'id':'q','pass':True};prefix='PROMPT\n'
            prompt=prefix+json.dumps([packet],ensure_ascii=False);sha=hashlib.sha256(prompt.encode()).hexdigest()
            raw=root/'raw.json';raw.write_text(json.dumps({'ok':True,'model':'m','response':{'reviews':[verdict]}}))
            raw.with_suffix('.request.json').write_text(json.dumps({'model':'m','prompt':prompt,'prompt_sha256':sha}))
            prov={'raw':'raw.json','prompt_sha256':sha,'model_requested':'m'}
            self.assertEqual(check_provider_record(root,prov,prefix,'reviews','q',packet,verdict,'m'),[])
            raw.write_text(json.dumps({'ok':True,'model':'m','response':{'reviews':[verdict,verdict]}}))
            self.assertIn('raw_unique_verdict_mismatch',check_provider_record(root,prov,prefix,'reviews','q',packet,verdict,'m'))

    def test_baseline_manifest_detects_changed_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'base').write_text('old');manifest={'base':hashlib.sha256(b'old').hexdigest()}
            self.assertEqual(verify_file_manifest(p,manifest),[])
            (p/'base').write_text('new');self.assertTrue(verify_file_manifest(p,manifest))

    def test_coverage_distinguishes_pending_and_missing(self):
        atoms=[{'atom_id':'a','qualified':True,'coverage':'new','topic':'fees','risk':'high','source_id':'s'},
               {'atom_id':'b','qualified':False,'coverage':'uncertain','topic':'fees','risk':'normal','source_id':'s'}]
        cells=coverage_cells(atoms,set())
        cell=next(c for c in cells if c['axis']=='topic' and c['key']=='fees')
        self.assertEqual((cell['eligible_atoms'],cell['covered_atoms'],cell['unresolved_count']),(1,0,1))
        self.assertEqual(cell['missing_atom_ids'],['a'])

    def test_negative_heldout_source_rejected_before_any_provider_lookup(self):
        n={'candidate_chunk_id':'n'}
        self.assertEqual(audit_negative(n,{}, {'n':{'split':'test','status':'structural_pending_semantic'}},None),['negative_nontrain_or_missing_source'])

    def test_actual_negative_revision_and_partial_label_are_rejected(self):
        from tokenizers import Tokenizer,models,pre_tokenizers
        from tools.data.verify_reranker_negatives import visible_passage
        from tools.data.audit_coverage_expansion import textsha
        tok=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tok.pre_tokenizer=pre_tokenizers.Whitespace()
        p={'query':'question','required_facts':[{'fact':'real fact','quote':'rule'}],'positive_chunk_id':'p','passage':'positive'}
        source={'source_id':'n','split':'train','status':'structural_pending_semantic','runtime_passage':'other rule','source_group':'g'}
        visible,tokens,end=visible_passage(tok,p['query'],source['runtime_passage'])
        n={'id':'n1','candidate_chunk_id':'n','candidate_group':'g','candidate_passage':'other rule','query':'question','query_sha256':textsha('question'),
           'required_facts':['old fact'],'fact_revision_sha256':'old','candidate_passage_visible':visible,'pair_tokens':tokens,'visible_char_end':end,
           'visible_sha256':textsha(visible),'passage_sha256':textsha('other rule'),'verified_negative':True,'label':0,
           'verdict':{'id':'n1','support':'partial','supported_fact_indices':[0],'uncertain':False,'needs_external_context':False,'reason':'partly supported'}}
        errors=audit_negative(n,p,{'n':source},tok)
        self.assertIn('negative_query_fact_revision_mismatch',errors)
        self.assertIn('negative_not_verified_none',errors)

    def test_manual_true_cannot_bypass_semantic_false_unknown_or_dispute(self):
        p={'id':'q'};manual={'judgments':[{'id':'q','positive_supported':True,'semantic_novelty':True,'hard_negative_ids':['n']}]}
        row={'id':'q','positive_sha256':digest(p),'semantic_novelty':True,'hard_gate':'verified_hard','hard_negative_ids':['n'],'disputed_negative_ids':[]}
        self.assertEqual(check_semantic_decisions(manual,[row],[p]),([],{'q'}))
        for bad in [dict(row,semantic_novelty=False),dict(row,semantic_novelty=None),dict(row,disputed_negative_ids=['n']),dict(row,hard_gate='incomplete')]:
            errors,accepted=check_semantic_decisions(manual,[bad],[p])
            self.assertTrue(errors);self.assertEqual(accepted,set())

    def test_missing_semantic_artifact_or_reference_blocks_final_gate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.assertIn('missing_edition_semantic_artifact',check_required_semantic_artifact(root,{},[],[])[0])
            (root/'edition-semantic-review.json').write_text('{}')
            self.assertIn('missing_or_changed_semantic_reference',check_required_semantic_artifact(root,{'references':{}},[],[])[0])

    def test_550_cannot_override_incomplete_p0_gate(self):
        self.assertEqual(check_p0_gate({'gate':'PASS_ATOM_SCOPE'},[]),[])
        self.assertIn('p0_atom_scope_not_pass',check_p0_gate({'gate':'STOP_NOT_MET'},[]))
        self.assertIn('atom_state_integrity_failed:raw changed',check_p0_gate({'gate':'PASS_ATOM_SCOPE'},['raw changed']))

    def test_full_550_candidate_run_keeps_only_baseline_when_p0_state_tampered(self):
        from tools.data import audit_coverage_expansion as module
        from tools.data.coverage_campaign import write
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'new';base=Path(d)/'base';root.mkdir();base.mkdir()
            old=[{'id':'b'+str(i),'positive_chunk_id':'OLD::dieu_'+str(i),'query':'baseline '+str(i)} for i in range(378)]
            new=[{'id':'q'+str(i),'positive_chunk_id':'s'+str(i),'query':'novel '+str(i),'answer':'answer','required_facts':[{'fact':'f','quote':'q'}],
                  'atom_ids':['a'+str(i)],'topic':'fees','style':'direct'} for i in range(172)]
            negatives=[{'id':p['id']+'n'+str(i),'query_id':p['id'],'visible_sha256':p['id']+str(i)} for p in new for i in range(2)]
            inventory=[{'source_id':p['positive_chunk_id'],'source_group':'g'+str(i),'source_family':'F'+str(i),'status':'structural_pending_semantic','legacy_structural_pool':True} for i,p in enumerate(new)]
            atoms=[{'atom_id':p['atom_ids'][0],'source_id':p['positive_chunk_id'],'qualified':True,'coverage':'new','topic':'fees'} for p in new]
            for path,rows in [(base/'frozen-draft.jsonl',old),(base/'frozen-negatives.jsonl',[]),(root/'positives-new.jsonl',new),(root/'negative-new.jsonl',negatives),(root/'atoms.jsonl',atoms),(root/'source-inventory.jsonl',inventory)]:module.jsonl(path,rows)
            write(base/'frozen-manifest.json',{'frozen-draft.jsonl':module.sha(base/'frozen-draft.jsonl')})
            write(root/'atom-input.json',{'files':{str(base/'frozen-draft.jsonl'):module.sha(base/'frozen-draft.jsonl')}})
            write(root/'source-summary.json',{'hashes':{str(base/'frozen-draft.jsonl'):module.sha(base/'frozen-draft.jsonl')},'source_inventory_sha256':module.sha(root/'source-inventory.jsonl')})
            write(root/'slots.json',[{'slot_id':p['id']} for p in new]);write(root/'atom-summary.json',{'gate':'PASS_ATOM_SCOPE'})
            write(root/'final-review.json',{'judgments':[{'id':p['id'],'hard_negative_ids':[],'hard_exemption_reason':'finite reviewed pool'} for p in new]})
            ids={p['id'] for p in new}
            with patch.object(module,'ROOT',root),patch.object(module,'BASE',base),patch.object(module,'audit_positive',return_value=[]),patch.object(module,'audit_negative',return_value=[]),patch.object(module,'check_final_review',return_value=([],ids)),patch.object(module,'check_required_semantic_artifact',return_value=([],ids)),patch('tools.data.coverage_atoms.audit_artifacts',return_value=['tampered raw']),patch.object(module.Tokenizer,'from_file',return_value=object()),patch.object(module.campaign,'usage',return_value={}):
                result=module.run()
            self.assertEqual(result['gate'],'STOP_NOT_MET_P0')
            self.assertEqual(result['final_draft'],378)
            self.assertEqual(result['new_audit_accepted'],0)
            write(root/'source-evidence.json',{'confirmed':'wrong article assignment'})
            write(root/'source-integrity-hold.json',{'active':True,'evidence_artifact':'source-evidence.json','evidence_sha256':module.sha(root/'source-evidence.json')})
            scopes={p['id']:{'admitted':True,'positive_sha256':digest(p)} for p in new}
            with patch.object(module,'ROOT',root),patch.object(module,'BASE',base),patch.object(module,'audit_positive',return_value=[]),patch.object(module,'audit_negative',return_value=[]),patch.object(module,'check_final_review',return_value=([],ids)),patch.object(module,'check_required_semantic_artifact',return_value=([],ids)),patch('tools.data.coverage_atoms.audit_artifacts',return_value=[]),patch('tools.data.coverage_scope_review.verify_scope',return_value=([],scopes)),patch.object(module.Tokenizer,'from_file',return_value=object()),patch.object(module.campaign,'usage',return_value={}):
                blocked=module.run()
            self.assertEqual(blocked['gate'],'STOP_NOT_MET_SOURCE_INTEGRITY')
            self.assertEqual(blocked['source_integrity_errors'],['active_source_integrity_hold_requires_new_edition'])
            self.assertEqual(blocked['new_audit_accepted'],0)
