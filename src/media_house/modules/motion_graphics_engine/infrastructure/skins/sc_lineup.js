/* sc_lineup: all products side by side on a lit stage, full screen. Spec:
   {title?, eyebrow?, products: [{name, price?}], beats?}  + images (P.images[i] belongs to products[i])
   A keynote-style stage: soft spotlights, a reflective floor with contact shadows and faint
   reflections; products land left to right on the beats, name and price set under each one.
   The camera trucks slowly across the line-up while pushing in a touch. */
SKINS.sc_lineup = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  const wrap = (s, size, fam, maxW) => {
    const words = String(s || "").split(/\s+/).filter(Boolean), lines = [];
    let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam) > maxW) { lines.push(cur); cur = w; } else cur = nx; }
    if (cur) lines.push(cur);
    return lines;
  };
  const setType = (s, maxW, max, min, maxLines, fam) => {
    let size = max, lines = wrap(s, size, fam, maxW);
    while (size > min && (lines.length > maxLines || lines.some((l) => UI.measure(l, size, fam) > maxW))) { size -= 1; lines = wrap(s, size, fam, maxW); }
    return { size, lines };
  };
  const priceText = (v) => (v == null || v === "" ? "" : typeof v === "number" ? UI.money(v) : String(v));

  const prods = (S.products || []).filter((p) => p && (p.name != null || p.price != null)).slice(0, 8);
  const n = Math.max(1, prods.length), imgs = P.images || [];
  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 62%" }, root);

  /* header */
  const X = 120, W = 1920 - X * 2, head = [];
  let y = 92;
  if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X + 16, y, { size: 22, color: T.accent })); y += 42; }
  if (S.title) { const ts = UI.fitSize(String(S.title), W - 32, 60, 32, UI.F.bold); head.push(UI.text(cam, S.title, { left: (X + 16) + "px", top: y + "px", fontSize: ts + "px", letterSpacing: "-0.01em" })); y += ts * 1.2; }

  /* stage: floor band + horizon line */
  let floorY = 700;
  const floor = UI.el({ left: "0px", top: floorY + "px", width: "1920px", height: (1080 - floorY) + "px",
    background: "linear-gradient(180deg, rgba(255,255,255,.055) 0, rgba(255,255,255,.02) 40%, transparent 100%)" }, cam);
  const horizon = UI.el({ left: "0px", top: floorY + "px", width: "1920px", height: "1px",
    background: "linear-gradient(90deg, transparent, rgba(255,255,255,.22) 20%, rgba(255,255,255,.22) 80%, transparent)", transformOrigin: "50% 50%" }, cam);

  const slot = W / n, areaTop = Math.max(y + 48, 150), maxH = Math.min(n <= 2 ? 440 : n <= 4 ? 380 : 320, 1000 - areaTop - 170);
  /* studio tiles: a light card per product; the picture is multiplied onto it, so packshots on white
     and true cut-outs (alpha) both read as clean product photography */
  const tileW = Math.min(slot - (n === 1 ? 0 : 40), n === 1 ? 760 : 560), tileH = Math.min(maxH, Math.round(tileW * 0.78));
  const imgW = tileW;
  /* centre tile + caption block in the room under the header */
  floorY = Math.round(areaTop + (1000 - areaTop - (tileH + 150)) / 2 + tileH);
  floor.style.top = floorY + "px"; floor.style.height = (1080 - floorY) + "px"; horizon.style.top = floorY + "px";
  const nameSz0 = n <= 3 ? 34 : n <= 5 ? 28 : 22;
  const nameSz = Math.min(...prods.map((p) => setType(String(p.name == null ? "" : p.name), slot - 28, nameSz0, 16, 2, UI.F.bold).size), nameSz0);
  const items = prods.map((p, i) => {
    const cx = X + slot * (i + 0.5);
    const g = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px" }, cam);
    const spot = UI.el({ left: (cx - slot * 0.55) + "px", top: (floorY - maxH - 120) + "px", width: (slot * 1.1) + "px", height: (maxH + 240) + "px", borderRadius: "50%",
      background: "radial-gradient(closest-side, rgba(255,255,255,.10), rgba(255,255,255,.03) 55%, transparent)" }, g);
    const shadow = UI.el({ left: (cx - imgW * 0.42) + "px", top: (floorY - 14) + "px", width: (imgW * 0.84) + "px", height: "28px", borderRadius: "50%",
      background: "radial-gradient(closest-side, rgba(0,0,0,.75), transparent)" }, g);
    const tile = (parent, x, y0) => {
      const c = UI.el({ left: x + "px", top: y0 + "px", width: tileW + "px", height: tileH + "px", borderRadius: "18px", overflow: "hidden",
        background: "linear-gradient(180deg, #FFFFFF 0, #F1F2F5 60%, #E4E6EB 100%)" }, parent);
      if (imgs[i]) {
        const im = UI.el({ left: Math.round(tileW * 0.06) + "px", top: Math.round(tileH * 0.07) + "px", width: Math.round(tileW * 0.88) + "px", height: Math.round(tileH * 0.86) + "px" }, c, "img");
        im.src = imgs[i]; im.style.objectFit = "contain"; im.style.mixBlendMode = "multiply";
      } else {
        UI.icon(c, "cart", tileW / 2 - 28, tileH / 2 - 28, 56, "#B8BCC6", 1.6);
      }
      return c;
    };
    const prod = tile(g, cx - tileW / 2, floorY - tileH);
    prod.style.boxShadow = "0 34px 70px rgba(0,0,0,.5), 0 8px 18px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.9)";
    UI.el({ left: "0px", top: "0px", width: tileW + "px", height: (tileH * 0.45) + "px", background: "linear-gradient(180deg, rgba(255,255,255,.55), transparent)",
      pointerEvents: "none" }, prod);
    const refl = UI.el({ left: (cx - tileW / 2) + "px", top: (floorY + 4) + "px", width: tileW + "px", height: (tileH * 0.32) + "px", overflow: "hidden", opacity: 0.07,
      WebkitMaskImage: "linear-gradient(180deg, #000, transparent 85%)", maskImage: "linear-gradient(180deg, #000, transparent 85%)" }, g);
    const rt = tile(refl, 0, -tileH);             // mirrored about the floor line
    rt.style.transformOrigin = "50% 100%"; rt.style.transform = "scaleY(-1)";
    const nt = setType(String(p.name == null ? "" : p.name), slot - 28, nameSz, 16, 2, UI.F.bold);
    const lab = UI.el({ left: (cx - slot / 2) + "px", top: (floorY + 48) + "px", width: slot + "px", height: "160px" }, g);
    nt.lines.forEach((l, j) => UI.text(lab, l, { left: "0px", top: (j * nt.size * 1.15) + "px", width: slot + "px", textAlign: "center", fontSize: nt.size + "px" }));
    const pr = priceText(p.price);
    let priceEl = null;
    if (pr) {
      const ps = Math.round(nt.size * 0.92);
      priceEl = UI.text(lab, pr, { left: "0px", top: (nt.lines.length * nt.size * 1.15 + 10) + "px", width: slot + "px", textAlign: "center", fontSize: ps + "px",
        color: T.accent, fontVariantNumeric: "tabular-nums" });
    }
    const tick = UI.el({ left: (cx - 16) + "px", top: (floorY + 22) + "px", width: "32px", height: "3px", borderRadius: "2px", background: T.accent, transformOrigin: "50% 50%" }, g);
    return { g, spot, shadow, prod, refl, lab, priceEl, tick };
  });

  /* ---------- choreography ---------- */
  FT(cam, { scale: 1, x: 24 }, { scale: 1.045, x: -24, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.08, "rise", { d: 0.6, dy: 14 }));
  UI.enter(tl, floor, t.inAt + 0.05, "rise", { d: 0.8, dy: 0 });
  FT(horizon, { scaleX: 0 }, { scaleX: 1, duration: 1.1, ease: "expo.out", immediateRender: false }, t.inAt + 0.1);
  const first = Math.max(t.imp - 0.2, t.inAt + 0.3);
  const bt = UI.beats(items.length, first, Math.max(first, Math.min(t.exitAt - 1.4, first + 0.45 * (items.length - 1) + (S.beats ? 99 : 0))));
  items.forEach((it, i) => {
    const b = bt[i];
    FT(it.spot, { opacity: 0 }, { opacity: 1, duration: 0.8, ease: "power2.out", immediateRender: false }, b - 0.1);
    FT(it.prod, { opacity: 0, y: 46, scale: 0.97 }, { opacity: 1, y: 0, scale: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, b);
    FT(it.shadow, { opacity: 0, scaleX: 0.6 }, { opacity: 1, scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, b + 0.05);
    FT(it.refl, { opacity: 0, y: -30 }, { opacity: 0.07, y: 0, duration: 0.8, ease: "expo.out", immediateRender: false }, b);
    FT(it.tick, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, b + 0.25);
    UI.enter(tl, it.lab, b + 0.2, "rise", { d: 0.55, dy: 12 });
    /* hold: each product floats up a hair, staggered so the row breathes, never in sync */
    const h0 = b + 0.9;
    if (t.exitAt - h0 > 0.8) tl.to(it.prod, { y: -4, duration: t.exitAt - h0, ease: "sine.inOut" }, h0);
  });
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
