# TT65 source-confirmed split candidate v1

Candidate only: not deployed, not a canonical alias, no original corpus/Gold edit.
The candidate is byte-identical to the prior audited 5613-row candidate:
SHA256 `0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21`.
The original 5612-row corpus remains SHA256
`f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.

`identity-migration-manifest-v1.json` pins input corpus, original PDF, frozen
visual audit, prior candidate, both builder code files and exact migration spans.
5611 unrelated records remain exactly equal as decoded JSON records. JSONL is
serialized afresh: unchanged raw line bytes are not claimed. Original parent body
reconstructs exactly by concatenating retained theory text and simulation body
after stripping the independently attested added heading.

The new ID is `TT-65-2024-BCA::dieu_6::khoan_4::0060`, not invented historical
0028. Old clause3(e) survives with only its original theory span; new clause4
receives only original simulation span `[519,1045)` and the PDF-verified heading.
Current legal validity is not established by this structural correction.

18 tests passed across the original split builder and new identity proof wrapper.
The Windows CLI finished writing and proving all artifacts, then its Unicode
stdout hit cp1252 encoding. The manifest/candidate are complete and verified;
use `$env:PYTHONIOENCODING='utf-8'` for Vietnamese stdout on future runs, with a
new output directory. Existing output directories are deliberately refused.

Next steps require independent candidate review, versioned Gold identity review,
and a separately declared retrieval/embedding experiment. Original fresh scores
and serving corpus must remain unchanged during those experiments.
