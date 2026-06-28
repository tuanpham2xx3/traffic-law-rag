"""Build a small static HTML reader for Markdown files under docs/.

This intentionally uses only the Python standard library so the docs can be
rebuilt on a fresh checkout without installing extra packages.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
OUT_DIR = DOCS_DIR / "generated" / "html"
EXCLUDED_DIRS = {"generated"}


@dataclass(frozen=True)
class DocPage:
    source: Path
    slug: str
    title: str
    category: str
    summary: str

    @property
    def output_name(self) -> str:
        return f"{self.slug}.html"

    @property
    def source_label(self) -> str:
        return self.source.relative_to(DOCS_DIR).as_posix()


CATEGORIES: list[tuple[str, str]] = [
    ("00-overview", "Overview"),
    ("01-architecture", "Architecture"),
    ("02-security", "Security"),
    ("03-corpus-data", "Corpus and data"),
    ("04-research-eval", "Research and evaluation"),
    ("05-phase-plans", "Phase plans"),
    ("06-campaigns", "Campaigns"),
    ("07-production", "Production"),
    ("08-reference", "Reference"),
]


def slugify(path: Path) -> str:
    text = path.stem.lower()
    text = re.sub(r"[^\w]+", "-", text, flags=re.UNICODE)
    text = text.strip("-")
    if text:
        return text
    return "doc-" + str(abs(hash(path.name)))


def classify(path: Path) -> str:
    try:
        first_part = path.relative_to(DOCS_DIR).parts[0]
    except ValueError:
        first_part = path.parent.name
    for folder, label in CATEGORIES:
        if first_part == folder:
            return label
    return "Other"


def strip_front_matter(text: str) -> str:
    if not text.startswith("---\n"):
        return text
    end = text.find("\n---", 4)
    if end == -1:
        return text
    return text[end + 4 :].lstrip()


def first_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        match = re.match(r"^#\s+(.+)$", line.strip())
        if match:
            return re.sub(r"`([^`]+)`", r"\1", match.group(1)).strip()
    return fallback


def first_summary(text: str) -> str:
    cleaned = strip_front_matter(text)
    for line in cleaned.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("|") or line.startswith("---"):
            continue
        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
        line = re.sub(r"[*_`>#-]", "", line).strip()
        if line:
            return line[:180]
    return "Markdown document in the docs tree."


def inline_md(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def render_table(lines: list[str]) -> str:
    rows = []
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        rows.append(cells)
    if not rows:
        return ""
    out = ['<div class="table-wrap"><table>']
    for idx, row in enumerate(rows):
        tag = "th" if idx == 0 else "td"
        out.append("<tr>" + "".join(f"<{tag}>{inline_md(c)}</{tag}>" for c in row) + "</tr>")
    out.append("</table></div>")
    return "\n".join(out)


def render_markdown(text: str) -> str:
    text = strip_front_matter(text)
    lines = text.splitlines()
    out: list[str] = []
    paragraph: list[str] = []
    list_items: list[str] = []
    table_lines: list[str] = []
    code_lines: list[str] = []
    in_code = False

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            out.append("<p>" + inline_md(" ".join(paragraph)) + "</p>")
            paragraph = []

    def flush_list() -> None:
        nonlocal list_items
        if list_items:
            out.append("<ul>" + "".join(f"<li>{inline_md(i)}</li>" for i in list_items) + "</ul>")
            list_items = []

    def flush_table() -> None:
        nonlocal table_lines
        if table_lines:
            out.append(render_table(table_lines))
            table_lines = []

    def flush_code() -> None:
        nonlocal code_lines
        out.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
        code_lines = []

    for raw in lines:
        line = raw.rstrip()
        if line.startswith("```"):
            if in_code:
                flush_code()
                in_code = False
            else:
                flush_paragraph()
                flush_list()
                flush_table()
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
            continue
        if line.startswith("|") and line.endswith("|"):
            flush_paragraph()
            flush_list()
            table_lines.append(line)
            continue
        flush_table()
        if not line.strip():
            flush_paragraph()
            flush_list()
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading:
            flush_paragraph()
            flush_list()
            level = len(heading.group(1))
            title = inline_md(heading.group(2).strip())
            anchor = re.sub(r"[^a-z0-9]+", "-", heading.group(2).lower()).strip("-")
            out.append(f'<h{level} id="{anchor}">{title}</h{level}>')
            continue
        if line.strip() == "---":
            flush_paragraph()
            flush_list()
            out.append("<hr>")
            continue
        bullet = re.match(r"^\s*[-*]\s+(.+)$", line)
        if bullet:
            flush_paragraph()
            list_items.append(bullet.group(1).strip())
            continue
        paragraph.append(line.strip())

    flush_table()
    flush_paragraph()
    flush_list()
    if in_code:
        flush_code()
    return "\n".join(out)


STYLE = """
:root {
  color-scheme: light;
  --bg: #f7f8fa;
  --panel: #ffffff;
  --ink: #1d232b;
  --muted: #657080;
  --line: #d9dee7;
  --accent: #0f766e;
  --accent-2: #8a5a00;
  --code: #f1f5f9;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  line-height: 1.6;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.shell { display: grid; grid-template-columns: 300px minmax(0, 1fr); min-height: 100vh; }
.sidebar {
  position: sticky;
  top: 0;
  height: 100vh;
  overflow: auto;
  border-right: 1px solid var(--line);
  background: #eef2f6;
  padding: 24px 18px;
}
.brand { font-size: 18px; font-weight: 750; margin: 0 0 4px; }
.subtle { color: var(--muted); font-size: 13px; margin: 0 0 20px; }
.nav-group { margin: 18px 0; }
.nav-title { color: var(--accent-2); font-size: 12px; font-weight: 750; text-transform: uppercase; letter-spacing: 0; margin: 0 0 8px; }
.nav-link { display: block; padding: 7px 8px; border-radius: 6px; color: var(--ink); font-size: 14px; }
.nav-link:hover { background: #ffffff; text-decoration: none; }
.content { padding: 34px clamp(22px, 5vw, 70px); max-width: 1180px; width: 100%; }
.hero, article {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: clamp(22px, 4vw, 42px);
}
.hero { margin-bottom: 24px; }
h1, h2, h3 { line-height: 1.25; letter-spacing: 0; }
h1 { font-size: 32px; margin: 0 0 12px; }
h2 { font-size: 24px; border-top: 1px solid var(--line); padding-top: 24px; margin-top: 32px; }
h3 { font-size: 18px; margin-top: 24px; }
p { margin: 12px 0; }
code { background: var(--code); border: 1px solid #e2e8f0; border-radius: 4px; padding: 1px 4px; font-size: .92em; }
pre { background: #0f172a; color: #e2e8f0; border-radius: 8px; padding: 16px; overflow: auto; }
pre code { background: transparent; border: 0; color: inherit; padding: 0; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }
.card { border: 1px solid var(--line); border-radius: 8px; background: #fff; padding: 16px; }
.card h3 { margin: 0 0 8px; font-size: 16px; }
.card p { color: var(--muted); font-size: 14px; margin: 0 0 12px; }
.meta { color: var(--muted); font-size: 13px; }
.table-wrap { overflow-x: auto; margin: 18px 0; border: 1px solid var(--line); border-radius: 8px; }
table { border-collapse: collapse; min-width: 680px; width: 100%; font-size: 14px; }
th, td { border-bottom: 1px solid var(--line); padding: 9px 10px; vertical-align: top; text-align: left; }
th { background: #f1f5f9; font-weight: 700; }
tr:last-child td { border-bottom: 0; }
ul { padding-left: 22px; }
blockquote { margin: 16px 0; padding: 10px 14px; border-left: 4px solid var(--accent); background: #eefaf7; }
.topline { display: flex; justify-content: space-between; gap: 16px; align-items: baseline; margin-bottom: 18px; }
@media (max-width: 820px) {
  .shell { display: block; }
  .sidebar { position: relative; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
  .content { padding: 20px; }
}
"""


def ordered_categories() -> list[str]:
    return [label for _, label in CATEGORIES] + ["Other"]


def page_shell(title: str, body: str, pages: list[DocPage], current: str | None = None) -> str:
    grouped: dict[str, list[DocPage]] = {}
    for page in pages:
        grouped.setdefault(page.category, []).append(page)
    nav = ['<a class="nav-link" href="index.html">Overview</a>']
    for category in ordered_categories():
        docs = grouped.get(category)
        if not docs:
            continue
        nav.append(f'<div class="nav-group"><p class="nav-title">{html.escape(category)}</p>')
        for doc in docs:
            active = ' style="background:#fff;font-weight:700"' if doc.slug == current else ""
            nav.append(f'<a class="nav-link" href="{doc.output_name}"{active}>{html.escape(doc.title)}</a>')
        nav.append("</div>")
    return f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>{STYLE}</style>
</head>
<body>
  <div class="shell">
    <aside class="sidebar">
      <p class="brand">Traffic-RAG Docs</p>
      <p class="subtle">Static HTML index generated from Markdown files under <code>docs/</code>.</p>
      {''.join(nav)}
    </aside>
    <main class="content">{body}</main>
  </div>
</body>
</html>
"""


def build_pages() -> list[DocPage]:
    pages = []
    for source in sorted(DOCS_DIR.rglob("*.md")):
        rel_parts = source.relative_to(DOCS_DIR).parts
        if rel_parts and rel_parts[0] in EXCLUDED_DIRS:
            continue
        text = source.read_text(encoding="utf-8")
        pages.append(
            DocPage(
                source=source,
                slug=slugify(source),
                title=first_title(text, source.stem),
                category=classify(source),
                summary=first_summary(text),
            )
        )
    return pages


def build_index(pages: list[DocPage]) -> str:
    grouped: dict[str, list[DocPage]] = {}
    for page in pages:
        grouped.setdefault(page.category, []).append(page)
    sections = []
    for category in ordered_categories():
        docs = grouped.get(category)
        if not docs:
            continue
        cards = []
        for doc in docs:
            cards.append(
                f"""<section class="card">
  <h3><a href="{doc.output_name}">{html.escape(doc.title)}</a></h3>
  <p>{html.escape(doc.summary)}</p>
  <div class="meta">{html.escape(doc.source_label)}</div>
</section>"""
            )
        sections.append(f'<h2>{html.escape(category)}</h2><div class="cards">{"".join(cards)}</div>')
    body = f"""<section class="hero">
  <div class="topline">
    <div>
      <h1>Traffic-RAG Docs Index</h1>
      <p>This page renders Markdown files under <code>docs/</code> into a lightweight HTML reader grouped by folder.</p>
    </div>
    <div class="meta">{len(pages)} Markdown files</div>
  </div>
</section>
{''.join(sections)}
"""
    return page_shell("Traffic-RAG Docs", body, pages)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pages = build_pages()
    (OUT_DIR / "index.html").write_text(build_index(pages), encoding="utf-8")
    for page in pages:
        text = page.source.read_text(encoding="utf-8")
        body = f"""<article>
  <div class="topline">
    <div>
      <h1>{html.escape(page.title)}</h1>
      <p class="meta">Source: <code>{html.escape(page.source_label)}</code> - Group: {html.escape(page.category)}</p>
    </div>
    <a href="index.html">Back to index</a>
  </div>
  {render_markdown(text)}
</article>"""
        (OUT_DIR / page.output_name).write_text(page_shell(page.title, body, pages, page.slug), encoding="utf-8")


if __name__ == "__main__":
    main()
