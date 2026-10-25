import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.data.coverage_campaign import write
from tools.data.merge_coverage_atoms import merge,audit_combined


def scope(root,sid,aid):
    root.mkdir(parents=True,exist_ok=True)
    jobs=[{'id':sid,'passage_truncated':False}]
    atom={'atom_id':aid,'source_id':sid,'qualified':True,'coverage':'new','topic':'fees'}
    (root/'atoms.jsonl').write_text(json.dumps(atom)+'\n',encoding='utf-8')
    write(root/'atom-jobs.json',jobs)
    write(root/'atom-state.json',{'extracts':{sid:{'extraction':{'more_atoms_possible':True}}},'reviews':{sid:{}}})
    write(root/'atom-summary.json',{'gate':'PASS_ATOM_SCOPE'})
    for name in ('atom-input.json','atom-prompts.json','atom-source-dispositions.json'):write(root/name,{})
    return atom


class CombinedAtomTests(unittest.TestCase):
    def fixture(self,root):
        a=scope(root,'a','aa');b=scope(root/'tier-b-001','b','bb')
        inventory=[{'source_id':'a','status':'structural_pending_semantic','split':'train','legacy_structural_pool':True},
                   {'source_id':'b','status':'structural_pending_semantic','split':'train','legacy_structural_pool':False},
                   {'source_id':'c','status':'structural_pending_semantic','split':'train','legacy_structural_pool':False}]
        (root/'source-inventory.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in inventory))
        return a,b

    @patch('tools.data.merge_coverage_atoms.audit_artifacts',return_value=[])
    def test_exact_append_and_pending_counts_and_repeat_are_immutable(self,auditor):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a,b=self.fixture(root);original=(root/'atoms.jsonl').read_bytes()
            result=merge(root)
            self.assertEqual(result['atoms'],2);self.assertEqual(result['broader_sources_not_reviewed'],1)
            self.assertEqual(result['more_atoms_possible_sources'],2)
            self.assertEqual([json.loads(l) for l in (root/'combined-atoms.jsonl').read_text().splitlines()],[a,b])
            self.assertEqual((root/'atoms.jsonl').read_bytes(),original)
            self.assertEqual(audit_combined(root),[]);self.assertEqual(merge(root),result)

    @patch('tools.data.merge_coverage_atoms.audit_artifacts',return_value=[])
    def test_pending_child_blocks_merge(self,auditor):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root);(root/'tier-b-002').mkdir()
            with self.assertRaises(ValueError):merge(root)
            self.assertFalse((root/'combined-atoms.jsonl').exists())

    def test_raw_audit_failure_blocks_merge(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            with patch('tools.data.merge_coverage_atoms.audit_artifacts',return_value=['tampered raw']):
                with self.assertRaises(ValueError):merge(root)

    @patch('tools.data.merge_coverage_atoms.audit_artifacts',return_value=[])
    def test_overlapping_source_and_duplicate_atom_ids_are_rejected(self,auditor):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            scope(root/'tier-b-001','a','bb')
            with self.assertRaises(ValueError):merge(root)
            scope(root/'tier-b-001','b','aa')
            with self.assertRaises(ValueError):merge(root)

    @patch('tools.data.merge_coverage_atoms.audit_artifacts',return_value=[])
    def test_changed_merged_export_or_new_edition_requires_explicit_revision(self,auditor):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root);merge(root)
            (root/'combined-atoms.jsonl').write_text('[]\n')
            self.assertIn('combined_atom_bytes_changed',audit_combined(root))
            with self.assertRaises(ValueError):merge(root)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root);merge(root);scope(root/'tier-b-002','c','cc')
            self.assertTrue(audit_combined(root))
            with self.assertRaises(ValueError):merge(root)

    def test_slot_cli_refuses_partial_combined_instead_of_falling_back_to_tier_a(self):
        from tools.data import coverage_slots
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);write(root/'combined-scope.json',{})
            with patch.object(coverage_slots,'ROOT',root),patch('tools.data.merge_coverage_atoms.audit_combined',return_value=['missing combined data']):
                with self.assertRaisesRegex(ValueError,'Combined atom integrity failed'):coverage_slots.main()

    def test_slot_cli_uses_verified_combined_atoms(self):
        from tools.data import coverage_slots
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);combined={'atom_id':'b','fact':'combined marker'}
            (root/'combined-atoms.jsonl').write_text(json.dumps(combined)+'\n')
            (root/'atoms.jsonl').write_text(json.dumps({'atom_id':'a'})+'\n')
            write(root/'combined-atom-summary.json',{'gate':'PASS_ATOM_SCOPE'})
            (root/'source-inventory.jsonl').write_text('');(root/'frozen-draft.jsonl').write_text('')
            with patch.object(coverage_slots,'ROOT',root),patch.object(coverage_slots,'BASE',root),patch.object(coverage_slots,'gold_inventory',return_value=([],set(),[])),patch('tools.data.merge_coverage_atoms.audit_combined',return_value=[]),patch.object(coverage_slots,'build_slots',return_value=([],{})) as builder:
                coverage_slots.main()
            self.assertEqual(builder.call_args.args[0],[combined])
