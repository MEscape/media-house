/* sc_iso_blocks: quantities as simple isometric blocks. Spec:
   {items: [{label, value, current?}], title?, unit?, approx?, beats?}
   One isometric column per item (1-6), heights in proportion; the current item in the accent,
   the others in quiet greys.  Small whole numbers (all values whole and <= 10) are built as
   stacked unit cubes so the count itself is visible; anything else grows as one column with the
   value on top.  Each column builds on its beat. */
SKINS.sc_iso_blocks = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const items = (S.items || []).filter((it) => it && typeof it === "object").map((it) => {
    const p = UI.parse(it.value) || { num: 0, dec: 0, grouped: false };
    return { label: String(it.label == null ? "" : it.label).trim(), v: Math.max(0, p.num), dec: p.dec || 0, grouped: p.num >= 1000, current: !!it.current };
  }).slice(0, 6);
  if (!items.length) items.push({ label: "", v: 0, dec: 0, grouped: false, current: true });
  if (items.length === 1) items[0].current = true;
  const n = items.length, title = S.title ? String(S.title).trim() : "", unit = S.unit ? String(S.unit).trim() : "";
  const max = Math.max(...items.map((i) => i.v)) || 1;
  const cubes = items.every((i) => Number.isInteger(i.v) && i.v <= 10) && max >= 1;
  const wrap = (s, size, fam, w, maxLines) => {
    const out = []; let c = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = c ? c + " " + wd : wd;
      if (c && UI.measure(nx, size, fam) > w) { out.push(c); c = wd; } else c = nx;
    }
    if (c) out.push(c);
    if (out.length > maxLines) { let l = out.slice(maxLines - 1).join(" "); while (l.length > 1 && UI.measure(l + "…", size, fam) > w) l = l.slice(0, -1).trimEnd(); out.splice(maxLines - 1, out.length, l + "…"); }
    return out.map((l) => { while (l.length > 1 && UI.measure(l, size, fam) > w) l = l.slice(0, -2) + "…"; return l; });
  };
  const W = 560, pad = 32, inner = W - pad * 2, colW = inner / n, hw = Math.min(64, colW * 0.36), q = hw * 0.5;
  const maxH = 280;
  let ls = n > 4 ? 18 : 22;
  while (ls > 14 && items.some((i) => wrap(i.label, ls, UI.F.bold, colW - 8, 99).length > 2 || i.label.split(/\s+/).some((w) => UI.measure(w, ls, UI.F.bold) > colW - 8))) ls -= 1;
  const llh = Math.round(ls * 1.2), lines = items.map((i) => wrap(i.label, ls, UI.F.bold, colW - 8, 2));
  const maxL = Math.max(1, ...lines.map((l) => l.length));
  const headH = title || unit ? 72 : 28, valH = 44;
  const baseY = headH + valH + 2 * q + maxH;
  const H = baseY + 18 + maxL * llh + 30;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let lab = null, unitEl = null;
  if (title || unit) {
    const uw = unit ? Math.ceil(UI.measure(unit.toUpperCase(), 16, UI.F.bold, 0.12)) + 28 + 16 : 0;
    let s = title; while (s.length > 1 && UI.measure(s.toUpperCase() + "…", 20, UI.F.bold, 0.14) > inner - uw) s = s.slice(0, -1).trimEnd();
    if (title) lab = UI.label(card, s === title ? s : s + "…", pad, 28, { size: 20, color: T.ink2 });
    if (unit) unitEl = UI.chip(card, unit, W - pad - uw + 16, 24, { size: 16, bg: T.raised, color: T.ink2, line: T.line });
  }
  const sv = K.svgBox(W, H, card, { left: "0px", top: "0px" });
  const pts = (a) => a.map((p) => p[0].toFixed(1) + "," + p[1].toFixed(1)).join(" ");
  const shade = (cur) => cur ? [T.accent, T.accent, T.accent] : ["rgba(255,255,255,.30)", "rgba(255,255,255,.17)", "rgba(255,255,255,.10)"];
  const alpha = (cur) => cur ? [1, 0.78, 0.56] : [1, 1, 1];
  /* one prism from y0 (bottom front vertex) up h px: top, left face, right face polygons */
  const prism = (g, cx, cur) => {
    const c = shade(cur), a = alpha(cur);
    /* each face: an opaque solid underlay, then its tone (no see-through edges) */
    const face = (fill, op) => { const u = K.svg("polygon", { fill: T.surfaceSolid }, g), f = K.svg("polygon", { fill, "fill-opacity": op }, g);
      return { setAttribute: (k, v) => { u.setAttribute(k, v); f.setAttribute(k, v); } }; };
    const top = face(c[0], a[0]), lf = face(c[1], a[1]), rf = face(c[2], a[2]);
    return (y0, h) => {
      const yt = y0 - h;
      lf.setAttribute("points", pts([[cx, y0], [cx - hw, y0 - q], [cx - hw, yt - q], [cx, yt]]));
      rf.setAttribute("points", pts([[cx, y0], [cx + hw, y0 - q], [cx + hw, yt - q], [cx, yt]]));
      top.setAttribute("points", pts([[cx, yt], [cx - hw, yt - q], [cx, yt - 2 * q], [cx + hw, yt - q]]));
    };
  };
  const cols = items.map((it, i) => {
    const cx = pad + colW * (i + 0.5), h = it.v / max * maxH;
    /* floor footprint */
    K.svg("polygon", { points: pts([[cx, baseY + 4], [cx - hw - 6, baseY - q + 1], [cx, baseY - 2 * q - 2], [cx + hw + 6, baseY - q + 1]]), fill: "none", stroke: T.line, "stroke-width": 1 }, sv.svg);
    const g = K.svg("g", {}, sv.svg);
    const parts = [];
    if (cubes) {
      const unitH = maxH / max, gap = Math.min(6, unitH * 0.12);
      for (let k = 0; k < it.v; k++) { const cg = K.svg("g", {}, g); prism(cg, cx, it.current)(baseY - k * unitH, unitH - gap); parts.push(cg); }
    }
    const set = cubes ? null : prism(g, cx, it.current);
    if (set) set(baseY, 0);
    const vs = (S.approx ? "≈ " : "") + UI.fmt(it.v, Math.min(2, it.dec), it.grouped);
    const vSize = UI.fitSize(vs, colW - 6, n > 4 ? 26 : 32, 14, UI.F.bold);
    const vw = UI.el({ left: "0px", top: "0px", width: W + "px", height: "1px" }, card);   // rides the column top
    const val = UI.text(vw, vs, { left: (cx - colW / 2) + "px", width: colW + "px", textAlign: "center", top: (baseY - 2 * q - 12 - vSize * 1.2) + "px", fontSize: vSize + "px",
      lineHeight: (vSize * 1.2) + "px", color: it.current ? T.accent : T.ink, fontVariantNumeric: "tabular-nums" });
    const labs = lines[i].map((l, k) => UI.text(card, l, { left: (cx - colW / 2) + "px", width: colW + "px", textAlign: "center", top: (baseY + 18 + k * llh) + "px",
      fontSize: ls + "px", lineHeight: llh + "px", color: it.current ? T.ink : T.ink2 }));
    return { set, h, val, vw, labs, parts, g };
  });

  /* choreography: card rises, labels set; each column grows on its beat, its value riding on top */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (lab) UI.enter(tl, lab, t.inAt + 0.1, "mask", { d: 0.5 });
  if (unitEl) UI.enter(tl, unitEl, t.inAt + 0.18, "rise", { d: 0.45, dy: 8 });
  cols.forEach((c, i) => c.labs.forEach((e) => UI.enter(tl, e, t.inAt + 0.15 + i * 0.06, "rise", { d: 0.5, dy: 8 })));
  const at = UI.beats(n, Math.max(t.imp - 0.3, t.inAt + 0.25), t.exitAt - 0.9);
  cols.forEach((c, i) => {
    const b = at[i];
    if (c.set) {
      const st = { k: 0 }, d = 0.8;
      tl.fromTo(st, { k: 0 }, { k: 1, duration: d, ease: "expo.out", immediateRender: false, onUpdate: () => { c.set(baseY, c.h * st.k); c.vw.style.transform = `translateY(${-c.h * st.k}px)`; } }, b);
    } else {
      c.parts.forEach((p, k) => { tl.fromTo(p, { opacity: 0, y: -14 }, { opacity: 1, y: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, b + k * 0.06); tl.set(p, { opacity: 0 }, 0); });
      c.vw.style.transform = `translateY(${-c.h}px)`;
    }
    UI.enter(tl, c.val, b + (c.set ? 0.25 : c.parts.length * 0.06), "rise", { d: 0.45, dy: 8 });
  });
  UI.drift(tl, G, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
