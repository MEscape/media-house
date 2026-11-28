import numpy as np
from PIL import Image
from rembg import remove, new_session
sess = new_session("birefnet-general-lite")
def head_ref(rgba: Image.Image) -> Image.Image:
    a = np.asarray(rgba.getchannel("A"), np.float32) / 255 > 0.5
    rows = np.nonzero(a.any(1))[0]; top = rows[0]; H = a.shape[0]
    band = a[top + int(H * 0.03): top + int(H * 0.09)]
    cols = np.nonzero(band.any(0))[0]
    hw = np.median(band.sum(1)); cx = (cols[0] + cols[-1]) / 2
    hh = hw * 1.35
    y0, y1 = top - 0.18 * hh, top + 1.75 * hh
    w = (y1 - y0) * 0.85
    grey = Image.new("RGBA", rgba.size, (200, 200, 200, 255)); grey.alpha_composite(rgba)
    c = grey.crop((int(cx - w / 2), int(y0), int(cx + w / 2), int(y1))).convert("RGB")
    c.thumbnail((768, 768)); return c
if __name__ == "__main__":
    tiles = []
    for n in (1997, 1993, 1994, 1995, 1996):
        img = Image.open(f"C:/Users/L14/Pictures/GOPR{n}.JPG").convert("RGB"); img.thumbnail((2048, 2048))
        cut = remove(img, session=sess); cut.save(f"scratch/studio/cut_{n}.png")
        h = head_ref(cut); h.save(f"scratch/studio/head_{n}.jpg", quality=92); tiles.append(h.resize((300, 350)))
    s = Image.new("RGB", (1500, 350)); [s.paste(t, (i * 300, 0)) for i, t in enumerate(tiles)]; s.save("scratch/studio/_heads.jpg")
