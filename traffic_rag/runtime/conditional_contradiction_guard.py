"""Narrow exact-condition permission/result inversion check, never a pass grant.

No fuzzy matching, no unsupported inference. An exact repeated antecedent plus
the same predicate with opposite negation is a contradiction candidate. This
does not detect every paraphrase, subject swap, exception or legal change.
"""
from __future__ import annotations
import copy
import re
from traffic_rag.runtime.source_verification import normalize_text

VERSION = 'exact-condition-contradiction-v1'
CODE = 'legal_candidate_exact_condition_contradicted'


def contradictions(answer: str, chunks: list[dict]) -> list[dict]:
    folded_answer = ' '+normalize_text(answer)+' '
    found = []
    for chunk in chunks:
        body = next((chunk.get(k) for k in ('text', 'content', 'excerpt')
                     if isinstance(chunk.get(k), str) and chunk[k].strip()), '')
        # Only complete original punctuation-delimited clauses. Never merge
        # different classes/provisions just because they share an outcome.
        for sentence in re.split(r'[.;\n]', body):
            folded = normalize_text(sentence)
            match = re.fullmatch(r'(?P<condition>.+?) thi (?P<neg>khong )?'
                                 r'(?P<predicate>duoc .+|dat yeu cau.*)', folded)
            if not match or len(match['condition'].split()) < 5:
                continue
            condition, predicate = match['condition'], match['predicate']
            opposite = condition+' thi '+('' if match['neg'] else 'khong ')+predicate
            alternatives = [opposite]
            if match['neg'] and predicate.startswith('dat yeu cau'):
                alternatives.append(condition+' thi van '+predicate)
            if any((' '+variant+' ') in folded_answer for variant in alternatives):
                found.append({'chunk_id': str(chunk.get('chunk_id') or ''),
                              'source_quote': sentence, 'normalized_condition': condition,
                              'reason': 'same_exact_condition_opposite_outcome_negation'})
    return found


def apply_contradiction_guard(report: dict, *, answer: str, citations: list[str],
                              admitted_chunks: list[dict]) -> dict:
    checked = copy.deepcopy(report)
    cited = [c for c in admitted_chunks if c.get('chunk_id') in set(citations)]
    clashes = contradictions(answer, cited)
    checked['conditional_contradiction_guard'] = {'version': VERSION, 'clashes': clashes,
                                                 'can_grant_pass': False}
    if clashes:
        issues = checked.setdefault('issues', [])
        if not any(i.get('code') == CODE for i in issues):
            issues.append({'code': CODE, 'severity': 'error',
                           'message': 'exact cited antecedent has opposite permission/result negation'})
        checked['verdict'] = 'rejected'
    return checked
