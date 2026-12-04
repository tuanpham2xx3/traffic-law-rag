# Baseline live probes, not candidate acceptance

Observed live runtime: `rag-v83-license-exam-citation-parity`; no new verifier
integration or candidate promotion. FE production deployment is recorded in E0.

- Guest security:53/53 checks pass, one Playwright test. Fresh identities only;
  CORS/Origin, CSRF, tab/device/session isolation, ownership, controlled errors,
  size limit and own-test-data cleanup. This is not JWT or exhaustive security.
- Citation viewer:20/20 reviewed citations, six documents, desktop; separate
  phone-viewport test pass. Correct page URL, inline PDF, source quotation shown.
- Corpus-wide document sampling:20 distinct documents, one highest-page chunk per
  document; initial probe FAIL. Seven records lack PDF URLs. Eight apparent
  doc mismatches arise from an audit parser bug for `table::<doc>::...` IDs.
  Preserve the first report; repair the parser and rerun separately. Do not count
  the initial29 reasons as29 independent system defects.

Artifacts: `baseline-security-v1/guest-security-results.json`,
`baseline-viewer-v1/citation-viewer-results.json`,
`baseline-pdf-inventory-v1/citation-pdf-audit.json`.

Not done: all generated citations, source-PDF byte identity, complete PDF visual
inspection,320/375/768/1440 UI campaign,20 actual dialogue journeys, reconnect,
timeout/session expiry,1/5/10 steady-state load or final candidate release gates.
Passing these baseline probes does not establish v83 legal-answer quality.
