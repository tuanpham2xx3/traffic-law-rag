import hashlib
import pytest
from tools.eval.build_tt65_span_overlay import build


def test_split_preserves_bytes_and_distinct_provision_roles():
    text='left\n\nright'
    design={'preimage':{'chunk_id':'x','text_sha256':hashlib.sha256(text.encode()).hexdigest()},
        'split_boundary':{'offset_codepoints':4,'delimiter':'\n\nright'},
        'children':[{'provision':'Article6(3)(e)','text':'left'},{'provision':'Article6(4)','text':'right'}]}
    overlay=build({'chunk_id':'x','text':text},design)
    assert overlay['spans'][0]['end']==4
    assert overlay['spans'][1]['start']==6
    assert overlay['reconstructed_text_sha256']==design['preimage']['text_sha256']
    assert overlay['current_law_admitted'] is False
    with pytest.raises(ValueError,match='preimage'):
        build({'chunk_id':'x','text':'wrong'},design)


def test_restored_heading_is_provenance_not_original_span_bytes():
    text='left\n\nright'
    design={'preimage':{'chunk_id':'x','text_sha256':hashlib.sha256(text.encode()).hexdigest()},
        'split_boundary':{'offset_codepoints':4,'delimiter':'\n\nright','new_source_heading_required':'4. Heading'},
        'children':[{'provision':'Article6(3)(e)','text':'left'},{'provision':'Article6(4)','text':'4. Heading\nright'}]}
    assert build({'chunk_id':'x','text':text},design)['spans'][1]['text']=='right'
