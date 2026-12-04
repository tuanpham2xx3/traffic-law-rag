"""Exact inversion rejection excluding quoted/explicitly disclaimed statements.

This conservative layer has false negatives by design: quotation or ambiguous
attribution cannot be promoted to a personally asserted legal conclusion here.
It never authorizes an answer and is not a general semantic contradiction test.
"""
import re
from traffic_rag.runtime import conditional_contradiction_guard as v1
from traffic_rag.runtime.source_verification import normalize_text

VERSION = 'exact-condition-contradiction-v2-attribution-boundary'


def asserted_text(answer):
    # Balanced quotations are not treated as unqualified narrator assertions.
    text = re.sub(r'"[^"\n]*"|“[^”]*”', '', answer)
    sentences = []
    for sentence in re.split(r'[.;\n]', text):
        folded = normalize_text(sentence)
        if any(phrase in folded for phrase in ('khong dung khi noi', 'khong dung neu noi',
                                               'khong dung', 'sai khi noi', 'nhan dinh sai')):
            continue
        sentences.append(sentence)
    return '. '.join(sentences)


def apply_contradiction_guard(report, *, answer, citations, admitted_chunks):
    result = v1.apply_contradiction_guard(report, answer=asserted_text(answer),
                                         citations=citations, admitted_chunks=admitted_chunks)
    result['conditional_contradiction_guard']['version'] = VERSION
    result['conditional_contradiction_guard']['attribution_ambiguous_is_unknown'] = True
    return result
