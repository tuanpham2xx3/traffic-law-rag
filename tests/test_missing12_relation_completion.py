from pathlib import Path
import pytest
from tools.data.missing12_relation_completion import check_span, graph
from tools.data.all33_answer_units import sha_bytes

def test_span_checks_original_utf8_bytes_and_rejects_changed_source(tmp_path):
    path=tmp_path/"source.md"
    path.write_bytes("a\r\nb".encode())
    digest=sha_bytes(path.read_bytes())
    check_span(path,digest,0,4,"a\r\nb",digest)
    path.write_bytes(b"a\nb")
    with pytest.raises(ValueError,match="source_hash_mismatch"):
        check_span(path,digest,0,4,"a\r\nb",digest)

def test_span_rejects_paraphrase_and_wrong_offset(tmp_path):
    path=tmp_path/"source.md"
    path.write_bytes(b"abc")
    with pytest.raises(ValueError,match="exact_span_mismatch"):
        check_span(path,sha_bytes(b"abc"),1,3,"ab",sha_bytes(b"ab"))

def fixture():
    units=[dict(unit_id=str(i),family=f"D{i}::dieu_1",quote_sha256=str(i)) for i in range(6)]
    aliases=[dict(left_family="D0::dieu_1",left_unit_id="0",left_quote_sha256="0",right_family=f"D{i}::dieu_1",right_unit_id=str(i),right_quote_sha256=str(i)) for i in range(1,6)]
    return units,aliases

def test_all_five_alias_edges_are_transitive_and_hash_checked():
    units,aliases=fixture()
    uf,groups,edges=graph(units,[],aliases)
    assert len(groups)==1 and len(edges)==5
    aliases[0]["right_quote_sha256"]="altered"
    with pytest.raises(ValueError,match="old_alias_witness_mismatch"):
        graph(units,[],aliases)

def test_cannot_drop_an_old_alias():
    units,aliases=fixture()
    with pytest.raises(ValueError,match="five_old_aliases_required"):
        graph(units,[],aliases[:-1])

def test_article_witness_is_conservative_not_effect_certification():
    units,aliases=fixture()
    witness=dict(source_scope_id="D0::outer_article_1",target_family="D1::dieu_1")
    _,_,edges=graph(units,[witness],aliases)
    assert edges[0]["semantic_effect_certified"] is False
