from __future__ import annotations

from pathlib import Path

import pdfplumber


def probe(pdf_path: Path) -> None:
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        words = page.extract_words() or []
        text = page.extract_text() or ""
        imgs = page.images or []
        print(f"\n== {pdf_path.name}")
        print("pages", len(pdf.pages))
        print("words", len(words))
        print("extract_text chars", len(text))
        print("images", len(imgs))
        if text:
            print("text sample:", repr(text[:200]))


def main() -> None:
    paths = [
        Path("data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf"),
        Path("data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-79-2024-BCA.pdf"),
    ]
    for p in paths:
        probe(p)


if __name__ == "__main__":
    main()

