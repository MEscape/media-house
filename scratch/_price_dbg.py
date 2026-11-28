import sys, numpy as np
from pathlib import Path
from media_house.modules.brochure_show.infrastructure import pdfium_reader as pr
from media_house.modules.brochure_show.domain.layout import read_page
r=pr.PdfiumBrochureReader(); pdf=Path(sys.argv[1])
pages=[read_page(p,[],prefix="t-") for p in r.primitives(pdf)]
doc=pr._pdfium().PdfDocument(str(pdf))
for pg in pages[1:3]:
    for it in pg.items:
        if it.price is None: continue
        page=doc[it.page]; w,h=page.get_size(); b=it.price.box
        scale=min(max(3.0,150.0/max(b.h*h,1.0)),10.0)
        im=page.render(scale=scale).to_pil().convert("RGB"); px=np.asarray(im); pw,ph=im.size
        x0,y0,x1,y1=b.x*pw,b.y*ph,b.right*pw,b.bottom*ph; hh=y1-y0
        for g in (0.18,0.24,0.3,0.4):
            l,t=int(max(x0-g*hh,0)),int(max(y0-g*hh,0)); rr=int(min(x1+(g+0.7)*hh,pw)); bt=int(min(y1+g*hh,ph))
            c,s=pr._ring_colour(px[t:bt,l:rr]); print(it.name,g,c.round(),round(s,1))
        im.crop((int(x0-hh),int(y0-hh),int(x1+hh*1.5),int(y1+hh))).save(f"{sys.argv[2]}/dbg_{it.item_id}.png")
