# Seven PDF mapping hotfix: bounded viewer audit

Status: **HTTP/source integrity and viewer contract PASS; native PDF canvas visual acceptance LIMITED**. This is not a claim that every source page rendered completely in automated Chrome screenshots.

## Verified

- Public object verification: `pdf-object-verification-v1.json`, seven exact original local/public byte and SHA matches, page counts, CORS, inline response and range support.
- Post-hotfix headless Playwright: `post-hotfix-gap-viewer-v1/`, 2 tests / 14 desktop-mobile document checks passed.
- Headed Chromium: `post-hotfix-gap-viewer-headed-v1/`, 2 tests / 14 document checks passed. Checks cover resolver IDs, physical page URL, sidebar evidence, viewer route, full-screen link and mobile horizontal overflow. They do not inspect the native plugin canvas text.
- Actual live `app/current` source downloads are byte-equal to local for **only** `traffic_rag/runtime/citations.py` and `traffic_rag/storage/sqlite.py`. Proof and exact SHA values: `post-hotfix-gap-viewer-v1/source-file-verification.json`. This is not whole-release parity.

## Visual observations and limitation

The headless iframe is gray. Headed Chromium exposes the native PDF toolbar and target physical page. Desktop TT-13-2025-BCA-P1 visibly paints the entire landscape table page at physical PDF page 90/95; the sidebar correctly shows the corresponding table schema. Its printed publication page 91 is not the physical PDF page number.

Other headed desktop captures show partial tiles or a dark central canvas, despite the correct native toolbar page. Examined mobile TT13 captures show a dark native canvas with native controls and the working application evidence card. No horizontal overflow was detected. These captures cannot certify full-page native rendering.

A single bounded follow-up (`post-hotfix-gap-viewer-headed-v2/`, 5-second paint wait instead of 1.5 seconds) passed 2 tests / 14 document checks in 1.6 minutes, reproduced partial tiles for 08-VBHN-BTC-2023, full rendering for TT13P1, and a dark mobile canvas for TT55. There will be no repeated retry loop. Connected computer-use inventory contained no attached browser; real-user Chrome visual confirmation remains required. This is not sufficient evidence to attribute the canvas capture issue to the deployed FE, source PDF or object mapping.

Representative screenshots:

- Fully rendered desktop: `post-hotfix-gap-viewer-headed-v2/desktop-TT-13-2025-BCA-P1.png`.
- Partial native canvas: `post-hotfix-gap-viewer-headed-v2/desktop-08-VBHN-BTC-2023.png`.
- Mobile limitation: `post-hotfix-gap-viewer-headed-v1/mobile-TT-13-2025-BCA-P1.png`.

No model calls, provider calls, uploads, deploys or live application mutations were performed by this audit. Viewer requests and guest-session creation are ordinary read/test workflow; they are not chat inference.
