/* sc_packshot: a supplied product cut-out, presented. Spec + 1 image:
   {name, price?, eyebrow?, beats?}
   A glass stage with a soft key light; the product (even white edge, contact shadow, a slight
   tilt toward the speaker) stands in front of it and breaks out over the stage's top edge for
   depth.  The name plate sits on the stage, the price as an accent tag.  The product settles in,
   the name lands on the impact, and the product floats a few px during the hold.  Without an
   image the stage collapses to the name plate. */
SKINS.sc_packshot = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  /* local helper: s wrapped into at most two measured lines (breaks at spaces and after hyphens),
     the last line ellipsized; set with white-space: pre so nothing of a third line can show */
  const wrap2 = (s, size, fam, w) => {
    const toks = [], re = /(\s*)([^\s-]+-?|-)/g; let m;
    while ((m = re.exec(String(s)))) toks.push([m[1] ? " " : "", m[2]]);
    const L = [""];
    toks.forEach(([sp, tk]) => {
      const k = L.length - 1, t = L[k] ? L[k] + sp + tk : tk;
      if (!L[k] || UI.measure(t, size, fam) <= w) L[k] = t; else L.push(tk);
    });
    const out = L.slice(0, 2);
    if (L.length > 2) out[1] += " " + L.slice(2).join(" ");
    return out.map((ln) => { if (UI.measure(ln, size, fam) <= w) return ln; let x = ln; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; }).join("\n");
  };
  const has = (v) => v != null && String(v).trim() !== "";
  const img = (P.images || []).length > 0;
  const name = String(S.name || "");
  const priceP = has(S.price) ? UI.parse(S.price) : null;
  const priceTxt = has(S.price) ? (priceP ? UI.money(priceP.num) : String(S.price)) : "";
  /* local helper: the supplied picture P.images[i], fitted bottom-centre into w x h.  Packshots often
     arrive as opaque white-background PNGs: on load the white background connected to the border
     is keyed out (flood fill, soft edge), the result is cropped to the product and drawn as a canvas.
     Real alpha cut-outs pass through unchanged.  Deterministic (pixels in, pixels out); it runs
     before the document's load event, so every frame sees the finished picture. */
  function cutout(parent, i, x, y, w, h, filter, shine) {
    const box = UI.el({ left: x + "px", top: y + "px", width: w + "px", height: h + "px" }, parent);
    const src = (P.images || [])[i];
    if (!src) return box;
    const img = new Image();
    const place = (el, cw, ch) => {
      const s = Math.min(w / cw, h / ch), dw = cw * s, dh = ch * s;
      const rect = { position: "absolute", left: (w - dw) / 2 + "px", top: (h - dh) + "px", width: dw + "px", height: dh + "px" };
      Object.assign(el.style, rect, { filter });
      box.appendChild(el);
      /* the shine band is masked to the product's own pixels, so it only crosses the product */
      if (shine) {
        const m = `url(${el.tagName === "CANVAS" ? el.toDataURL() : src})`;
        Object.assign(shine.style, rect, { WebkitMaskImage: m, maskImage: m, WebkitMaskSize: "100% 100%", maskSize: "100% 100%" });
        box.appendChild(shine);
      }
    };
    img.onload = () => {
      const nw = img.naturalWidth, nh = img.naturalHeight;
      try {
        const k = Math.min(1, 1200 / Math.max(nw, nh)), cw = Math.round(nw * k), ch = Math.round(nh * k);
        const c = document.createElement("canvas"); c.width = cw; c.height = ch;
        const g = c.getContext("2d"); g.drawImage(img, 0, 0, cw, ch);
        const im = g.getImageData(0, 0, cw, ch), d = im.data;
        const corner = (px, py) => d[(py * cw + px) * 4 + 3];
        const opaque = corner(0, 0) > 250 && corner(cw - 1, 0) > 250 && corner(0, ch - 1) > 250 && corner(cw - 1, ch - 1) > 250;
        if (opaque) {
          const white = (p) => { const r = d[p], gg = d[p + 1], b = d[p + 2], mn = Math.min(r, gg, b), mx = Math.max(r, gg, b); return mn > 226 && mx - mn < 22; };
          const seen = new Uint8Array(cw * ch), stack = [];
          for (let px = 0; px < cw; px++) { stack.push(px, (ch - 1) * cw + px); }
          for (let py = 0; py < ch; py++) { stack.push(py * cw, py * cw + cw - 1); }
          while (stack.length) {
            const q = stack.pop();
            if (seen[q] || !white(q * 4)) continue;
            seen[q] = 1; d[q * 4 + 3] = 0;
            const qx = q % cw;
            if (qx > 0) stack.push(q - 1); if (qx < cw - 1) stack.push(q + 1);
            if (q >= cw) stack.push(q - cw); if (q < cw * (ch - 1)) stack.push(q + cw);
          }
          /* soft edge: light pixels touching the keyed background fade by their whiteness */
          for (let q = 0; q < cw * ch; q++) {
            if (seen[q]) continue;
            const qx = q % cw;
            const nb = (qx > 0 && seen[q - 1]) || (qx < cw - 1 && seen[q + 1]) || (q >= cw && seen[q - cw]) || (q < cw * (ch - 1) && seen[q + cw]);
            if (!nb) continue;
            const p = q * 4, mn = Math.min(d[p], d[p + 1], d[p + 2]);
            if (mn > 180) d[p + 3] = Math.round(255 * Math.min(1, (255 - mn) / 75));
          }
        }
        /* keep the product: drop specks (connected shapes < 4 % of the largest), e.g. stray marks */
        {
          const lab = new Int32Array(cw * ch), sizes = [0], st = [];
          for (let q0 = 0; q0 < cw * ch; q0++) {
            if (lab[q0] || d[q0 * 4 + 3] <= 24) continue;
            const id = sizes.length; let n = 0; st.push(q0); lab[q0] = id;
            while (st.length) {
              const q = st.pop(); n++;
              const qx = q % cw, nbs = [qx > 0 ? q - 1 : -1, qx < cw - 1 ? q + 1 : -1, q >= cw ? q - cw : -1, q < cw * (ch - 1) ? q + cw : -1];
              for (const r of nbs) if (r >= 0 && !lab[r] && d[r * 4 + 3] > 24) { lab[r] = id; st.push(r); }
            }
            sizes.push(n);
          }
          const big = Math.max(...sizes);
          for (let q = 0; q < cw * ch; q++) if (lab[q] && sizes[lab[q]] < big * 0.04) d[q * 4 + 3] = 0;
        }
        /* crop to the visible product */
        let x0 = cw, y0 = ch, x1 = -1, y1 = -1;
        for (let py = 0; py < ch; py++) for (let px = 0; px < cw; px++) {
          if (d[(py * cw + px) * 4 + 3] > 24) { if (px < x0) x0 = px; if (px > x1) x1 = px; if (py < y0) y0 = py; if (py > y1) y1 = py; }
        }
        if (x1 < x0) { place(img, nw, nh); return; }
        g.putImageData(im, 0, 0);
        const out = document.createElement("canvas"); out.width = x1 - x0 + 1; out.height = y1 - y0 + 1;
        out.getContext("2d").drawImage(c, x0, y0, out.width, out.height, 0, 0, out.width, out.height);
        place(out, out.width, out.height);
      } catch (e) { place(img, nw, nh); }               // unreadable pixels: show the picture as supplied
    };
    img.src = src;
    return box;
  }
  const W = 560, pad = 32, inner = W - pad * 2;
  const picH = img ? 400 : 0, overlap = img ? 132 : 0;
  /* plate: eyebrow?, name (1-2 lines), price tag beside it */
  const tagSize = 26, tagH = 48;
  const tagW = priceTxt ? Math.ceil(UI.measure(priceTxt, tagSize, UI.F.bold)) + 36 : 0;
  const nameW = inner - (tagW ? tagW + 20 : 0);
  let nSize = UI.fitSize(name, nameW, 44, 30, UI.F.bold), nLines = 1;
  if (UI.measure(name, nSize, UI.F.bold) > nameW) { nSize = 30; nLines = 2; }
  const nLH = Math.round(nSize * 1.12), ebH = has(S.eyebrow) ? 32 : 0;
  const plateH = 28 + ebH + nLH * nLines + 28;
  const stageY = picH - overlap, H = stageY + (img ? overlap + 8 : 0) + plateH;
  const R = UI.room(W, H), G = R.g;

  const stage = UI.panel(G, 0, stageY, W, H - stageY, { r: T.r.xl, clip: true });
  const key = UI.el({ left: "0px", top: "0px", width: W + "px", height: (H - stageY) + "px",
    background: "radial-gradient(ellipse 70% 60% at 50% 0%, rgba(255,255,255,.16), rgba(255,255,255,0) 70%)" }, stage);
  const py = (img ? overlap + 8 : 0);
  const plate = UI.el({ left: "0px", top: py + "px", width: W + "px", height: plateH + "px" }, stage);
  const sep = img ? UI.hairline(stage, pad, py, inner, { color: T.line2 }) : null;
  let eb = null;
  if (ebH) {
    const et = String(S.eyebrow).toUpperCase(), es = UI.fitSize(et, inner, 18, 13, UI.F.bold, 0.14);
    eb = UI.label(plate, et, pad, 26, { size: es, color: T.ink3, w: inner });
    Object.assign(eb.style, { overflow: "hidden", textOverflow: "ellipsis" });
  }
  const nameEl = UI.text(plate, nLines > 1 ? wrap2(name, nSize, UI.F.bold, nameW) : name, { left: pad + "px", top: (28 + ebH) + "px", fontSize: nSize + "px", lineHeight: nLH + "px", letterSpacing: "-0.01em",
    width: nameW + "px", height: nLH * nLines + "px", whiteSpace: nLines > 1 ? "pre" : "nowrap" });
  let tag = null;
  if (priceTxt) {
    tag = UI.el({ left: (W - pad - tagW) + "px", top: (28 + ebH + (nLH * nLines - tagH) / 2) + "px", width: tagW + "px", height: tagH + "px", borderRadius: T.r.md + "px",
      background: T.accent, boxShadow: "0 8px 20px rgba(0,0,0,.35)" }, plate);
    UI.text(tag, priceTxt, { left: "0px", top: "0px", width: tagW + "px", height: tagH + "px", lineHeight: tagH + "px", textAlign: "center", fontSize: tagSize + "px",
      color: "#111", fontVariantNumeric: "tabular-nums" });
  }

  /* the product: contact shadow, cut-out with white edge, slight tilt toward the speaker */
  let prod = null, shadow = null, shine = null;
  const tilt = P.side === "left" ? 3.5 : -3.5;
  if (img) {
    shadow = UI.el({ left: (W / 2 - 170) + "px", top: (picH - 30) + "px", width: "340px", height: "44px", borderRadius: "50%",
      background: "radial-gradient(ellipse at 50% 50%, rgba(0,0,0,.6), rgba(0,0,0,0) 70%)" }, G);
    prod = UI.el({ left: "40px", top: "0px", width: (W - 80) + "px", height: (picH - 8) + "px", transformOrigin: "50% 100%" }, G);
    const e = 6, ring = `drop-shadow(${e}px 0 0 #fff) drop-shadow(-${e}px 0 0 #fff) drop-shadow(0 ${e}px 0 #fff) drop-shadow(0 -${e}px 0 #fff) `;
    /* a diagonal light sweep across the product (the sticker's shine), twice while it is shown */
    shine = document.createElement("div");
    Object.assign(shine.style, { position: "absolute", mixBlendMode: "screen", opacity: "0.8",
      background: "linear-gradient(105deg, transparent 0%, transparent 40%, rgba(255,255,255,.9) 50%, transparent 60%, transparent 100%) -150% 0 / 220% 100% no-repeat" });
    cutout(prod, 0, 0, 0, W - 80, picH - 8, ring + "drop-shadow(0 16px 22px rgba(0,0,0,.45))", shine);
  }

  /* choreography */
  UI.enter(tl, stage, t.inAt, "rise", { d: 0.6, dy: 24 });
  tl.set(key, { opacity: 0 }, 0); tl.to(key, { opacity: 1, duration: 0.9, ease: "power2.out" }, t.inAt + 0.1);
  if (sep) { tl.set(sep, { scaleX: 0 }, 0); tl.fromTo(sep, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.25); }
  if (prod) {
    tl.set(prod, { opacity: 0, y: 48, scale: 0.94, rotation: tilt - 3 }, 0);
    tl.to(prod, { opacity: 1, duration: 0.3, ease: "power2.out" }, t.inAt + 0.08);
    tl.to(prod, { y: 0, scale: 1, rotation: tilt, duration: 0.8, ease: "expo.out" }, t.inAt + 0.08);
    tl.set(shadow, { opacity: 0, scaleX: 0.6 }, 0);
    tl.to(shadow, { opacity: 1, scaleX: 1, duration: 0.8, ease: "expo.out" }, t.inAt + 0.12);
    [t.inAt + 0.55, t.imp + 1.2].forEach((at) => { if (at < t.exitAt - 0.4) tl.fromTo(shine, { backgroundPosition: "-150% 0" }, { backgroundPosition: "250% 0", duration: 0.7, ease: "power2.inOut", immediateRender: false }, at); });
    /* hold: float a few px, the shadow answers */
    const f0 = t.inAt + 0.9, f1 = t.exitAt;
    if (f1 - f0 > 0.8) {
      tl.to(prod, { y: -6, rotation: tilt + (tilt > 0 ? -0.6 : 0.6), duration: f1 - f0, ease: "sine.inOut" }, f0);
      tl.to(shadow, { scaleX: 0.94, opacity: 0.85, duration: f1 - f0, ease: "sine.inOut" }, f0);
    }
  }
  if (eb) UI.enter(tl, eb, Math.max(t.inAt + 0.2, t.imp - 0.45), "mask", { d: 0.5 });
  UI.enter(tl, nameEl, Math.max(t.inAt + 0.2, t.imp - 0.4), "maskUp", { d: 0.6 });
  if (tag) UI.enter(tl, tag, t.imp + 0.05, "scale", { d: 0.5, from: 0.88 });
  UI.leave(tl, stage);
  if (prod) { UI.leave(tl, prod, { dy: -14 }); UI.leave(tl, shadow, { dy: 0 }); }
};
