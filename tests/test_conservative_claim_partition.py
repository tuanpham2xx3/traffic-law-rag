import pytest
from traffic_rag.runtime.conservative_claim_partition import partition
from traffic_rag.runtime.semantic_coverage import CoverageContractError


@pytest.mark.parametrize('text',[
    'Phạt 3.500.000 đồng. Ngoại lệ vẫn cần kiểm tra.',
    '1. Điều kiện a; điều kiện b.\n\nChưa đủ căn cứ.',
    'Chào bạn. Không được phép lái xe nếu thiếu điều kiện.',
    'Không có ranh giới câu', ' ', 'Điều kiện. ',
])
def test_exact_full_coverage_never_hides_legal_disclaimer(text):
    result=partition(text)
    assert ''.join(s['quote'] for s in result['segments'])==text
    assert all(s['kind']=='unmapped' for s in result['segments'])
    assert result['segments'][-1]['end']==len(text)


def test_decimal_not_split():
    assert len(partition('Phạt 3.500.000 đồng')['segments'])==1


def test_no_silent_truncation():
    with pytest.raises(CoverageContractError,match='partition_budget'):
        partition('Một câu. '*33)


@pytest.mark.parametrize('text',[None,'',123,'x'*16001])
def test_invalid_draft(text):
    with pytest.raises(CoverageContractError):partition(text)
