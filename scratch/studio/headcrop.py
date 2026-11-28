import numpy as np
from PIL import Image
from rembg import remove, new_session
sess = new_session("birefnet-general-lite")
def head_box(img):
    small = img.copy(); small.thumbnail((1024, 1024)); k = img.width / small.width
    a = np.asarray(remove(small, session=sess, only_mask=True), np.float32) / 255 > 0.5
    rows = np.nonzero(a.any(1))[0]; top = rows[0]
    widths = a.sum(1)
    head_w = np.median(widths[top + 10: top + 60])
    below = np.nonzero(widths[top + 40:] > head_w * 1.9)[0]
    shoulder = top + 40 + (below[0] if below.size else 200)
    cols = np.nonzero(a[top: top + 80].any(0))[0]; cx = (cols[0] + cols[-1]) / 2
    h = (shoulder - top) * 1.45; y0 = max(0, top - 0.12 * h)
    w = h * 0.95
    return tuple(int(v * k) for v in (cx - w / 2, y0, cx + w / 2, y0 + h))
if __name__ == "__main__":
    tiles = []
    for n in (1997, 1993, 1994, 1995, 1996):
        img = Image.open(f"C:/Users/L14/Pictures/GOPR{n}.JPG").convert("RGB")
        b = head_box(img); print(n, b)
        c = img.crop(b); c.save(f"scratch/studio/head_{n}.jpg", quality=92); tiles.append(c.resize((300, 316)))
    s = Image.new("RGB", (1500, 316)); [s.paste(t, (i * 300, 0)) for i, t in enumerate(tiles)]; s.save("scratch/studio/_heads.jpg")
