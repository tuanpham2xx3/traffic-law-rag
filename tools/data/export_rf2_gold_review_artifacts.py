from __future__ import annotations

import csv
import html
from pathlib import Path

from normalize_rf2_gold_vietnamese import ROOT, _load_gold, normalize_gold


OUT_DIR = ROOT / "docs/06-campaigns"
CSV_PATH = OUT_DIR / "rf2-gold-owner-review-2026-07-07.csv"
HTML_PATH = OUT_DIR / "rf2-gold-owner-review-2026-07-07.html"


def _join(values: list[str]) -> str:
    return "\n".join(str(value) for value in values if str(value).strip())


def _case_row(case: dict) -> dict[str, str]:
    required_facts = [fact.get("text", "") for fact in case.get("required_facts", [])]
    forbidden_claims = [claim.get("text", "") for claim in case.get("forbidden_claims", [])]
    issues = []
    for issue in case.get("issues", []):
        citations = case.get("issue_expected_citations", {}).get(issue.get("issue_id"), [])
        issues.append(
            " | ".join(
                part
                for part in [
                    f"issue_id={issue.get('issue_id')}",
                    f"vehicle_type={issue.get('vehicle_type')}",
                    f"actor_role={issue.get('actor_role')}",
                    f"action={issue.get('action')}",
                    f"citations={'; '.join(citations)}",
                ]
                if part
            )
        )

    return {
        "review_decision": "",
        "reviewer_notes": "",
        "id": case.get("id", ""),
        "taxonomy_group": case.get("taxonomy_group", ""),
        "status": case.get("status", ""),
        "answerable": str(case.get("answerable", "")),
        "difficulty": case.get("difficulty", ""),
        "reasoning_type": case.get("reasoning_type", ""),
        "domain": case.get("domain", ""),
        "question": case.get("question", ""),
        "expected_answer": case.get("expected_answer", ""),
        "expected_citations": _join(case.get("expected_citations", [])),
        "required_facts": _join(required_facts),
        "unanswerable_reason": case.get("unanswerable_reason", ""),
        "issue_contracts": _join(issues),
        "forbidden_citations": _join(case.get("forbidden_citations", [])),
        "forbidden_claims": _join(forbidden_claims),
    }


def write_csv(rows: list[dict[str, str]]) -> None:
    fieldnames = list(rows[0].keys())
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _e(value: object) -> str:
    return html.escape(str(value or ""))


def _multiline(value: object) -> str:
    escaped = _e(value)
    return escaped.replace("\n", "<br>")


def write_html(cases: list[dict], rows: list[dict[str, str]]) -> None:
    group_counts: dict[str, int] = {}
    status_counts: dict[str, int] = {}
    for case in cases:
        group_counts[case["taxonomy_group"]] = group_counts.get(case["taxonomy_group"], 0) + 1
        status = str(case.get("status") or "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1

    group_options = "\n".join(
        f'<option value="{_e(group)}">{_e(group)} ({count})</option>'
        for group, count in sorted(group_counts.items())
    )

    cards = []
    for case, row in zip(cases, rows, strict=True):
        citations = row["expected_citations"] or "unanswerable"
        answerable_label = "Answerable" if case.get("answerable") else "Unanswerable"
        facts = row["required_facts"] or row["unanswerable_reason"]
        cards.append(
            f"""
            <article class="case-card" data-group="{_e(case.get('taxonomy_group'))}" data-answerable="{_e(answerable_label.lower())}">
              <header>
                <div>
                  <p class="eyebrow">{_e(case.get('taxonomy_group'))}</p>
                  <h2>{_e(case.get('question'))}</h2>
                </div>
                <label class="review-box"><input type="checkbox"> Reviewed</label>
              </header>
              <dl class="meta">
                <div><dt>ID</dt><dd><code>{_e(case.get('id'))}</code></dd></div>
                <div><dt>Status</dt><dd>{_e(case.get('status'))}</dd></div>
                <div><dt>Answerable</dt><dd>{_e(answerable_label)}</dd></div>
                <div><dt>Difficulty</dt><dd>{_e(case.get('difficulty'))}</dd></div>
                <div><dt>Reasoning</dt><dd>{_e(case.get('reasoning_type'))}</dd></div>
              </dl>
              <section>
                <h3>Required facts</h3>
                <p>{_multiline(facts)}</p>
              </section>
              <section>
                <h3>Evidence chunks</h3>
                <p class="chunks">{_multiline(citations)}</p>
              </section>
              <section>
                <h3>Issue contracts</h3>
                <p>{_multiline(row['issue_contracts'])}</p>
              </section>
              <section>
                <h3>Forbidden claims/citations</h3>
                <p>{_multiline(row['forbidden_claims'])}</p>
                <p class="chunks">{_multiline(row['forbidden_citations'])}</p>
              </section>
              <section class="notes">
                <h3>Owner review</h3>
                <p>Decision: <span class="blank">pending</span></p>
                <p>Notes: <span class="blank">pending</span></p>
              </section>
            </article>
            """
        )

    html_doc = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>RF2 Gold Owner Review - 2026-07-07</title>
  <style>
    :root {{
      color-scheme: light;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #f6f7f9;
      color: #17202a;
    }}
    body {{
      margin: 0;
      line-height: 1.5;
    }}
    main {{
      max-width: 1180px;
      margin: 0 auto;
      padding: 28px 18px 56px;
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: clamp(28px, 4vw, 42px);
      line-height: 1.12;
      letter-spacing: 0;
    }}
    .subhead {{
      max-width: 820px;
      margin: 0 0 22px;
      color: #55606d;
    }}
    .summary {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 10px;
      margin: 20px 0;
    }}
    .metric {{
      border: 1px solid #dbe1e8;
      border-radius: 8px;
      background: #fff;
      padding: 14px;
    }}
    .metric strong {{
      display: block;
      font-size: 26px;
      line-height: 1.1;
    }}
    .metric span {{
      color: #66717e;
      font-size: 13px;
    }}
    .toolbar {{
      position: sticky;
      top: 0;
      z-index: 3;
      display: grid;
      grid-template-columns: 1fr minmax(220px, 320px);
      gap: 10px;
      padding: 12px 0;
      background: rgba(246, 247, 249, 0.96);
      backdrop-filter: blur(8px);
    }}
    input, select {{
      width: 100%;
      box-sizing: border-box;
      border: 1px solid #cbd4df;
      border-radius: 6px;
      padding: 10px 12px;
      font: inherit;
      background: #fff;
      color: #17202a;
    }}
    .case-list {{
      display: grid;
      gap: 14px;
    }}
    .case-card {{
      border: 1px solid #d9e0e8;
      border-radius: 8px;
      background: #fff;
      padding: 16px;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }}
    .case-card header {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: start;
      border-bottom: 1px solid #edf1f5;
      padding-bottom: 12px;
      margin-bottom: 12px;
    }}
    .eyebrow {{
      margin: 0 0 4px;
      color: #5a6680;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}
    h2 {{
      margin: 0;
      font-size: 19px;
      line-height: 1.35;
      letter-spacing: 0;
    }}
    h3 {{
      margin: 14px 0 4px;
      font-size: 13px;
      color: #364152;
      letter-spacing: 0;
    }}
    p {{
      margin: 0;
    }}
    code {{
      white-space: normal;
      word-break: break-word;
    }}
    .meta {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 8px;
      margin: 0 0 8px;
    }}
    .meta div {{
      border: 1px solid #eef2f6;
      border-radius: 6px;
      padding: 8px;
      min-width: 0;
    }}
    dt {{
      color: #66717e;
      font-size: 12px;
    }}
    dd {{
      margin: 2px 0 0;
      font-size: 13px;
      overflow-wrap: anywhere;
    }}
    .chunks {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
      overflow-wrap: anywhere;
    }}
    .review-box {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      white-space: nowrap;
      color: #354052;
      font-size: 13px;
    }}
    .notes {{
      border-top: 1px dashed #d8e0e8;
      margin-top: 12px;
      padding-top: 2px;
    }}
    .blank {{
      color: #9aa4b2;
      font-style: italic;
    }}
    @media (max-width: 720px) {{
      .toolbar {{
        grid-template-columns: 1fr;
      }}
      .case-card header {{
        display: block;
      }}
      .review-box {{
        margin-top: 10px;
      }}
    }}
  </style>
</head>
<body>
  <main>
    <h1>RF2 Gold Owner Review</h1>
    <p class="subhead">50 RF2 gold cases. Trạng thái hiện tại: <code>{_e(', '.join(f'{k}: {v}' for k, v in sorted(status_counts.items())))}</code>. Dùng trang này để đọc, lọc, và audit lại evidence trước các bước RF2 tiếp theo.</p>
    <section class="summary" aria-label="summary">
      <div class="metric"><strong>{len(cases)}</strong><span>Total cases</span></div>
      <div class="metric"><strong>{status_counts.get('frozen', 0)}</strong><span>Frozen</span></div>
      <div class="metric"><strong>{sum(1 for c in cases if c.get('answerable'))}</strong><span>Answerable</span></div>
      <div class="metric"><strong>{sum(1 for c in cases if not c.get('answerable'))}</strong><span>Unanswerable/refusal</span></div>
    </section>
    <section class="toolbar" aria-label="filters">
      <input id="search" type="search" placeholder="Tìm theo câu hỏi, ID, fact, citation...">
      <select id="group">
        <option value="">Tất cả groups</option>
        {group_options}
      </select>
    </section>
    <section id="caseList" class="case-list">
      {''.join(cards)}
    </section>
  </main>
  <script>
    const search = document.querySelector('#search');
    const group = document.querySelector('#group');
    const cards = [...document.querySelectorAll('.case-card')];
    function applyFilters() {{
      const q = search.value.trim().toLowerCase();
      const g = group.value;
      for (const card of cards) {{
        const matchesText = !q || card.innerText.toLowerCase().includes(q);
        const matchesGroup = !g || card.dataset.group === g;
        card.style.display = matchesText && matchesGroup ? '' : 'none';
      }}
    }}
    search.addEventListener('input', applyFilters);
    group.addEventListener('change', applyFilters);
  </script>
</body>
</html>
"""
    HTML_PATH.write_text(html_doc, encoding="utf-8")


def main() -> None:
    data = _load_gold()
    normalize_gold(data)
    cases = data["cases"]
    rows = [_case_row(case) for case in cases]
    write_csv(rows)
    write_html(cases, rows)
    print(CSV_PATH)
    print(HTML_PATH)


if __name__ == "__main__":
    main()
