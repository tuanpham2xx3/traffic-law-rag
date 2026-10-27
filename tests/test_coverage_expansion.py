import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from tools.data.coverage_campaign import lock_json,validate_atom,trailing_failures,write
from tools.data import coverage_campaign as campaign


class CoverageSafetyTests(unittest.TestCase):
    def test_source_integrity_hold_blocks_new_api_before_reservation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);write(root/'source-integrity-hold.json',{'active':True})
            with patch.object(campaign,'ROOT',root),patch.object(campaign,'_RESTORED',False),patch.object(campaign.api,'call',side_effect=AssertionError('Must not call API')):
                with self.assertRaisesRegex(RuntimeError,'STOP_SOURCE_INTEGRITY'):campaign.request('probe','test')
            self.assertEqual(list((root/'raw').glob('*.request.json')),[])
    def test_provider_failure_counter_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            for i in range(3):write(Path(d)/f'api-{i}.json',{'ok':False})
            self.assertEqual(trailing_failures(Path(d)),3)
    def test_manifest_cannot_be_replaced_on_resume(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'manifest.json';lock_json(p,{'source':'a'})
            lock_json(p,{'source':'a'})
            with self.assertRaises(ValueError):lock_json(p,{'source':'b'})

    def test_atom_must_quote_visible_source_and_known_coverage_id(self):
        a={'fact':'Thu 50%.','quote':'thu 50%','coverage':'new','covered_by':[],'topic':'fees','intent':'fee','reason':'explicit rate','subject':'unknown','vehicle':'unknown','conditions':'unknown','exceptions':'unknown','risk':'normal'}
        self.assertEqual(validate_atom(a,'Mỗi lần thu 50%.',{'old'}),[])
        bad=dict(a,quote='thu 60%');self.assertIn('quote_not_visible',validate_atom(bad,'thu 50%',{'old'}))
        bad=dict(a,coverage='covered',covered_by=['invented']);self.assertIn('unknown_existing_question',validate_atom(bad,'thu 50%',{'old'}))

    def test_missing_fact_and_unknown_coverage_never_become_slots(self):
        self.assertTrue(validate_atom({},'source',set()))
        a={'fact':'topic','quote':'source','coverage':'maybe','covered_by':[],'topic':'fees','intent':'fee','reason':'r'}
        self.assertIn('invalid_coverage',validate_atom(a,'source',set()))


if __name__=='__main__':unittest.main()
