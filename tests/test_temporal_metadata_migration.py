import hashlib
import pytest
from tools.eval.temporal_metadata_migration import migrate


def test_exact_preimage_only_and_original_untouched():
    chunk = {'chunk_id':'old','text':'body','article_path':{'article':'Điều 5','clause':'6'}}
    change = {'pinned_chunk_id':'old','pinned_body_sha256':hashlib.sha256(b'body').hexdigest(),
              'existing_article_path':chunk['article_path'].copy(), 'expected_article_path':{'article':'Điều 20','clause':'6'}}
    result = migrate([chunk], [change])
    assert result[0]['article_path']['article'] == 'Điều 20'
    assert chunk['article_path']['article'] == 'Điều 5'
    assert result[0]['text'] == 'body'
    chunk['text'] = 'changed'
    with pytest.raises(ValueError, match='preimage'):
        migrate([chunk], [change])
