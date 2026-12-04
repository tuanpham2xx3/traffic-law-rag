from types import SimpleNamespace

from tools.data.amendment_question_coverage_wave import allocate, inspect_unit, previously_authored_families


class Tokenizer:
    def encode(self,text,add_special_tokens=False):return SimpleNamespace(ids=list(range(40)))


def unit():return {'disposition':'normative_answer_unit'}
def chunk(text):return {'text':text,'article_path':{'article':'Điều 6'}}


def test_noncontiguous_inherited_context_is_not_a_source_span():
    source='Điều 6. Quy định\n2. Mở đầu\na) đoạn chen;\nb) quy định.'
    reasons,_=inspect_unit(unit(),chunk('2. Mở đầu\nb) quy định.'),{'x':1},source,Tokenizer())
    assert 'passage_not_contiguous_in_accepted_source' in reasons


def test_chapter_domain_comes_from_source_not_document_name():
    source='Chương III QUY ĐỊNH VỀ BẢO HIỂM CHÁY, NỔ BẮT BUỘC\nĐiều 6. Đối tượng\n1. Công trình được bảo hiểm.'
    reasons,_=inspect_unit(unit(),chunk('1. Công trình được bảo hiểm.'),{'x':1},source,Tokenizer())
    assert 'source_chapter_outside_road_traffic_domain' in reasons


def test_inline_article_reference_cannot_be_a_verified_heading():
    reasons,_=inspect_unit(unit(),chunk('Áp dụng Điều 6. Đối tượng'),{'x':1},'Áp dụng Điều 6. Đối tượng',Tokenizer())
    assert 'canonical_article_heading_unverified' in reasons


def test_allocation_never_selects_two_units_of_same_family():
    def candidate(family,topic,identifier):
        return {'unit':{'article_family':family,'topic':topic,'instrument':'D','unit_id':identifier},'context':{'passage_tokens':40}}
    selected=allocate([candidate('D::dieu_1','a','a'),candidate('D::dieu_1','b','b'),candidate('D::dieu_2','b','c')],24)
    assert len(selected)==2


def test_completed_wave24_families_are_excluded_from_future_allocations(tmp_path):
    for folder in ('expansion-authoring-pilot-v3','expansion-authoring-wave-v1'):
        path=tmp_path/folder/'reviewed-rows.jsonl';path.parent.mkdir(parents=True)
        path.write_text('{"canonical_family":"D::dieu_1"}\n',encoding='utf-8')
    codex=tmp_path/'source-relative-question-codex-v1'/'questions.jsonl';codex.parent.mkdir(parents=True)
    codex.write_text('{"packet":{"canonical_family":"D::dieu_2"}}\n',encoding='utf-8')
    wave=tmp_path/'source-relative-question-wave24-draft-v1'/'questions.jsonl';wave.parent.mkdir(parents=True)
    wave.write_text('{"packet":{"canonical_family":"D::dieu_3"}}\n',encoding='utf-8')

    assert previously_authored_families(tmp_path)=={'D::dieu_1','D::dieu_2','D::dieu_3'}
