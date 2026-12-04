# TT65 article 6 clause 4 source structure audit

The original PDF has clause 4. Its heading is missing from both the CLEAN markdown and the normative markdown behind the pinned corpus. The simulation paragraph survives verbatim, but the chunker assigns it to article 6 clause 3 point e (`TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027`). This is a missing structural OCR heading with a downstream chunk identity error. It is not a wholly missing simulation provision or solely a splitter bug.

The original scan, PDF physical page 4 (printed page 4), starts with this visually transcribed heading:

> 4. Thời gian, kết cấu bài kiểm tra và kết quả kiểm tra kiến thức pháp luật theo mô phỏng đạt yêu cầu:

The paragraph immediately below states the simulation test is at most 10 minutes, contains 10 situations, each scores 0 to 5, and requires 35/50. Clause 5 and article 7 follow separately. Printed page 3 ends clause 3(e), which instead discusses the 26-minute theory test with 45 questions and 41/45 threshold. Both complete relevant pages were rendered and visually inspected. The PDF contains no useful extracted text on page 4, so the heading evidence is visual.

Pinned evidence in `audit.json` includes the complete simulation body, context, all article 6 IDs, hashes, and offsets. The corpus has 5612 rows; SHA256 is `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`. The containing JSONL row is line 4648, byte range [14081757,14086225), including its line terminator. Within its decoded `text`, the simulation body occupies Unicode codepoints [519,1045), UTF-8 bytes [685,1395). Offsets are zero-based, end-exclusive and computed without newline normalization.

The actual normative markdown is `C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/documents/normative/TT-65-2024-BCA.md`, SHA256 `6817f5bab769650f9a26e31de884514a8319c3a5b2f70c84a2cc19d5865cedcf`. Its simulation paragraph is line 87, Unicode codepoints [7856,8382), UTF-8 bytes [10146,10856). Immediately before it is the page 4 marker, with no numbered clause 4 heading. The corpus's relative source path is absent in the GP checkout but present in the original corpus workspace.

The upstream CLEAN markdown is `data/laws/preprocessed/clean_gemini_9router_20260908/TT-65-2024-BCA.clean.md`, SHA256 `cf36100fc097e606c4976655a453cedaa112e125a8a060183a183e34ea9562cf`. It has the same missing heading and exact simulation body. These sources establish omission before chunking. The parser/splitter's numbered-clause detection (`traffic_corpus/chunking/splitter.py:20`, `:209`) relies on a leading digit and punctuation, consistent with continuation of the existing point e until clause 5. No chunking rerun was performed.

The source PDF is `data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-65-2024-BCA.pdf`, SHA256 `99cb46231e3f555ae7c8949ff89445412cbfebc91452aa64b4c783b4252990e0`. The CLEAN source PDF copy and corpus-workspace source PDF hashes are recorded in JSON for chain-of-source comparison. Rendering used PyMuPDF because Poppler commands were unavailable. Page images in this directory are inspection evidence only.

A safe proposal is an overlay locator for article 6 clause 4 that references the existing e0027 chunk and only its simulation-body subspan, guarded by corpus/chunk/source hashes and PDF page 4 provenance. It must not invent a clause4 chunk ID, relabel the whole chunk as clause4, or add the missing heading as if it existed in the pinned text. The proposal shape is in `audit.json`; it has not been installed.

This audit does not determine current applicability after TT105 amendment or change corpus, gold, runtime, source text, or graph files. Graph query via the configured Python returned source-code navigation but no TT65 document evidence; conclusions here come from the pinned row and inspected original source, not graph inference.
