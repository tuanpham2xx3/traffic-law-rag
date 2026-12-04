"""Deterministic text coverage, NOT semantic claim extraction or truth checking."""
import re
from traffic_rag.runtime.proposition_review import validate_partition
from traffic_rag.runtime.semantic_coverage import CoverageContractError

VERSION='conservative-full-text-partition-v1'
BOUNDARY=re.compile(r'(?<=[.!?;])(?:[ \t]+|\n+)|\n{2,}')


def partition(draft):
    if not isinstance(draft,str) or not 1<=len(draft)<=16000:
        raise CoverageContractError('draft_budget')
    ends=[m.end() for m in BOUNDARY.finditer(draft)]
    if not ends or ends[-1]!=len(draft):ends.append(len(draft))
    if len(ends)>32:raise CoverageContractError('partition_budget')
    cursor=0;segments=[]
    for end in ends:
        if end<=cursor:continue
        segments.append({'quote':draft[cursor:end], 'kind':'unmapped',
                         'subject':'','action':'','conditions':'','quantities':[]})
        cursor=end
    return validate_partition({'segments':segments},draft)
