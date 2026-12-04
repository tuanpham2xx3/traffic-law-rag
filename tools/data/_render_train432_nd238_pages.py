from pathlib import Path
import fitz

pdf = Path('data/laws/unified37/v1/sources/pdfs/f132e2e941d4b0d704b9790b65dc451c8642062624030cfc24f7c8186f5d7d21.pdf')
out = Path('tmp/pdfs/train432-nd238-review')
out.mkdir(parents=True, exist_ok=True)
doc = fitz.open(pdf)
for page_number in range(0, 11):
    page = doc.load_page(page_number)
    pix = page.get_pixmap(matrix=fitz.Matrix(1.8, 1.8), alpha=False)
    pix.save(out / f'page-{page_number + 1:02}.png')
print(f'pages={doc.page_count}; rendered=1-13; output={out.resolve()}')
