"""Corpus-wide alias resolution at a trusted server boundary, not model input.

Caller must build this from the complete pinned authoritative corpus. A hash
identifies inputs; it does not make an arbitrary frontend corpus authoritative.
Ambiguous initials remain unresolved. Different source parts of one document
may share a symbol and normalized title, but different documents may not.
"""
from dataclasses import dataclass
import re
import unicodedata

VERSION = 'corpus-document-alias-index-v1'


def norm(text):
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


@dataclass(frozen=True)
class PinnedDocumentAliases:
    corpus_sha256: str
    corpus_count: int
    # Immutable alias -> set of (full normalized title, official symbol).
    rows: tuple

    def resolves(self, alias, title, symbol):
        if not all(isinstance(v, str) for v in (alias, title, symbol)):
            return False
        index = dict(self.rows)
        title = re.sub(r' - phần \d+$', '', title, flags=re.I)
        return index.get(norm(alias)) == ((norm(title), symbol),)


def build_document_aliases(chunks, *, corpus_sha256):
    if (not isinstance(chunks, list) or not 1 <= len(chunks) <= 20000
            or not isinstance(corpus_sha256, str) or not re.fullmatch(r'[a-f0-9]{64}', corpus_sha256)):
        raise ValueError('alias_corpus_contract')
    aliases = {}
    for c in chunks:
        if not isinstance(c, dict):
            raise ValueError('alias_corpus_shape')
        title, symbol = c.get('title'), c.get('official_symbol')
        if not isinstance(title, str) or not isinstance(symbol, str) or len(title) > 1000:
            continue
        year = re.fullmatch(r'\d+/(\d{4})/QH\d+', symbol)
        if not year or not title.startswith('Luật '):
            continue
        title = re.sub(r' - phần \d+$', '', title, flags=re.I)
        identity = (norm(title), symbol)
        words = re.findall(r'[^\W\d_]+', title[5:], re.UNICODE)
        if not words:
            continue
        acronym = ''.join(w[0] for w in words)
        for name in (title, title + ' ' + year[1], 'Luật ' + acronym, 'Luật ' + acronym + ' ' + year[1]):
            aliases.setdefault(norm(name), set()).add(identity)
    return PinnedDocumentAliases(corpus_sha256, len(chunks),
        tuple(sorted((name, tuple(sorted(identities))) for name, identities in aliases.items())))
