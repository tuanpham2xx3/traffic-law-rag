"""Hierarchical legal-document splitter for Traffic-RAG corpus v1."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.parser import BodyBlock, body_blocks_with_pages, parse_markdown_file
from traffic_corpus.chunking.schema import ArticlePath, Chunk, ChunkStats, implements_laws_for, topics_for


RE_CHAPTER = re.compile(r"^#\s+(Chương|Phần)\s+(.+)$", re.I)
RE_SECTION = re.compile(r"^###\s+Mục\s+(\d+)\b(.*)$", re.I)
RE_ARTICLE = re.compile(r"^(?:##\s+|[_\-\s]*)(Điều\s+(\d+)\.\s+.+)$", re.I)
RE_CLAUSE = re.compile(r"^(\d+)[\.\)]\s+")
RE_POINT = re.compile(r"^([a-zđ])\)\s+", re.I)
RE_TABLE_CAPTION = re.compile(r"^\*\*((?:Bảng|Phụ lục|Biểu|Hình)\s+[^*]+)\*\*", re.I)

# OCR fallback can strip or distort Vietnamese diacritics in newly published
# scanned PDFs. Keep the legacy patterns above for stable existing chunks, then
# widen heading recognition for ASCII/OCR variants.
RE_CHAPTER = re.compile(r"^(?:#\s+)?(?:Chương|Phần|ChÆ°Æ¡ng|Pháº§n|Chuong|Phan)\s+(.+)$", re.I)
RE_SECTION = re.compile(r"^(?:###\s+)?(?:Mục|Má»¥c|Muc)\s+(\d+)\b(.*)$", re.I)
RE_ARTICLE = re.compile(r"^(?:##\s+|[_\-\s]*)((?:Äiá»u|Điều|Dieu|Diéu|DIEU)\s+(\d+)[\.,]\s+.+)$", re.I)

RE_ARTICLE_NO = re.compile(r"(?:Điều|Dieu|Diéu|DIEU|Äiá»u|Ã„ÂiÃ¡Â»Âu)\s+(\d+)", re.I)

ARTICLE_WORD = (
    r"\u0110i\u1ec1u|\u0110iu|\u00d0iu|Diu|Dieu|DIEU|Di\u00e9u|"
    r"\u00c4\u0090i\u00e1\u00bb\u0081u|"
    r"\u00c3\u0084\u00c2\u0090i\u00c3\u00a1\u00c2\u00bb\u00c2\u0081u"
)
# A bare comma after an article number commonly begins a cross-reference
# continued across a page. Comma OCR headings require explicit Markdown ##.
RE_ARTICLE = re.compile(
    rf"^(?![_\-\s]*(?:{ARTICLE_WORD})\s+\d+,\s)(?:##\s+|[_\-\s]*)((?:{ARTICLE_WORD})\s+(\d+)[\.,]\s+.+)$",
    re.I,
)
RE_ARTICLE_NO = re.compile(rf"(?:{ARTICLE_WORD})\s+(\d+)", re.I)
RE_APPENDIX = re.compile(r"^(?:#{1,6}\s*)?Ph\u1ee5 l\u1ee5c\s+([IVXLCDM]+|\d+)\b", re.I)

RE_CHAPTER = re.compile(
    r"^(?:#\s+)?(?:Chương|Phần|ChÆ°Æ¡ng|Pháº§n|Chuong|Phan)\s+((?:[IVXLCDM]+|\d+)(?:\s+.*)?)$", re.I
)
RE_CHAPTER_REFERENCE = re.compile(
    r"^#*\s*(?:Chương|Phần|Chuong|Phan)\s+(?:[IVXLCDM]+|\d+)\s+(?:của|này|và|được|quy định tại)\b", re.I
)

ARTICLE_WORD_LIMIT = 900
CLAUSE_WORD_LIMIT = 500
PARAGRAPH_WORD_LIMIT = 350


@dataclass
class ArticleSegment:
    article_heading: str
    article_no: str | None
    chapter: str | None
    section: str | None
    blocks: list[BodyBlock] = field(default_factory=list)
    appendix: str | None = None


def _word_count(text: str) -> int:
    return len(re.findall(r"\w+", text, flags=re.UNICODE))


def _ascii_slug(text: str) -> str:
    text = text.replace("đ", "dd").replace("Đ", "DD")
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", ascii_text.lower()).strip("_")


def _hash(doc_id: str, path: ArticlePath, text: str) -> str:
    payload = json.dumps(
        {"doc_id": doc_id, "article_path": path.as_dict(), "text": text},
        ensure_ascii=False,
        sort_keys=True,
    )
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _enrich(meta: dict[str, Any], path: ArticlePath, text: str) -> str:
    doc_id = str(meta.get("doc_id") or "")
    symbol = str(meta.get("official_symbol") or doc_id)
    title = str(meta.get("title") or "")
    location_bits = [
        path.chapter,
        path.section,
        path.article,
        path.appendix,
        path.clause and f"Khoản {path.clause}",
        path.point and f"Điểm {path.point}",
        path.table,
    ]
    location = " / ".join(str(v) for v in location_bits if v)
    metadata = " | ".join(v for v in [doc_id, symbol, title, location] if v)
    return metadata + "\n" + text.strip()


def _chunk_id(doc_id: str, path: ArticlePath, ordinal: int) -> str:
    parts = [doc_id]
    if path.article:
        article_no = re.search(r"\d+", path.article)
        parts.append(f"dieu_{article_no.group(0) if article_no else _ascii_slug(path.article)}")
    elif path.appendix:
        appendix_no = re.search(
            r"(?:ph\u1ee5\s+l\u1ee5c\s+)?([IVXLCDM]+|\d+)", path.appendix, re.I
        )
        parts.append(
            f"phu_luc_{appendix_no.group(1).lower() if appendix_no else _ascii_slug(path.appendix)}"
        )
    if path.clause:
        parts.append(f"khoan_{_ascii_slug(path.clause)}")
    if path.point:
        parts.append(f"diem_{_ascii_slug(path.point)}")
    if path.table:
        parts.append(_ascii_slug(path.table))
    if not any([path.article, path.appendix, path.clause, path.point, path.table]):
        parts.append("section_or_paragraph")
    parts.append(f"{ordinal:04d}")
    return "::".join(parts)


def _make_chunk(
    *,
    meta: dict[str, Any],
    source_md: Path,
    path: ArticlePath,
    heading_chain: list[str],
    level: str,
    text: str,
    ordinal: int,
    page_start: int | None = None,
    page_end: int | None = None,
) -> Chunk:
    doc_id = str(meta.get("doc_id") or source_md.parent.name)
    clean_text = text.strip()
    return Chunk(
        chunk_id=_chunk_id(doc_id, path, ordinal),
        doc_id=doc_id,
        official_symbol=meta.get("official_symbol"),
        title=meta.get("title"),
        source_md=str(source_md.as_posix()),
        article_path=path,
        level=level,
        heading_chain=heading_chain,
        topics=topics_for(doc_id),
        implements_laws=implements_laws_for(doc_id),
        text=clean_text,
        enriched_text=_enrich(meta, path, clean_text),
        content_hash=_hash(doc_id, path, clean_text),
        extract_method=meta.get("extract_method"),
        page_start=page_start,
        page_end=page_end,
    )


def _split_long_text(text: str, limit: int = PARAGRAPH_WORD_LIMIT) -> list[str]:
    words = text.split()
    if len(words) <= limit:
        return [text]
    out: list[str] = []
    for i in range(0, len(words), limit):
        out.append(" ".join(words[i : i + limit]))
    return out


def _table_name(block: str) -> str | None:
    first = block.splitlines()[0].strip() if block.splitlines() else ""
    match = RE_TABLE_CAPTION.match(first)
    return match.group(1).strip() if match else None


def _block_text(block: BodyBlock | str) -> str:
    return block.text if isinstance(block, BodyBlock) else str(block)


def _join_blocks(blocks: list[BodyBlock]) -> str:
    return "\n\n".join(_block_text(block) for block in blocks)


def _page_span(blocks: list[BodyBlock]) -> tuple[int | None, int | None]:
    pages = [
        page
        for block in blocks
        for page in (block.page_start, block.page_end)
        if page is not None
    ]
    if not pages:
        return None, None
    return min(pages), max(pages)


def _split_by_pattern(blocks: list[BodyBlock], pattern: re.Pattern[str]) -> list[tuple[str | None, list[BodyBlock]]]:
    groups: list[tuple[str | None, list[BodyBlock]]] = []
    current_key: str | None = None
    current_blocks: list[BodyBlock] = []
    for block in blocks:
        first = _block_text(block).splitlines()[0].strip()
        match = pattern.match(first)
        if match:
            if current_blocks:
                groups.append((current_key, current_blocks))
            current_key = match.group(1)
            current_blocks = [block]
        else:
            current_blocks.append(block)
    if current_blocks:
        groups.append((current_key, current_blocks))
    return groups


def _chunks_for_article(
    segment: ArticleSegment,
    *,
    meta: dict[str, Any],
    source_md: Path,
    start_ordinal: int,
) -> tuple[list[Chunk], int]:
    if segment.appendix:
        return _chunks_for_appendix(
            segment, meta=meta, source_md=source_md, start_ordinal=start_ordinal
        )
    chunks: list[Chunk] = []
    ordinal = start_ordinal
    heading_chain = [h for h in [segment.chapter, segment.section, segment.article_heading] if h]
    base_path = ArticlePath(chapter=segment.chapter, section=segment.section, article=f"Điều {segment.article_no}")
    clause_groups = _split_by_pattern(segment.blocks, RE_CLAUSE)
    has_clause = any(key for key, _ in clause_groups)
    if not has_clause:
        # Emit compact articles whole, but keep tables as own chunks for lookup/debug.
        text = _join_blocks(segment.blocks)
        table = _table_name(text)
        path = ArticlePath(**base_path.as_dict())
        path.table = table
        level = "table" if table else "article"
        page_start, page_end = _page_span(segment.blocks)
        chunks.append(_make_chunk(meta=meta, source_md=source_md, path=path, heading_chain=heading_chain, level=level, text=text, ordinal=ordinal, page_start=page_start, page_end=page_end))
        return chunks, ordinal + 1

    for clause_no, clause_blocks in clause_groups:
        if clause_no is None:
            page_start, page_end = _page_span(clause_blocks)
            for part in _split_long_text(_join_blocks(clause_blocks)):
                chunks.append(_make_chunk(meta=meta, source_md=source_md, path=base_path, heading_chain=heading_chain, level="section_or_paragraph", text=part, ordinal=ordinal, page_start=page_start, page_end=page_end))
                ordinal += 1
            continue
        point_groups = _split_by_pattern(clause_blocks, RE_POINT)
        has_point = any(key for key, _ in point_groups)
        clause_text = _join_blocks(clause_blocks)
        if not has_point:
            path = ArticlePath(**base_path.as_dict())
            path.clause = clause_no
            table = _table_name(clause_text)
            path.table = table
            level = "table" if table else "clause"
            page_start, page_end = _page_span(clause_blocks)
            chunks.append(_make_chunk(meta=meta, source_md=source_md, path=path, heading_chain=heading_chain, level=level, text=clause_text, ordinal=ordinal, page_start=page_start, page_end=page_end))
            ordinal += 1
            continue
        clause_intro: list[BodyBlock] = []
        for point, point_blocks in point_groups:
            if point is None:
                clause_intro.extend(point_blocks)
                continue
            path = ArticlePath(**base_path.as_dict())
            path.clause = clause_no
            path.point = point.lower()
            text_blocks = clause_intro + point_blocks
            text = _join_blocks(text_blocks)
            table = _table_name(text)
            path.table = table
            level = "table" if table else "point"
            page_start, page_end = _page_span(text_blocks)
            chunks.append(_make_chunk(meta=meta, source_md=source_md, path=path, heading_chain=heading_chain, level=level, text=text, ordinal=ordinal, page_start=page_start, page_end=page_end))
            ordinal += 1
    return chunks, ordinal


def _chunks_for_appendix(
    segment: ArticleSegment,
    *,
    meta: dict[str, Any],
    source_md: Path,
    start_ordinal: int,
) -> tuple[list[Chunk], int]:
    """Keep appendix blocks under their own source family and page span."""
    chunks: list[Chunk] = []
    ordinal = start_ordinal
    appendix_path = ArticlePath(
        chapter=segment.chapter,
        section=segment.section,
        appendix=segment.appendix,
    )
    heading_chain = [
        value for value in (segment.chapter, segment.section, segment.article_heading)
        if value
    ]
    if segment.blocks:
        title_lines = _block_text(segment.blocks[0]).splitlines()[1:]
        heading_chain.extend(title_lines[:2])
    else:
        title_lines = []

    pending_note_heading: BodyBlock | None = None
    for index, block in enumerate(segment.blocks):
        text = _block_text(block).strip()
        path = ArticlePath(**appendix_path.as_dict())
        if index == 0:
            level = "appendix_header"
            output_text = text
        elif re.match(r"^Ghi\s+chú\s*:\s*$", text.splitlines()[0], re.I):
            pending_note_heading = block
            continue
        else:
            first = text.splitlines()[0].strip() if text else ""
            if pending_note_heading and RE_CLAUSE.match(first):
                output_text = _join_blocks([pending_note_heading, block])
                level = "appendix_note"
            else:
                output_text = text
                if any(line.lstrip().startswith("|") for line in text.splitlines()):
                    level = "table"
                    path.table = _table_name(text) or (title_lines[0] if title_lines else "Appendix table")
                else:
                    level = "appendix"
        chunks.append(
            _make_chunk(
                meta=meta,
                source_md=source_md,
                path=path,
                heading_chain=heading_chain,
                level=level,
                text=output_text,
                ordinal=ordinal,
                page_start=block.page_start,
                page_end=block.page_end,
            )
        )
        ordinal += 1

    if pending_note_heading:
        chunks.append(
            _make_chunk(
                meta=meta,
                source_md=source_md,
                path=ArticlePath(**appendix_path.as_dict()),
                heading_chain=heading_chain,
                level="appendix_note_heading",
                text=_block_text(pending_note_heading),
                ordinal=ordinal,
                page_start=pending_note_heading.page_start,
                page_end=pending_note_heading.page_end,
            )
        )
        ordinal += 1
    return chunks, ordinal


def chunk_markdown_file(path: Path, *, repo_root: Path | None = None) -> tuple[list[Chunk], list[str], int]:
    parsed = parse_markdown_file(path)
    blocks = body_blocks_with_pages(parsed.body)
    warnings: list[str] = []
    segments: list[ArticleSegment] = []
    preamble: list[BodyBlock] = []
    current: ArticleSegment | None = None
    chapter: str | None = None
    section: str | None = None
    for block in blocks:
        first = _block_text(block).splitlines()[0].strip()
        chapter_match = RE_CHAPTER.match(first)
        section_match = RE_SECTION.match(first)
        article_match = RE_ARTICLE.match(first)
        appendix_match = RE_APPENDIX.match(first)
        if chapter_match and not RE_CHAPTER_REFERENCE.match(first):
            chapter = first.lstrip("# ").strip()
            section = None
            continue
        if section_match:
            section = first.lstrip("# ").strip()
            continue
        if appendix_match:
            if current is not None:
                segments.append(current)
            appendix_heading = first.lstrip("# ").strip()
            appendix_number = appendix_match.group(1).upper()
            current = ArticleSegment(
                article_heading=appendix_heading,
                article_no=None,
                chapter=chapter,
                section=section,
                blocks=[block],
                appendix=f"Phụ lục {appendix_number}",
            )
            continue
        if article_match:
            if current is not None:
                segments.append(current)
            article_heading = article_match.group(1).strip()
            article_no_match = RE_ARTICLE_NO.search(article_heading)
            if article_no_match is None:
                preamble.append(block)
                continue
            current = ArticleSegment(
                article_heading=article_heading,
                article_no=article_no_match.group(1),
                chapter=chapter,
                section=section,
                blocks=[block],
            )
            continue
        if current is None:
            preamble.append(block)
        else:
            current.blocks.append(block)
    if current is not None:
        segments.append(current)

    source_for_chunk = path
    if repo_root:
        try:
            source_for_chunk = path.resolve().relative_to(repo_root.resolve())
        except ValueError:
            source_for_chunk = path

    chunks: list[Chunk] = []
    ordinal = 1
    if preamble:
        warnings.append(f"{path}:preamble_without_article")
        meta = parsed.metadata
        path_obj = ArticlePath()
        chunks.append(
            _make_chunk(
                meta=meta,
                source_md=source_for_chunk,
                path=path_obj,
                heading_chain=[],
                level="section_or_paragraph",
                text=_join_blocks(preamble),
                ordinal=ordinal,
                page_start=_page_span(preamble)[0],
                page_end=_page_span(preamble)[1],
            )
        )
        ordinal += 1
    for segment in segments:
        article_chunks, ordinal = _chunks_for_article(segment, meta=parsed.metadata, source_md=source_for_chunk, start_ordinal=ordinal)
        chunks.extend(article_chunks)
    article_count = sum(segment.article_no is not None for segment in segments)
    if not segments:
        warnings.append(f"{path}:no_articles_found")
    return chunks, warnings, article_count


def write_jsonl(path: Path, chunks: list[Chunk]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk.as_dict(), ensure_ascii=False, sort_keys=True) + "\n")
