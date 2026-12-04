from pathlib import Path
import fitz
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-19-2026-bxd/19-bxd.signed.pdf'


def main():
    doc = fitz.open(SOURCE)
    folder = OUT / 'boundary-images'
    folder.mkdir(parents=True, exist_ok=True)
    sheet = Image.new('RGB', (1500, 6 * 270), 'white')
    draw = ImageDraw.Draw(sheet)
    for i, page in enumerate(doc):
        clip = fitz.Rect(0, 0, page.rect.width, page.rect.height * .25)
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), clip=clip)
        image = Image.frombytes('RGB', (pix.width, pix.height), pix.samples).convert('RGB')
        image.thumbnail((490, 240))
        col, row = i % 3, i // 3
        sheet.paste(image, (col * 500, row * 270 + 25))
        draw.text((col * 500 + 5, row * 270 + 5), f'Physical page {i+1}', fill='black')
    sheet.save(folder / 'TT19-all-page-tops.png')
    source17 = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-17-2026-bxd/17-bxd-kem.pdf'
    doc17 = fitz.open(source17)
    starts17 = [1, 12, 14, 28, 31, 35, 36, 37, 71]
    sheet17 = Image.new('RGB', (1500, 3 * 270), 'white')
    draw17 = ImageDraw.Draw(sheet17)
    for i, number in enumerate(starts17):
        page = doc17[number - 1]
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), clip=fitz.Rect(0, 0, page.rect.width, page.rect.height * .25))
        image = Image.frombytes('RGB', (pix.width, pix.height), pix.samples).convert('RGB')
        image.thumbnail((490, 240))
        col, row = i % 3, i // 3
        sheet17.paste(image, (col * 500, row * 270 + 25))
        draw17.text((col * 500 + 5, row * 270 + 5), f'Physical page {number}', fill='black')
    sheet17.save(folder / 'TT17-appendix-starts.png')
    endings = Image.new('RGB', (1200, 1000), 'white')
    enddraw = ImageDraw.Draw(endings)
    for i, (name, source_doc) in enumerate([('TT17 page72', doc17), ('TT19 page17', doc)]):
        page = source_doc[-1]
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
        image = Image.frombytes('RGB', (pix.width, pix.height), pix.samples).convert('RGB')
        image.thumbnail((590, 950))
        endings.paste(image, (i * 600, 30))
        enddraw.text((i * 600 + 5, 5), name, fill='black')
    endings.save(folder / 'last-pages.png')
    print('Rendered TT19 all page tops, TT17 nine starts, and both ending pages')


if __name__ == '__main__':
    main()
