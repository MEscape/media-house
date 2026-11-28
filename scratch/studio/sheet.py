import sys
from PIL import Image
out, *names = sys.argv[1:]
ims = [Image.open(n).convert("RGB").resize((640, 360)) for n in names]
cols = 2
rows = (len(ims) + cols - 1) // cols
c = Image.new("RGB", (640 * cols, 360 * rows))
for i, im in enumerate(ims):
    c.paste(im, ((i % cols) * 640, (i // cols) * 360))
c.save(out, quality=88)
