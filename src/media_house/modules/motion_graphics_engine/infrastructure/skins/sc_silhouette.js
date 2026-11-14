/* sc_silhouette: the next product as a dark silhouette. Spec + 1 image:
   {label, name?, beats?}
   A dark glass card with a soft backlight; the product rises as a silhouette (rim-lit) out of a
   horizon line, the label sits as an accent tag ("Als Nächstes") with an arrow, and the name (if
   given) is set under the horizon; without a name a redacted bar keeps the teaser.  During the
   hold the backlight swells slowly and the camera pushes in a little.  Without an image the card
   keeps the backlight and the text. */
SKINS.sc_silhouette = (P, K, tl) => {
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
  /* local helper: the supplied picture P.images[i], fitted bottom-centre into w x h.  Packshots often
     arrive as opaque white-background PNGs: on load the white background connected to the border
     is keyed out (flood fill, soft edge), the result is cropped to the product and drawn as a canvas.
     Real alpha cut-outs pass through unchanged.  Deterministic (pixels in, pixels out); it runs
     before the document's load event, so every frame sees the finished picture. */
  function cutout(parent, i, x, y, w, h, filter) {
    const box = UI.el({ left: x + "px", top: y + "px", width: w + "px", height: h + "px" }, parent);
    const src = (P.images || [])[i];
    if (!src) return box;
    const img = new Image();
    const place = (el, cw, ch) => {
      const s = Math.min(w / cw, h / ch), dw = cw * s, dh = ch * s;
      Object.assign(el.style, { position: "absolute", left: (w - dw) / 2 + "px", top: (h - dh) + "px", width: dw + "px", height: dh + "px", filter });
      box.appendChild(el);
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
  const name = has(S.name) ? String(S.name) : "";
  let nSize = name ? UI.fitSize(name, inner, 40, 28, UI.F.bold) : 0, nLines = 1;
  if (name && UI.measure(name, nSize, UI.F.bold) > inner) { nSize = 28; nLines = 2; }
  const nLH = Math.round((nSize || 40) * 1.12);
  const top = 88, picH = img ? 380 : 120, horizon = top + picH;
  const H = horizon + 28 + (name ? nLH * nLines : 36) + 32;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.xl, clip: true, bg: "rgba(12,13,16,.9)" });

  /* backlight: a soft white bloom behind the product, centred above the horizon */
  const glow = UI.el({ left: "-60px", top: (top - 80) + "px", width: (W + 120) + "px", height: (picH + 160) + "px",
    background: `radial-gradient(ellipse 46% 50% at 50% 58%, rgba(255,255,255,.40), rgba(255,255,255,.13) 45%, rgba(255,255,255,0) 72%)` }, card);
  const floor = UI.el({ left: "0px", top: horizon + "px", width: W + "px", height: (H - horizon) + "px",
    background: "linear-gradient(180deg, rgba(0,0,0,.35), rgba(0,0,0,0) 70%)" }, card);
  const line = UI.hairline(card, 0, horizon, W, { color: "rgba(255,255,255,.22)" });

  /* the silhouette rises out of the horizon (clipped there) */
  const well = UI.el({ left: "0px", top: "0px", width: W + "px", height: horizon + "px", overflow: "hidden" }, card);
  let prod = null;
  if (img) {
    prod = UI.el({ left: "70px", top: (top + 8) + "px", width: (W - 140) + "px", height: (picH - 8) + "px", transformOrigin: "50% 100%" }, well);
    cutout(prod, 0, 0, 0, W - 140, picH - 8, "brightness(0) drop-shadow(0 0 1.5px rgba(255,255,255,.65)) drop-shadow(0 -6px 18px rgba(255,255,255,.18))");
  }

  /* label tag with an arrow, top-left */
  const lt = String(S.label || "").toUpperCase();
  const ls = UI.fitSize(lt, inner - 60, 18, 13, UI.F.bold, 0.14);
  const tagW = Math.ceil(UI.measure(lt, ls, UI.F.bold, 0.14)) + 32 + 28, tagH = 40;
  const tag = UI.el({ left: pad + "px", top: "28px", width: Math.min(inner, tagW) + "px", height: tagH + "px", borderRadius: tagH / 2 + "px", background: T.accent }, card);
  UI.icon(tag, "arrow", 14, 10, 20, "#111", 2.4);
  UI.text(tag, lt, { left: "40px", top: "0px", height: tagH + "px", lineHeight: tagH + "px", fontSize: ls + "px", letterSpacing: "0.14em", color: "#111",
    width: (Math.min(inner, tagW) - 52) + "px", overflow: "hidden", textOverflow: "ellipsis" });

  /* name under the horizon, or a redacted bar */
  let nameEl;
  if (name) {
    nameEl = UI.text(card, nLines > 1 ? wrap2(name, nSize, UI.F.bold, inner) : name, { left: pad + "px", top: (horizon + 28) + "px", fontSize: nSize + "px", lineHeight: nLH + "px", letterSpacing: "-0.01em",
      width: inner + "px", height: nLH * nLines + "px", whiteSpace: nLines > 1 ? "pre" : "nowrap", color: T.ink });
  } else {
    nameEl = UI.el({ left: pad + "px", top: (horizon + 30) + "px", width: "260px", height: "32px", borderRadius: T.r.sm + "px",
      background: "linear-gradient(90deg, rgba(255,255,255,.16), rgba(255,255,255,.08))" }, card);
  }

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  tl.set(glow, { opacity: 0, scale: 0.9 }, 0);
  tl.to(glow, { opacity: 1, scale: 1, duration: 1.0, ease: "expo.out" }, t.inAt + 0.05);
  tl.set(line, { scaleX: 0 }, 0);
  tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt + 0.1);
  if (prod) {
    tl.set(prod, { y: picH * 0.55 }, 0);
    tl.to(prod, { y: 0, duration: 0.9, ease: "expo.out" }, Math.max(t.inAt + 0.15, t.imp - 0.6));
  }
  UI.enter(tl, tag, t.inAt + 0.2, "slide", { d: 0.55, dx: -24 });
  UI.enter(tl, nameEl, Math.max(t.inAt + 0.25, t.imp - 0.3), name ? "maskUp" : "mask", { d: 0.6 });
  /* hold: backlight swells, slow push-in */
  const h0 = t.imp + 0.5, h1 = t.exitAt;
  if (h1 - h0 > 0.8) {
    tl.to(glow, { scale: 1.06, opacity: 0.85, duration: h1 - h0, ease: "sine.inOut" }, h0);
    if (prod) tl.to(prod, { scale: 1.03, duration: h1 - h0, ease: "sine.inOut" }, h0);
  }
  UI.leave(tl, card);
};
