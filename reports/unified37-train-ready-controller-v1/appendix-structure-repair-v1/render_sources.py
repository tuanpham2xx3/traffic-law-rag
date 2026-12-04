from pathlib import Path
import json
import math
import fitz
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INDEX = ROOT / 'reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/index.jsonl'


def image_for(page, scale=1):
    pix = page.get_pixmap(matrix=fitz.Matrix(scale,scale))
    return Image.frombytes('RGB',(pix.width,pix.height),pix.samples).convert('RGB')


def main():
    rows=[json.loads(x) for x in INDEX.read_text(encoding='utf-8').splitlines() if x.strip()]
    folder=HERE/'source-images'
    folder.mkdir(parents=True,exist_ok=True)
    docs={r['source_doc']:fitz.open(ROOT/r['pdf']['path']) for r in rows}
    for number in [65,66]:
        docs['TT-17-2026-BXD'][number-1].get_pixmap(matrix=fitz.Matrix(1.6,1.6)).save(folder/f'TT17-p{number}.png')
    # Crops retain source figure pixels, not reconstructed illustrations.
    crops=[('TT17-AppendixII-diagram.png','TT-17-2026-BXD',12,(.17,.39,.84,.58)),
           ('TT19-Appendix05-figure3-1.png','TT-19-2026-BXD',15,(.10,.44,.88,.635)),
           ('TT19-Appendix05-figure3-2.png','TT-19-2026-BXD',15,(.15,.69,.87,.92))]
    for name,instrument,number,ratios in crops:
        page=docs[instrument][number-1]
        x0,y0,x1,y1=ratios
        clip=fitz.Rect(page.rect.width*x0,page.rect.height*y0,page.rect.width*x1,page.rect.height*y1)
        page.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip).save(folder/name)
    excluded={('TT-17-2026-BXD','Phụ lục II'),('TT-17-2026-BXD','Phụ lục VI'),('TT-17-2026-BXD','Phụ lục VII'),('TT-17-2026-BXD','Phụ lục VIII'),('TT-19-2026-BXD','Phụ lục số 05'),('TT-19-2026-BXD','Phụ lục số 06')}
    for row in rows:
        if (row['source_doc'],row['source_appendix']) in excluded: continue
        pages=list(range(row['pdf']['start_page'],row['pdf']['end_page']+1))
        cols=min(3,len(pages)); cellw,cellh=500,735
        sheet=Image.new('RGB',(cols*cellw,math.ceil(len(pages)/cols)*cellh),'white')
        draw=ImageDraw.Draw(sheet)
        for i,number in enumerate(pages):
            img=image_for(docs[row['source_doc']][number-1],1.1)
            img.thumbnail((490,705))
            x,y=(i%cols)*cellw,(i//cols)*cellh
            sheet.paste(img,(x,y+25)); draw.text((x+5,y+5),f'PDF physical page {number}',fill='black')
        name=row['source_doc']+'-'+row['source_appendix'].split()[-1]+'-all-pages.png'
        sheet.save(folder/name)
    print('Rendered source figures, TT17 p65/p66, and nine full-scope structural contact sheets')


if __name__=='__main__':main()
