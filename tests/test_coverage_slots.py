import unittest
from tools.data.coverage_slots import build_slots, check_existing_slots


def source(sid='D::dieu_1::a',group='g'):
    return {'source_id':sid,'doc_id':'D','source_family':'D::dieu_1','source_group':group,
            'split':'train','status':'structural_pending_semantic','runtime_passage':'rule one. rule two.',
            'equivalent_source_ids':[],'page_start':1,'page_end':1,'pdf_url':'http://pdf#page=1'}


def atom(aid='a',sid='D::dieu_1::a',fact='new rule',quote='rule one.'):
    return {'atom_id':aid,'source_id':sid,'source_group':'g','doc_id':'D','qualified':True,
            'coverage':'new','fact':fact,'quote':quote,'topic':'fees','intent':'fee rule','risk':'high'}


class CoverageSlotTests(unittest.TestCase):
    def test_only_new_qualified_train_atoms(self):
        s=source();atoms=[atom(),dict(atom('b'),qualified=False),dict(atom('c'),coverage='covered')]
        slots,report=build_slots(atoms,[s],[],[],10)
        self.assertEqual(len(slots),1)
        self.assertEqual(report['dispositions']['b']['status'],'unqualified')
        self.assertEqual(report['dispositions']['c']['status'],'already_covered')
        self.assertEqual(build_slots([atom()],[dict(s,split='test')],[],[],10)[0],[])

    def test_duplicate_fact_or_quote_is_not_augmentation(self):
        atoms=[atom(),atom('b',fact='NEW RULE'),atom('c',fact='other fact')]
        slots,report=build_slots(atoms,[source()],[],[],10)
        self.assertEqual(len(slots),1)
        self.assertEqual(sum(d['status']=='duplicate_atom' for d in report['dispositions'].values()),2)

    def test_baseline_and_aliases_count_toward_caps(self):
        s=source();s['equivalent_source_ids']=['OLD::dieu_7::x']
        base=[{'id':str(i),'positive_chunk_id':'OLD::dieu_7::x','query':'old','required_facts':[]} for i in range(3)]
        excluded_alias=dict(source('OLD::dieu_7::x'),status='duplicate_source')
        slots,report=build_slots([atom()],[s,excluded_alias],base,[],10)
        self.assertEqual(slots,[])
        self.assertEqual(report['dispositions']['a']['status'],'source_cap')

    def test_family_cap_and_source_diversity(self):
        s=source();base=[{'id':str(i),'positive_chunk_id':'D::dieu_1::other'+str(i),'query':'old','required_facts':[]} for i in range(8)]
        slots,report=build_slots([atom()],[s],base,[],10)
        self.assertEqual(slots,[])
        self.assertEqual(report['dispositions']['a']['status'],'family_cap')
        s2=dict(source('D::dieu_2::b'),source_family='D::dieu_2',runtime_passage='third rule.')
        atoms=[atom(),atom('b',fact='another rule',quote='rule two.'),atom('c',sid=s2['source_id'],fact='third rule',quote='third rule.')]
        slots,_=build_slots(atoms,[s,s2],[],[],10)
        self.assertEqual([row['source_id'] for row in slots[:2]],[s['source_id'],s2['source_id']])

    def test_existing_fact_exact_match_blocked_and_global_neighbors_added(self):
        base=[{'id':'old','positive_chunk_id':'other','query':'an existing question','required_facts':[{'fact':'new rule','quote':'different'}]}]
        self.assertEqual(build_slots([atom()],[source()],base,[],10)[0],[])
        slots,_=build_slots([atom(fact='novel legal rule')],[source()],base,[{'id':'gold','question':'new rule?'}],10)
        self.assertEqual({n['id'] for n in slots[0]['existing_neighbors']},{'old','gold'})

    def test_multi_intent_consumes_two_distinct_atoms_once(self):
        atoms=[atom(),atom('b',fact='second rule',quote='rule two.')]
        # Existing direct/natural/noisy counts make multi the largest style deficit.
        base=[{'id':str(i),'positive_chunk_id':'other','query':'old','style':style,'required_facts':[]} for i,style in enumerate(['direct']*3+['natural_language']*5+['noisy'])]
        slots,_=build_slots(atoms,[source()],base,[],10)
        self.assertEqual(len(slots),1)
        self.assertEqual(slots[0]['style'],'multi_intent')
        self.assertEqual(set(slots[0]['atom_ids']),{'a','b'})

    def test_old_slot_changes_or_deletions_rejected(self):
        old=[{'slot_id':'one','facts':[1]}]
        check_existing_slots(old,old+[{'slot_id':'two'}])
        with self.assertRaises(ValueError):check_existing_slots(old,[])
        with self.assertRaises(ValueError):check_existing_slots(old,[{'slot_id':'one','facts':[2]}])
