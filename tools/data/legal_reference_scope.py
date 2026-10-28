"""Resolve explicit document scope before conservative host-article fallback.

This produces source dependency candidates, not legal interpretation. Unknown
named documents are unresolved; callers must quarantine their source nodes.
"""
from __future__ import annotations

import re

ARTICLE = re.compile(r'Điều\s+(\d+)\b', re.I)
SYMBOL = re.compile(r'\d{1,3}/\d{4}/(?:TT-[A-ZĐ]+|NĐ-CP|QH\d+|QĐ-TTg)', re.I)
DOC_START = re.compile(r'^\s*(?:của\s+)?(Luật|Thông tư|Nghị định)\b', re.I)
SAME_DOC = re.compile(r'^\s*(?:của\s+)?(?:Luật|Thông tư|Nghị định|văn bản)\s+này\b', re.I)


def resolve_article_references(text: str, host_doc: str, symbols: dict[str,str], *,
                               enclosing_target_doc: str | None = None) -> list[dict]:
    refs=[]
    for match in ARTICLE.finditer(text):
        raw_tail=text[match.end():match.end()+180]
        grouped=bool(re.match(r'^\s*(?:,|và)\s*Điều\s+\d+',raw_tail,re.I))
        tail=raw_tail
        # Never let a later article or sentence supply the document of this one.
        tail=re.split(r'[.;:“”]|\bĐiều\s+\d+',tail,maxsplit=1,flags=re.I)[0]
        same=bool(SAME_DOC.match(tail))
        named=DOC_START.match(tail)
        symbol=SYMBOL.search(tail) if named and not same else None
        scope='conservative_host_document'
        target=enclosing_target_doc or host_doc
        if enclosing_target_doc:scope='enclosing_amendment_target'
        if grouped:
            # A trailing document may govern every member of the list. Until
            # that group is resolved as a whole, never guess the first is host.
            target=None
            scope='unresolved_group_reference'
        elif same:
            # "Luật này" inside an amendment still refers to the enclosing
            # amended document when that target has been verified by caller.
            scope='enclosing_amendment_target' if enclosing_target_doc else 'explicit_host_document'
        elif named:
            target=symbols.get(symbol.group().casefold()) if symbol else None
            scope=('explicit_foreign_document' if target else 'external_document') if symbol else 'unresolved_document_scope'
        refs.append({'article_number':match.group(1),'quote':match.group(),
                     'scope':scope,'target_symbol':symbol.group() if symbol else None,
                     'target_family':target+'::dieu_'+match.group(1) if target else None,
                     'reference_context':text[match.start():match.end()+len(tail)]})
    return refs
