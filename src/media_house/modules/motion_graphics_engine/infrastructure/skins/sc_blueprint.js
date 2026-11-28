/* sc_blueprint: a clean technical drawing of a box with dimension lines, full screen. Spec:
   {width, height, depth?, unit?, title?, eyebrow?, notes?: [[label, value], ...], beats?}
   White line art draws itself on the dark grid: the front face, then the depth (oblique, 30 deg,
   half scale), hidden edges dashed; then the dimension lines with extension lines and ticks, each
   value set in the accent (beats: the moments width, height, depth are spoken).  Proportions come
   from the numbers (a very thin side is kept visible).  Title and notes sit in a column right. */
SKINS.sc_blueprint = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  const val = (v) => { const p = v == null || v === "" ? null : UI.parse(v); return p && p.num > 0 ? p : null; };
  const pw = val(S.width), ph = val(S.height), pd = val(S.depth);
  const unit = S.unit != null ? String(S.unit).trim() : "";
  const show = (p) => UI.fmt(p.num, Math.min(2, p.dec || 0), p.num >= 1000) + (unit ? " " + unit : "");
  const wrap = (s, size, fam, w) => {
    const out = []; let c = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = c ? c + " " + wd : wd;
      if (c && UI.measure(nx, size, fam) > w) { out.push(c); c = wd; } else c = nx;
    }
    if (c) out.push(c);
    return out;
  };

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "40% 50%" }, root);

  /* ---------- right column: eyebrow, title, notes ---------- */
  const notes = (S.notes || []).filter((r) => Array.isArray(r) && r.length >= 2 && String(r[1] == null ? "" : r[1]).trim()).slice(0, 6);
  const CX = 1290, CW = 1920 - 136 - CX, colEls = [];
  let colH = 0;
  const eyebrow = S.eyebrow ? String(S.eyebrow) : "", title = S.title ? String(S.title).trim() : "";
  let tSize = 48, tLines = [];
  if (title) { while (tSize > 28 && wrap(title, tSize, UI.F.bold, CW).length > 3) tSize -= 2; tLines = wrap(title, tSize, UI.F.bold, CW).slice(0, 3); }
  const tlh = Math.round(tSize * 1.15);
  colH = (eyebrow ? 44 : 0) + tLines.length * tlh + (notes.length ? 36 + notes.length * 60 : 0);
  let cy = Math.round((1080 - colH) / 2);
  if (eyebrow) { colEls.push(UI.label(cam, eyebrow, CX, cy, { size: 22, color: T.accent })); cy += 44; }
  tLines.forEach((l) => { colEls.push(UI.text(cam, l, { left: CX + "px", top: cy + "px", fontSize: tSize + "px", lineHeight: tlh + "px", letterSpacing: "-0.01em" })); cy += tlh; });
  if (notes.length) {
    cy += 20;
    notes.forEach((r, i) => {
      const g = UI.el({ left: CX + "px", top: cy + "px", width: CW + "px", height: "60px" }, cam);
      UI.hairline(g, 0, 0, CW, { color: i ? T.line2 : T.line });
      const v = String(r[1]), vs = UI.fitSize(v, CW * 0.55, 26, 16, UI.F.bold), vw = Math.min(CW * 0.55, UI.measure(v, vs, UI.F.bold));
      let l = String(r[0] == null ? "" : r[0]); const lw = CW - vw - 24;
      while (l.length > 1 && UI.measure(l, 22, UI.F.regular) > lw) l = l.slice(0, -2) + "…";
      UI.text(g, l, { left: "0px", top: "17px", fontSize: "22px", lineHeight: "28px", fontFamily: UI.F.regular, color: T.ink2 });
      UI.text(g, v, { left: (CW - vw - 2) + "px", width: (vw + 2) + "px", textAlign: "right", top: "16px", fontSize: vs + "px", lineHeight: "30px", fontVariantNumeric: "tabular-nums" });
      colEls.push(g); cy += 60;
    });
  }

  /* ---------- the drawing (oblique projection) ---------- */
  const big = Math.max(pw ? pw.num : 0, ph ? ph.num : 0, pd ? pd.num : 0) || 1;
  const keep = (p) => (p ? Math.max(p.num, big * 0.12) : big * 0.6);
  const w = keep(pw), h = keep(ph), dp = pd ? keep(pd) : 0;
  const c30 = Math.cos(Math.PI / 6), s30 = 0.5, k = 0.5;
  const AX = 150, AY = 150, AW = CX - 120 - AX, AH = 1080 - 150 - AY;     // drawing area incl. dimension room
  const m = 110;                                                          // room for dimension lines
  const sc = Math.min((AW - m * 2) / (w + dp * k * c30), (AH - m * 2) / (h + dp * k * s30));
  const Wd = w * sc, Hd = h * sc, dx = dp * k * c30 * sc, dy = -dp * k * s30 * sc;
  const x0 = AX + (AW - (Wd + dx)) / 2, y0 = AY + (AH - (Hd - dy)) / 2 + Hd - dy;   // front bottom-left
  const sv = K.svgBox(1920, 1080, cam, { left: "0px", top: "0px" });
  const line = (pts, o) => {
    o = o || {};
    const d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join("");
    return K.svg("path", { d, fill: "none", stroke: o.color || "rgba(255,255,255,.92)", "stroke-width": o.w || 2.5, "stroke-linecap": "round", "stroke-linejoin": "round",
      pathLength: 1, "stroke-dasharray": "1 2", "stroke-dashoffset": 1, opacity: o.opacity == null ? 1 : o.opacity }, sv.svg);
  };
  const A = [x0, y0], B = [x0 + Wd, y0], C = [x0 + Wd, y0 - Hd], D = [x0, y0 - Hd];
  const sh = (p) => [p[0] + dx, p[1] + dy];
  const edges = [line([A, B, C, D, A], { w: 3 })];
  const depthEdges = [], hidden = [];
  if (dp) {
    depthEdges.push(line([D, sh(D), sh(C), C], { w: 3 }), line([B, sh(B), sh(C)], { w: 3 }));
    hidden.push(K.svg("path", { d: `M${A[0]} ${A[1]}L${sh(A)[0]} ${sh(A)[1]}L${sh(B)[0]} ${sh(B)[1]}M${sh(A)[0]} ${sh(A)[1]}L${sh(D)[0]} ${sh(D)[1]}`, fill: "none",
      stroke: "rgba(255,255,255,.34)", "stroke-width": 1.5, "stroke-dasharray": "8 8" }, sv.svg));
  }
  /* dimension: from p to q, offset by n (unit normal * px); extension lines, 45 deg ticks, label */
  const dims = [];
  const dim = (p, q, nx, ny, off, text) => {
    const a = [p[0] + nx * off, p[1] + ny * off], b = [q[0] + nx * off, q[1] + ny * off];
    const ext = [line([[p[0] + nx * 10, p[1] + ny * 10], [p[0] + nx * (off + 12), p[1] + ny * (off + 12)]], { w: 1.5, color: "rgba(255,255,255,.55)" }),
      line([[q[0] + nx * 10, q[1] + ny * 10], [q[0] + nx * (off + 12), q[1] + ny * (off + 12)]], { w: 1.5, color: "rgba(255,255,255,.55)" })];
    const ux = (b[0] - a[0]) / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1), uy = (b[1] - a[1]) / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1);
    const tk = (c) => [[c[0] - (ux + nx) * 7, c[1] - (uy + ny) * 7], [c[0] + (ux + nx) * 7, c[1] + (uy + ny) * 7]];
    const main = line([a, b], { w: 1.75, color: "rgba(255,255,255,.75)" }), ticks = [line(tk(a), { w: 2.5 }), line(tk(b), { w: 2.5 })];
    const size = 30, tw = Math.ceil(UI.measure(text, size, UI.F.bold)) + 28, th = 46;
    const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
    const lab = UI.el({ left: (mx - tw / 2) + "px", top: (my - th / 2) + "px", width: tw + "px", height: th + "px", borderRadius: T.r.sm + "px", background: T.surfaceSolid,
      border: `1px solid ${T.line}`, boxSizing: "border-box" }, cam);
    UI.text(lab, text, { left: "0px", top: "0px", width: tw + "px", height: th + "px", lineHeight: th + "px", textAlign: "center", fontSize: size + "px", color: T.accent,
      fontVariantNumeric: "tabular-nums" });
    dims.push({ parts: [...ext, main, ...ticks], lab });
  };
  if (pw) dim(A, B, 0, 1, 64, show(pw));
  if (ph) dim(A, D, -1, 0, 64, show(ph));
  if (pd && dp) dim(B, sh(B), s30, c30, 56, show(pd));
  /* corner registration marks of the sheet */
  const marks = [[AX, AY], [AX + AW, AY], [AX, AY + AH], [AX + AW, AY + AH]].map((p, i) => {
    const sx = i % 2 ? -1 : 1, sy = i > 1 ? -1 : 1;
    return line([[p[0], p[1] + 22 * sy], [p[0], p[1]], [p[0] + 22 * sx, p[1]]], { w: 1.5, color: "rgba(255,255,255,.35)" });
  });

  /* ---------- choreography ---------- */
  FT(cam, { scale: 1 }, { scale: 1.025, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  const draw = (p, at, d) => FT(p, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: d, ease: "power2.inOut", immediateRender: false }, at);
  marks.forEach((p, i) => draw(p, t.inAt + 0.05 + i * 0.05, 0.4));
  colEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.15 + i * 0.06, "rise", { d: 0.55, dy: 12 }));
  const d0 = Math.max(t.inAt + 0.15, t.imp - 0.45);
  edges.forEach((p) => draw(p, d0, 0.85));
  depthEdges.forEach((p, i) => draw(p, d0 + 0.55 + i * 0.12, 0.55));
  hidden.forEach((p) => { tl.set(p, { opacity: 0 }, 0); tl.to(p, { opacity: 1, duration: 0.4 }, d0 + 0.95); });
  const at = UI.beats(dims.length, d0 + 0.9, t.exitAt - 0.6);
  dims.forEach((dm, i) => {
    dm.parts.forEach((p, k2) => draw(p, at[i] + k2 * 0.04, 0.45));
    UI.enter(tl, dm.lab, at[i] + 0.25, "scale", { d: 0.45, from: 0.9 });
  });
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
