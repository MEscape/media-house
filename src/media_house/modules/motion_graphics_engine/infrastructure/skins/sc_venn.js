/* sc_venn: two or three overlapping sets and what they share. Spec:
   {title?, sets: [{label, sub?}], overlap, beats?}
   Each set is a glass circle that settles in on its beat with its label; then the shared region
   (both / all three) fills in the accent and the `overlap` line is set below, joined to it by a
   hairline.  beats: one per set, plus one for the overlap. */
SKINS.sc_venn = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const sets = (S.sets || []).map((s) => (typeof s === "string" ? { label: s } : s)).filter((s) => s && has(s.label)).slice(0, 3);
  if (sets.length < 2) return;
  const three = sets.length === 3;
  const wrap = (s, size, fam, maxW) => {
    const words = String(s || "").split(/\s+/).filter(Boolean), out = [];
    let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam) > maxW) { out.push(cur); cur = w; } else cur = nx; }
    if (cur) out.push(cur);
    return out;
  };
  const setType = (s, maxW, max, min, maxLines, fam) => {
    let size = max, lines = wrap(s, size, fam, maxW);
    while (size > min && (lines.length > maxLines || lines.some((l) => UI.measure(l, size, fam) > maxW))) { size -= 1; lines = wrap(s, size, fam, maxW); }
    if (lines.length > maxLines) { lines = lines.slice(0, maxLines); lines[maxLines - 1] += "…"; }
    return { size, lines };
  };
  const W = 560, pad = 32, inner = W - pad * 2;
  const top = has(S.title) ? 88 : 24, DH = three ? 420 : 330;
  const ov = has(S.overlap) ? setType(String(S.overlap), inner - 16, 28, 17, 2, UI.F.bold) : null;
  const ovH = ov ? 40 + ov.lines.length * ov.size * 1.25 : 0;
  const H = top + DH + ovH + 28;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  const head = [];
  if (has(S.title)) {
    const tTxt = String(S.title).toUpperCase(), tSize = UI.fitSize(tTxt, inner, 20, 13, UI.F.bold, 0.14);
    const title = UI.label(card, tTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: inner });
    Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
    head.push(title, UI.hairline(card, 0, 72, W, { color: T.line2 }));
  }
  /* geometry (in the diagram box) */
  const cxm = W / 2;
  const r = three ? 128 : 150;
  const C = three ? [[cxm - 76, top + 150], [cxm + 76, top + 150], [cxm, top + 150 + 132]] : [[cxm - 96, top + DH / 2], [cxm + 96, top + DH / 2]];
  const sv = K.svgBox(W, H, card, { left: "0px", top: "0px" });
  const defs = K.svg("defs", {}, sv.svg);
  C.forEach((c, i) => { const cp = K.svg("clipPath", { id: "vn" + i }, defs); K.svg("circle", { cx: c[0], cy: c[1], r }, cp); });
  const circles = C.map((c) => {
    const g = K.svg("g", {}, sv.svg);
    K.svg("circle", { cx: c[0], cy: c[1], r, fill: "rgba(255,255,255,.07)", stroke: "rgba(255,255,255,.42)", "stroke-width": 1.5 }, g);
    return g;
  });
  const shared = K.svg("g", { "clip-path": "url(#vn0)", opacity: 0 }, sv.svg);
  const inner2 = three ? K.svg("g", { "clip-path": "url(#vn1)" }, shared) : shared;
  const last = C[three ? 2 : 1];
  const lens = K.svg("circle", { cx: last[0], cy: last[1], r, fill: T.accent, "fill-opacity": 0.92 }, inner2);
  lens.style.filter = "drop-shadow(0 0 14px rgba(244,222,25,.35))";
  /* set labels in the part of each circle that is its own */
  const dirs = three ? [[-1.05, -0.62], [1.05, -0.62], [0, 1.15]] : [[-1, 0], [1, 0]];
  const labels = sets.map((s, i) => {
    const [dx, dy] = dirs[i], lw = three ? 136 : 150;
    const lx = C[i][0] + dx * r * 0.42, ly = C[i][1] + dy * r * 0.42;
    const tt = setType(String(s.label), lw, 26, 14, three ? 3 : 2, UI.F.bold), lh = tt.size * 1.18;
    const subT = has(s.sub) ? setType(String(s.sub), lw, 17, 12, 2, UI.F.regular) : null, sh = subT ? subT.lines.length * subT.size * 1.25 + 4 : 0;
    const bh = tt.lines.length * lh + sh;
    const g = UI.el({ left: (lx - lw / 2) + "px", top: (ly - bh / 2) + "px", width: lw + "px", height: bh + "px" }, card);
    tt.lines.forEach((l, k) => UI.text(g, l, { left: "0px", width: lw + "px", textAlign: "center", top: (k * lh) + "px", fontSize: tt.size + "px", lineHeight: lh + "px" }));
    if (subT) subT.lines.forEach((l, k) => UI.text(g, l, { left: "0px", width: lw + "px", textAlign: "center", top: (tt.lines.length * lh + 4 + k * subT.size * 1.25) + "px",
      fontSize: subT.size + "px", fontFamily: UI.F.regular, color: T.ink2 }));
    return g;
  });
  /* overlap line below, joined to the shared region */
  let ovG = null, conn = null;
  if (ov) {
    const sx = cxm, sy = C[0][1];
    const oy = top + DH + 26;
    if (!three) {                                    // three sets: the shared centre is unmistakable, no leader line through a label
      conn = UI.el({ left: (sx - 1) + "px", top: (sy + 60) + "px", width: "2px", height: Math.max(0, oy - 10 - sy - 60) + "px",
        background: T.accent, transformOrigin: "50% 0" }, card);
      const dot = UI.el({ left: (sx - 5) + "px", top: (sy + 60 - 5) + "px", width: "10px", height: "10px", borderRadius: "50%", background: "#111" }, card);
      conn._dot = dot;
    }
    ovG = UI.el({ left: pad + "px", top: oy + "px", width: inner + "px", height: (ov.lines.length * ov.size * 1.25) + "px" }, card);
    ov.lines.forEach((l, k) => UI.text(ovG, l, { left: "0px", width: inner + "px", textAlign: "center", top: (k * ov.size * 1.25) + "px", fontSize: ov.size + "px",
      lineHeight: (ov.size * 1.25) + "px", color: T.accent }));
  }

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  head.forEach((h2, k) => UI.enter(tl, h2, t.inAt + 0.1 + k * 0.05, "rise", { d: 0.45, dy: 8 }));
  const n = sets.length, hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.25, hasBeats ? 0 : t.imp - 0.3);
  const starts = UI.beats(n + 1, first, hasBeats ? t.exitAt - 0.8 : Math.min(t.exitAt - 0.8, first + 0.35 * n));
  circles.forEach((c, i) => {
    tl.set(c, { opacity: 0, scale: 0.9, transformOrigin: "50% 50%" }, 0);
    tl.fromTo(c, { opacity: 0, scale: 0.9, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, starts[i]);
    UI.enter(tl, labels[i], starts[i] + 0.12, "rise", { d: 0.5, dy: 10 });
  });
  tl.set(shared, { attr: { opacity: 0 } }, 0);
  tl.fromTo(shared, { attr: { opacity: 0 } }, { attr: { opacity: 1 }, duration: 0.45, ease: "power2.out", immediateRender: false }, starts[n]);
  labels.forEach((l) => tl.to(l, { opacity: 0.85, duration: 0.3 }, starts[n]));
  if (ovG) {
    if (conn) {
      tl.set(conn, { scaleY: 0 }, 0);
      tl.fromTo(conn, { scaleY: 0 }, { scaleY: 1, duration: 0.45, ease: "expo.out", immediateRender: false }, starts[n] + 0.15);
      UI.enter(tl, conn._dot, starts[n] + 0.12, "scale", { d: 0.3, from: 0.5 });
    }
    UI.enter(tl, ovG, starts[n] + 0.3, "rise", { d: 0.5, dy: 10 });
  }
  UI.drift(tl, G, starts[n] + 0.6, t.exitAt);
  UI.leave(tl, card);
};
