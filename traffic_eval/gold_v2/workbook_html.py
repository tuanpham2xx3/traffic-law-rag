"""Render the Gold v2 human approval CSV as a readable HTML review file."""

from __future__ import annotations

import csv
import html
import argparse
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "evals" / "gold" / "human-approval-workbook.csv"
HTML_PATH = ROOT / "evals" / "gold" / "human-approval-workbook.html"


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def badge(value: str, kind: str = "") -> str:
    text = value or "pending"
    cls = f"badge {kind} {text.lower().replace('_', '-')}"
    return f'<span class="{esc(cls)}">{esc(text)}</span>'


def split_values(rows: list[dict[str, str]], key: str) -> list[str]:
    return sorted({row.get(key, "") for row in rows if row.get(key, "")})


def render_options(values: list[str]) -> str:
    return "\n".join(f'<option value="{esc(value)}">{esc(value)}</option>' for value in values)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, default=CSV_PATH)
    parser.add_argument("--html", type=Path, default=HTML_PATH)
    args = parser.parse_args()

    csv_path = args.csv.resolve()
    try:
        csv_label = str(csv_path.relative_to(ROOT))
    except ValueError:
        csv_label = str(csv_path)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    by_split = Counter(row["split"] for row in rows)
    by_domain = Counter(row["domain"] for row in rows)
    by_reasoning = Counter(row["reasoning_type"] for row in rows)
    pending = sum(1 for row in rows if not row.get("decision"))
    passed_a3_a4 = sum(
        1
        for row in rows
        if row.get("a3_status") == "passed" and row.get("a4_status") == "passed"
    )

    cards = []
    for index, row in enumerate(rows, 1):
        decision = row.get("decision") or "pending"
        source_docs = ", ".join(
            part.strip() for part in row.get("expected_doc_ids", "").split("|") if part.strip()
        )
        chunks = ", ".join(
            part.strip() for part in row.get("relevant_chunk_ids", "").split("|") if part.strip()
        )
        cards.append(
            f"""
      <article class="case-card" id="{esc(row['id'])}"
        data-split="{esc(row['split'])}"
        data-domain="{esc(row['domain'])}"
        data-reasoning="{esc(row['reasoning_type'])}"
        data-decision="{esc(decision)}"
        data-text="{esc(' '.join(row.values()).lower())}">
        <div class="case-topline">
          <div>
            <div class="case-index">#{index:03d}</div>
            <h2>{esc(row['id'])}</h2>
          </div>
          <div class="badges">
            {badge(row['split'], 'split')}
            {badge(row['domain'], 'domain')}
            {badge(row['reasoning_type'], 'reasoning')}
            {badge(row['difficulty'], 'difficulty')}
            {badge(row.get('a3_status', ''), 'review')}
            {badge(row.get('a4_status', ''), 'review')}
            {badge(decision, 'decision')}
          </div>
        </div>

        <section class="block question">
          <h3>Câu hỏi</h3>
          <p>{esc(row['question'])}</p>
        </section>

        <section class="block answer">
          <h3>Expected answer</h3>
          <p>{esc(row['expected_answer'])}</p>
        </section>

        <section class="grid">
          <div class="block">
            <h3>Văn bản nguồn</h3>
            <p class="mono">{esc(source_docs)}</p>
          </div>
          <div class="block">
            <h3>Chunk nguồn</h3>
            <p class="mono chunks">{esc(chunks)}</p>
          </div>
        </section>

        <section class="approval-line">
          <div><strong>Decision:</strong> {esc(row.get('decision') or '____')}</div>
          <div><strong>Reviewer:</strong> {esc(row.get('reviewer') or '____')}</div>
          <div><strong>Notes:</strong> {esc(row.get('notes') or '____')}</div>
        </section>
      </article>
"""
        )

    html_text = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Gold v2 Human Approval Workbook</title>
  <style>
    :root {{
      --bg: #f7f3ec;
      --paper: #fffdf8;
      --ink: #231f20;
      --muted: #665f58;
      --line: #ded5c8;
      --accent: #8b3d2f;
      --accent-2: #254f45;
      --ok: #1f7a4d;
      --warn: #9a5b00;
      --shadow: 0 18px 45px rgba(55, 39, 24, .10);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: radial-gradient(circle at top left, #fff7e5, var(--bg) 42%, #efe7dc);
      color: var(--ink);
      font: 15px/1.55 ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    header {{
      padding: 36px clamp(18px, 5vw, 64px) 22px;
      border-bottom: 1px solid var(--line);
    }}
    .eyebrow {{
      color: var(--accent);
      font-weight: 800;
      letter-spacing: .08em;
      text-transform: uppercase;
      font-size: 12px;
    }}
    h1 {{
      margin: 6px 0 8px;
      font-size: clamp(28px, 4vw, 48px);
      line-height: 1.05;
    }}
    .subtitle {{
      max-width: 960px;
      color: var(--muted);
      font-size: 16px;
    }}
    main {{
      padding: 22px clamp(18px, 5vw, 64px) 54px;
    }}
    .summary {{
      display: grid;
      grid-template-columns: repeat(5, minmax(130px, 1fr));
      gap: 12px;
      margin: 0 0 20px;
    }}
    .metric {{
      background: rgba(255,253,248,.82);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 14px 16px;
      box-shadow: var(--shadow);
    }}
    .metric .num {{
      display: block;
      font-size: 26px;
      font-weight: 850;
    }}
    .metric .label {{
      color: var(--muted);
      font-size: 13px;
    }}
    .toolbar {{
      position: sticky;
      top: 0;
      z-index: 5;
      display: grid;
      grid-template-columns: 1.5fr repeat(4, minmax(130px, .7fr));
      gap: 10px;
      align-items: center;
      padding: 12px;
      margin: 0 0 18px;
      background: rgba(247, 243, 236, .92);
      backdrop-filter: blur(12px);
      border: 1px solid var(--line);
      border-radius: 18px;
    }}
    input, select {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 12px;
      background: var(--paper);
      color: var(--ink);
      padding: 10px 12px;
      font: inherit;
      outline-color: var(--accent);
    }}
    .result-count {{
      grid-column: 1 / -1;
      color: var(--muted);
      font-size: 13px;
      padding-left: 4px;
    }}
    .case-card {{
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 20px;
      margin: 0 0 16px;
      box-shadow: var(--shadow);
    }}
    .case-topline {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: flex-start;
      border-bottom: 1px solid var(--line);
      padding-bottom: 14px;
      margin-bottom: 14px;
    }}
    .case-index {{
      color: var(--accent);
      font-weight: 800;
      font-size: 12px;
      letter-spacing: .06em;
    }}
    h2 {{
      margin: 2px 0 0;
      font-size: 18px;
      line-height: 1.25;
      overflow-wrap: anywhere;
    }}
    h3 {{
      margin: 0 0 6px;
      color: var(--accent-2);
      font-size: 13px;
      letter-spacing: .04em;
      text-transform: uppercase;
    }}
    p {{ margin: 0; }}
    .badges {{
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: 6px;
      min-width: 260px;
    }}
    .badge {{
      display: inline-flex;
      align-items: center;
      border-radius: 999px;
      padding: 4px 9px;
      background: #efe6d9;
      color: #453a32;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }}
    .badge.passed {{ background: #dff3e8; color: var(--ok); }}
    .badge.pending {{ background: #fff1cf; color: var(--warn); }}
    .badge.test {{ background: #eadffc; color: #5a3c86; }}
    .badge.validation {{ background: #dceef7; color: #245b72; }}
    .block {{
      background: #fbf6ee;
      border: 1px solid #eadfce;
      border-radius: 16px;
      padding: 13px 14px;
      margin-bottom: 12px;
    }}
    .question p {{
      font-size: 17px;
      font-weight: 720;
    }}
    .answer p {{ color: #332c27; }}
    .grid {{
      display: grid;
      grid-template-columns: minmax(180px, .6fr) minmax(260px, 1.4fr);
      gap: 12px;
    }}
    .mono {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
      overflow-wrap: anywhere;
      color: #3d3630;
    }}
    .chunks {{ max-height: 94px; overflow: auto; }}
    .approval-line {{
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
      color: var(--muted);
      font-size: 14px;
    }}
    .approval-line div {{
      border: 1px dashed #cdbfae;
      border-radius: 12px;
      padding: 9px 10px;
      background: #fffaf1;
    }}
    .hidden {{ display: none; }}
    .breakdown {{
      margin: 12px 0 22px;
      color: var(--muted);
      font-size: 13px;
    }}
    @media (max-width: 980px) {{
      .summary, .toolbar, .grid, .approval-line {{
        grid-template-columns: 1fr;
      }}
      .case-topline {{ flex-direction: column; }}
      .badges {{ justify-content: flex-start; min-width: 0; }}
    }}
    @media print {{
      body {{ background: white; }}
      .toolbar {{ display: none; }}
      .case-card {{ break-inside: avoid; box-shadow: none; }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="eyebrow">Traffic RAG · Gold v2 RC1</div>
    <h1>Human Approval Workbook</h1>
    <p class="subtitle">
      Bản HTML để đọc và kiểm duyệt 120 gold questions. File này chỉ để review;
      sau khi duyệt, hãy điền quyết định vào CSV tương ứng: <code>{esc(csv_label)}</code>.
    </p>
  </header>
  <main>
    <section class="summary" aria-label="Summary">
      <div class="metric"><span class="num">{len(rows)}</span><span class="label">Tổng câu hỏi</span></div>
      <div class="metric"><span class="num">{passed_a3_a4}</span><span class="label">A3/A4 passed</span></div>
      <div class="metric"><span class="num">{pending}</span><span class="label">Chờ human approval</span></div>
      <div class="metric"><span class="num">{by_split.get('dev', 0)}/{by_split.get('validation', 0)}/{by_split.get('test', 0)}</span><span class="label">Dev / Val / Test</span></div>
      <div class="metric"><span class="num">{len(by_domain)}</span><span class="label">Nhóm domain</span></div>
    </section>

    <div class="breakdown">
      <strong>Reasoning:</strong> {esc(", ".join(f"{k}: {v}" for k, v in sorted(by_reasoning.items())))} ·
      <strong>Domain:</strong> {esc(", ".join(f"{k}: {v}" for k, v in sorted(by_domain.items())))}
    </div>

    <section class="toolbar" aria-label="Filters">
      <input id="search" type="search" placeholder="Tìm theo câu hỏi, answer, id, chunk..." />
      <select id="split"><option value="">Tất cả split</option>{render_options(split_values(rows, 'split'))}</select>
      <select id="domain"><option value="">Tất cả domain</option>{render_options(split_values(rows, 'domain'))}</select>
      <select id="reasoning"><option value="">Tất cả reasoning</option>{render_options(split_values(rows, 'reasoning_type'))}</select>
      <select id="decision"><option value="">Tất cả decision</option><option value="pending">pending</option><option value="approved">approved</option><option value="rejected">rejected</option></select>
      <div class="result-count" id="count"></div>
    </section>

    <section id="cases">
      {''.join(cards)}
    </section>
  </main>
  <script>
    const cards = [...document.querySelectorAll('.case-card')];
    const controls = ['search', 'split', 'domain', 'reasoning', 'decision']
      .reduce((acc, id) => (acc[id] = document.getElementById(id), acc), {{}});
    const count = document.getElementById('count');

    function applyFilters() {{
      const q = controls.search.value.trim().toLowerCase();
      const split = controls.split.value;
      const domain = controls.domain.value;
      const reasoning = controls.reasoning.value;
      const decision = controls.decision.value;
      let visible = 0;

      for (const card of cards) {{
        const ok =
          (!q || card.dataset.text.includes(q)) &&
          (!split || card.dataset.split === split) &&
          (!domain || card.dataset.domain === domain) &&
          (!reasoning || card.dataset.reasoning === reasoning) &&
          (!decision || card.dataset.decision === decision);
        card.classList.toggle('hidden', !ok);
        if (ok) visible += 1;
      }}
      count.textContent = `Đang hiển thị ${{visible}}/${{cards.length}} câu.`;
    }}

    Object.values(controls).forEach(control => control.addEventListener('input', applyFilters));
    applyFilters();
  </script>
</body>
</html>
"""
    args.html.write_text(html_text, encoding="utf-8")
    print(args.html)


if __name__ == "__main__":
    main()
