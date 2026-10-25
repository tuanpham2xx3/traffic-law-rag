import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.data.coverage_additional_atoms import select_sources,capacity_evidence,prepare
from tools.data.coverage_campaign import write


def source(sid,group,used=False,legacy=False,split='train'):
    return {'source_id':sid,'source_group':group,'doc_id':'D','status':'structural_pending_semantic',
            'split':split,'source_used':used,'legacy_structural_pool':legacy,'runtime_passage':'A concrete rule.'}


class AdditionalAtomTests(unittest.TestCase):
    def test_selection_is_group_round_robin_unused_first(self):
        rows=[source('b','g1'),source('a','g1'),source('c','g2'),source('d','g3',used=True)]
        self.assertEqual([s['source_id'] for s in select_sources(rows,4)],['a','c','b','d'])
        self.assertEqual(select_sources(rows,4),select_sources(list(reversed(rows)),4))

    def test_legacy_heldout_and_prior_editions_excluded(self):
        rows=[source('a','g1'),source('b','g1',legacy=True),source('c','g2',split='test'),source('d','g3')]
        self.assertEqual([s['source_id'] for s in select_sources(rows,100,{'a'})],['d'])

    def test_capacity_needs_passed_atom_gate_and_real_deficit(self):
        self.assertEqual(capacity_evidence({'gate':'PASS_ATOM_SCOPE'},[],3,{'slots':3},None)['branch'],'qualified_slot_capacity')
        with self.assertRaises(ValueError):capacity_evidence({'gate':'STOP_NOT_MET'},[],3,{'slots':3},None)
        with self.assertRaises(ValueError):capacity_evidence({'gate':'PASS_ATOM_SCOPE'},['rawchanged'],3,{'slots':3},None)
        with self.assertRaises(ValueError):capacity_evidence({'gate':'PASS_ATOM_SCOPE'},[],172,{'slots':172},None)
        with self.assertRaises(ValueError):capacity_evidence({'gate':'PASS_ATOM_SCOPE'},[],3,{'slots':2},None)

    def test_audited_final_deficit_branch_and_blocked_review(self):
        audit={'gate':'STOP_NOT_MET_TARGET550','new_audit_accepted':100,'final_draft':478,'baseline_retained':378,'baseline_errors':[],'p0_errors':[],'final_review_errors':[]}
        self.assertEqual(capacity_evidence({'gate':'PASS_ATOM_SCOPE'},[],200,{'slots':200},audit)['branch'],'audited_final_deficit')
        with self.assertRaises(ValueError):capacity_evidence({'gate':'PASS_ATOM_SCOPE'},[],200,{'slots':200},dict(audit,final_review_errors=['missing']))

    def test_prepare_is_immutable_no_corpus_copy_and_main_raw_root(self):
        from tools.data import coverage_additional_atoms as module
        import json
        from tokenizers import Tokenizer,models,pre_tokenizers
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'campaign';root.mkdir();corpus=Path(d)/'corpus';corpus.write_text('locked corpus')
            tokenpath=Path(d)/'tokenizer.json';tok=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tok.pre_tokenizer=pre_tokenizers.Whitespace();tok.save(str(tokenpath))
            baseline=Path(d)/'frozen-draft.jsonl';base=[{'id':'old'+str(i),'query':'old','positive_chunk_id':'oldsource'+str(i),'source_group':'other','required_facts':[]} for i in range(378)]
            baseline.write_text(''.join(json.dumps(r)+'\n' for r in base))
            inv=root/'source-inventory.jsonl';inv.write_text(json.dumps(source('s','g'))+'\n')
            write(root/'source-summary.json',{'hashes':{str(corpus):module.sha(corpus),str(baseline):module.sha(baseline)}})
            write(root/'atom-summary.json',{'gate':'PASS_ATOM_SCOPE'});write(root/'slots.json',[]);write(root/'slots-summary.json',{'slots':0})
            with patch.object(module,'CORPUS',corpus),patch.object(module,'TOKENIZER',tokenpath):
                packet=prepare(root,'tier-b-001',100,baseline_path=baseline,atom_auditor=lambda r:[])
                self.assertEqual(packet['raw_root'],root)
                self.assertEqual(len(packet['jobs']),1)
                self.assertFalse((root/'tier-b-001'/'source-inventory.jsonl').exists())
                self.assertFalse((root/'tier-b-001'/'corpus').exists())
                self.assertEqual(prepare(root,'tier-b-001',100,baseline_path=baseline,atom_auditor=lambda r:[])['jobs'],packet['jobs'])
                inv.write_text(json.dumps(source('changed','g'))+'\n')
                with self.assertRaises(ValueError):prepare(root,'tier-b-001',100,baseline_path=baseline,atom_auditor=lambda r:[])

    def test_bad_edition_or_oversized_batch_rejected(self):
        with self.assertRaises(ValueError):select_sources([],101)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):prepare(Path(d),'../escape')
