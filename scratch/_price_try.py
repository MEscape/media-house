import sys
from pathlib import Path
from media_house.modules.brochure_show.infrastructure.pdfium_reader import PdfiumBrochureReader
from media_house.modules.brochure_show.domain.layout import read_page
r=PdfiumBrochureReader(); pdf=Path(sys.argv[1]); out=Path(sys.argv[2]); out.mkdir(exist_ok=True,parents=True)
pages=[read_page(p,[],prefix="t-") for p in r.primitives(pdf)]
n=0
for pg in pages:
    for it in pg.items:
        if it.price is None: continue
        res=r.save_price(pdf,it.page,it.price.box,out/f"{it.item_id}.png")
        print(it.page,it.name,it.price.text,'->',res is not None)
        n+=1
        if n>=int(sys.argv[3]): sys.exit()
