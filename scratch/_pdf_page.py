import sys, pypdfium2 as p
pdf=p.PdfDocument(sys.argv[1]); print(len(pdf))
for i in map(int,sys.argv[3:]):
    pdf[i].render(scale=1.5).to_pil().save(sys.argv[2]+f"/p{i}.png")
