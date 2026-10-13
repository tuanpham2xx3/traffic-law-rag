import hashlib
import pytest
from tools.eval.apply_temporal_scope_normalization import apply


def test_conditional_scope_keeps_predicate_and_cannot_get_flat_targets():
    event = {'event_id':'e','source_quote':'quote','conditions':'prior certificate still valid'}
    row = {'event_id':'e','source_quote_sha256':hashlib.sha256(b'quote').hexdigest(),
           'normalized_scope':'conditional_subject_group_with_normative_refs',
           'normative_refs':[{'article':'31','clause':None,'point':None}], 'special_targets':[]}
    result = apply({'events':[event]}, {'records':[row]})
    assert 'target_provisions' not in result['events'][0]
    assert result['events'][0]['conditions'] == 'prior certificate still valid'
    row['source_quote_sha256'] = '0'*64
    with pytest.raises(ValueError, match='quote hash'):
        apply({'events':[event]}, {'records':[row]})
