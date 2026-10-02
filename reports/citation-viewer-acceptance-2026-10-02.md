# Citation viewer acceptance — 2026-10-02

## Outcome

- Production frontend: `https://pl.tuanpq.com`
- Production API: `https://apipl.tuanpq.com`
- Public PDF origin: `https://pdf.tuanpq.com`
- Daytona release: `rag-v61-split-pdf-map`
- Rollback release: `rag-v60-pdf-citation`

The citation viewer opens in a new browser tab, embeds the original PDF at the cited page, and shows the resolved legal excerpt in the evidence panel. Native PDF text selection remains available. Highlighting inside the native PDF is intentionally not implemented.

## Production acceptance

- Reviewed citations: **20/20 passed** across 6 documents.
- Mobile samples: **3/3 passed** at a 390 × 844 viewport.
- Every PDF request returned `application/pdf` with status 200/206 and without `Content-Disposition: attachment`.
- Split source mapping was verified for `LAW-TTATGTDB-2024-P1` and `LAW-TTATGTDB-2024-P2`.
- Frontend unit tests: **128/128 passed**.
- Frontend lint: passed.
- Frontend production build: passed.

Evidence: `data/laws/eval/live_playwright_gold/20261002-citation-viewer-v61-final/`.

## Gold regression

- Decision: **PASS**
- Terminal results: **15/15**
- Required-fact recall: **100%**
- Citation recall: **100%**
- Citation precision: **100%**
- Correct refusals: **3/3**
- Successful answer/refusal rate: **100%**
- P50 latency: **4.150 s**
- P95 latency: **10.462 s**
- Hard failures: **0**
- Soft misses: **0**

Evidence: `data/laws/eval/live_playwright_gold/20261002-post-viewer-gold-final/`.

The evaluator previously treated the correct negated sentence “không thể viện dẫn … như đã có hiệu lực” as the forbidden positive claim “đã có hiệu lực”. The polarity matcher now recognizes both `chưa thể viện dẫn` and `không thể viện dẫn`; the regression suite passes 25/25.

## Residual limitations

- The embedded native browser PDF viewer can jump to a page but cannot reliably highlight an arbitrary sentence across browsers.
- The evidence panel beside the PDF is the canonical highlighted excerpt for the demo.
- P95 remains dependent on the external generation provider; it is below the current 30-second acceptance threshold.

## Final production gates

- Functional browser gate: **2/2 passed** after the final FE deployment.
- Security gate: **passed**, with CSP, HSTS, frame blocking, secure/HTTP-only cookies, CSRF, hostile-origin rejection, oversized-request rejection, cross-session isolation, and XSS escaping verified.
- Light-load gate: **passed** for baseline, 2 concurrent guests, 5 concurrent guests, and post-burst recovery.
- Post-burst API readiness: **200**.
- Duplicate request IDs: **0**.
- Frontend regression suite after the load fix: **129/129 passed**.

The first load run exposed a frontend bootstrap race: the textarea became enabled before conversation history initialization completed, while Enter bypassed the disabled Send button. The final implementation now enables the composer only after session and history readiness, and both form submission paths enforce `canSend`.

Final FE deployment: `dpl_FfpUzSWgU4G7W4vzpyvZWfP4sA62`.

Load evidence: `data/laws/eval/live_playwright_gold/20261002-v61-load-r2/`.

Functional evidence: `data/laws/eval/live_playwright_gold/20261002-v61-functional-r2/`.

Security evidence: `data/laws/eval/live_playwright_gold/20261002-v61-security-final/`.
