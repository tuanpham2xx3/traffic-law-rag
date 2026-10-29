from tools.data.amendment_source_relative_eligibility import audit


def prior(family='A::dieu_2', protected=False):
    return {'canonical_family':family,'doc_id':'A','disposition':'blocked_relation_to_protected_component' if protected else 'blocked_unclosed_amendment_relation','reason':'old_reason'}


def edge(verdict='verified_scope'):
    return {'edge_id':'e','source_doc':'A','source_provision':'Điều1/khoản2','source_scope_verdict':verdict,'target_canonical_verified':False,'closure_complete':False,'admitted':False}


def test_verified_literal_source_does_not_require_current_law_closure():
    r=audit([prior()], [edge()], [], [], [])
    assert r['eligible_count']==1
    assert r['train_admitted'] is False and r['current_law_certified'] is False


def test_scoped_block_does_not_block_other_article():
    r=audit([prior('A::dieu_1'),prior()], [edge('blocked')], [], [], [])
    assert [x['canonical_family'] for x in r['eligible']]==['A::dieu_2']


def test_protected_component_stays_blocked():
    assert audit([prior(protected=True)],[],[],[],[])['eligible_count']==0


def test_unknown_quarantine_fails_closed():
    r=audit([prior()],[],[{'packet_id':'missing'}],[],[])
    assert r['passed'] is False and r['eligible_count']==0


def test_packet_target_scope_is_blocked_and_appendix_is_separate():
    r=audit([prior()],[],[{'packet_id':'p'},{'packet_id':'a'}],
            [{'id':'p','document':'A','provision':'khoản 1 Điều 2','kind':'target_edition_difference'},
             {'id':'a','document':'A','provision':'Phụ lục II','kind':'appendix_payload'}],[])
    assert r['passed'] is True and r['eligible_count']==0
    assert r['quarantine_mapping'][1]['mapping']=='appendix_outside_article_authoring'


def test_unmapped_packet_replacement_blocks_source_and_target_scope():
    e={'edge_id':'q','source_doc':'A','source_provision':'Điều2','target_doc':'B','target_provisions':['Điều3']}
    r=audit([prior(),prior('B::dieu_3')],[],[{'packet_id':'q'}],[],[e])
    assert r['passed'] is True and r['eligible_count']==0
