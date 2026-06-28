"""Download Vietnamese Tesseract traineddata into the repo (no admin).

Also copies eng.traineddata (and osd if present) from the default Windows
Tesseract install so TESSDATA_PREFIX can point at a single folder.

Run from repo root::

    py -3 -m tools.ops.fetch_tesseract_vie_tessdata
"""

from __future__ import annotations

import shutil
import urllib.request
from pathlib import Path

# tessdata_fast: smaller than tessdata; good for printed legal PDFs
VIE_URL = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/vie.traineddata"

WIN_TESS = Path(r"C:\Program Files\Tesseract-OCR\tessdata")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    td = root / "data" / "tesseract-tessdata" / "tessdata"
    td.mkdir(parents=True, exist_ok=True)

    vie = td / "vie.traineddata"
    print(f"Downloading {VIE_URL} -> {vie}")
    urllib.request.urlretrieve(VIE_URL, vie)

    for name in ("eng.traineddata", "osd.traineddata"):
        src = WIN_TESS / name
        if src.is_file():
            dst = td / name
            print(f"Copy {src} -> {dst}")
            shutil.copy2(src, dst)
        else:
            print(f"Skip (missing): {src}")

    print("Done. Languages in folder:", sorted(p.name for p in td.glob("*.traineddata")))


if __name__ == "__main__":
    main()
