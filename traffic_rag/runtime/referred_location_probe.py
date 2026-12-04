"""Body-bound target locators, SHADOW ONLY: a reference is not entailment.

Never adjusts verdicts or citations. Exact target symbols or explicitly scoped
same-document locators are accepted; external law names without a symbol and
ambiguous targets remain unresolved. The original body span is retained.
"""
from __future__ import annotations

import re
from typing import Any
from traffic_rag.runtime.source_verification import normalize_text

VERSION = 'referred-location-probe-shadow-v1'
_LOC = re.compile(r'(?<!\w)(?:(?:điểm|diem)\s+(?P<point>[a-zđ])\s+)?'
                  r'(?:(?:khoản|khoan)\s+(?P<clause>\d+[a-z]?)\s+)?'
                  r'(?:Điều|dieu)\s+(?P<article>\d+[a-z]?)(?!\w)', re.I)
_SYMBOL = re.compile(r'\b\d+/\d{4}/(?:TT-[A-ZĐ-]+|N[ĐD]-CP|QH\d+)\b', re.I)
_LOCAL = re.compile(r'\b(?:cua )?(?:luat|nghi dinh|thong tu|van ban) nay\b')
_DOC = re.compile(r'\b(?:luat|nghi dinh|thong tu|van ban)\b')


def _scope(text: str, match: re.Match, symbol: str, *, query: bool = False) -> str | None:
    tail = re.split(r'[.;?!]', text[match.end():match.end()+180], maxsplit=1)[0]
    # A symbol immediately qualifying this locator, never one qualifying a
    # different locator later in the sentence.
    next_loc = _LOC.search(tail)
    immediate = tail[:next_loc.start()] if next_loc else tail
    named = _SYMBOL.search(immediate)
    if named:
        prefix = normalize_text(immediate[:named.start()])
        if _DOC.search(prefix):
            return normalize_text(named.group())
        return None
    folded = normalize_text(tail)
    if _LOCAL.search(folded):
        # A compact locator list may share the explicit 'của Luật này' suffix.
        without_local = _LOCAL.sub('', folded)
        if _DOC.search(without_local):
            return None
        return normalize_text(symbol) if symbol else None
    if _DOC.search(folded):
        return None  # named external law without its official symbol
    return None


def _hints(match: re.Match) -> set[str]:
    values = {'dieu '+match['article'].casefold()}
    if match['clause']:
        values.add('khoan '+match['clause'].casefold())
    if match['point']:
        values.add('diem '+normalize_text(match['point']))
    return values


def probe_referred_location(claim: Any, chunk: dict, query: str) -> dict:
    """Resolve only an exact query target/document against a trusted body span."""
    hints = set(claim.legal_location_hints)
    symbol = str(chunk.get('official_symbol') or '')
    body = next((chunk.get(k) for k in ('text', 'content', 'excerpt')
                 if isinstance(chunk.get(k), str) and chunk[k].strip()), '')
    result = {'version': VERSION, 'target_resolved': False, 'may_override_guard': False,
              'semantic_support_verified': False, 'references': []}
    if not hints or not symbol or not body:
        return result
    targets = set()
    for m in _LOC.finditer(claim.text_span):
        if _hints(m) != hints:
            continue
        target = _scope(claim.text_span, m, symbol, query=True)
        if target:
            targets.add(target)
    # Elliptical query target inherits only an EXACT document title or symbol,
    # not a presumed corpus domain or a model's invented document identity.
    if not targets:
        title = str(chunk.get('title') or '').strip()
        title = re.sub(r'\s*-\s*phần\s*[12]\s*$', '', title, flags=re.I)
        q = normalize_text(query)
        folded_title = normalize_text(title)
        if (' '+normalize_text(symbol)+' ') in (' '+q+' ') or (len(title.split()) >= 3 and (' '+folded_title+' ') in (' '+q+' ')):
            # If the claim explicitly names another document without a symbol,
            # it must not inherit the parent document.
            explicit_other = any(_DOC.search(normalize_text(claim.text_span[m.end():]))
                                 and not _LOCAL.search(normalize_text(claim.text_span[m.end():]))
                                 and not (len(title.split()) >= 3 and folded_title in normalize_text(claim.text_span[m.end():]))
                                 for m in _LOC.finditer(claim.text_span))
            if not explicit_other:
                targets.add(normalize_text(symbol))
    if len(targets) != 1:
        return result
    target = next(iter(targets))
    for m in _LOC.finditer(body):
        if _hints(m) != hints or _scope(body, m, symbol) != target:
            continue
        result['references'].append({'source_start': m.start(), 'source_end': m.end(),
                                     'source_span': m.group(), 'target_symbol': target,
                                     'target_hints': sorted(hints)})
    result['target_resolved'] = bool(result['references'])
    return result
