/* sc_bump_chart: how the order of items changes across stages (categories, rounds, years),
   full screen. Spec:
   {stages: [..], items: [{name, ranks?: [..], values?: [..], current?}], lower_wins?: [<stage label or index>],
    title?, eyebrow?, beats?}
   Each item is a smooth band through its rank at every stage (rank 1 on top).  Ranks come from
   `ranks`, else from `values` per stage (most wins; least for `lower_wins` stages such as a
   price).  Names sit at both ends in the first and last order.  The bands draw stage by stage on
   the beats; the current item is lit in the accent, the others stay calm. */
SKINS.sc_bump_chart = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const low = (s) => String(s == null ? "" : s).toLocaleLowerCase("de").trim();
  const num = (x) => (typeof x === "number" ? x : x != null && UI.parse(x) ? UI.parse(x).num : NaN);
  const stages = (S.stages || []).map(String).slice(0, 7);
  const items = (S.items || []).filter((it) => it && it.name != null).slice(0, 8);
  const m = stages.length, n = items.length;
  if (m < 2 || n < 2) return;
  const inv = new Set((S.lower_wins || []).map((k) => (typeof k === "number" || /^\d+$/.test(String(k)) ? Number(k) : stages.findIndex((s) => low(s) === low(k)))));
  /* ranks per stage */
  const R = items.map(() => new Array(m).fill(0));
  for (let s = 0; s < m; s++) {
    const given = items.every((it) => Array.isArray(it.ranks) && isFinite(num(it.ranks[s])));
    if (given) { items.forEach((it, i) => { R[i][s] = Math.round(num(it.ranks[s])); }); continue; }
    const vs = items.map((it, i) => ({ i, v: Array.isArray(it.values) ? num(it.values[s]) : NaN }));
    vs.sort((a, b) => (isFinite(b.v) - isFinite(a.v)) || (inv.has(s) ? a.v - b.v : b.v - a.v) || a.i - b.i);
    vs.forEach((o, k) => { R[o.i][s] = k + 1; });
  }
  const maxRank = Math.max(n, ...R.flat());

  /* column heads: one size for all, up to two lines each */
  const headType = (hs0, w, max, min) => {
    const wrapH = (s, z) => { const L = [""]; s.split(/\s+/).filter(Boolean).forEach((wd) => { const k = L.length - 1, nx = L[k] ? L[k] + " " + wd : wd;
      if (!L[k] || UI.measure(nx, z, UI.F.bold, 0.12) <= w) L[k] = nx; else L.push(wd); }); return L; };
    let z = max;
    const ok = () => hs0.every((s) => { const L = wrapH(s, z); return L.length <= 2 && L.every((l) => UI.measure(l, z, UI.F.bold, 0.12) <= w); });
    while (z > min && !ok()) z -= 1;
    return { size: z, lines: hs0.map((s) => wrapH(s, z).slice(0, 2)) };
  };
  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);
  const X = 136, W = 1920 - X * 2, head = [];
  let y = 0;
  if (S.title || S.eyebrow) {
    y = 88;
    if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X, y, { size: 22, color: T.accent })); y += 40; }
    if (S.title) {                                   // one line if it fits at >= 40 px, else two lines (never off the frame)
      const tt = String(S.title), one = UI.fitSize(tt, W, 56, 40, UI.F.bold), two = UI.measure(tt, one, UI.F.bold) > W;
      const ts = two ? UI.fitSize(tt, W * 1.8, 48, 28, UI.F.bold) : one, nl = two ? 2 : 1;
      head.push(UI.text(cam, tt, { left: X + "px", top: y + "px", width: W + "px", fontSize: ts + "px", letterSpacing: "-0.01em", whiteSpace: "normal",
        lineHeight: "1.12", maxHeight: (ts * 1.12 * nl + 2) + "px", overflow: "hidden" }));
      y += ts * 1.12 * nl + ts * 0.1;
    }
    y += 24;
  }
  const hdY = y || 150, top = hdY + 70, bottom = 1080 - 100;
  const gapY = Math.min(110, (bottom - top) / Math.max(1, maxRank - 1 || 1));
  const y0 = top + Math.max(0, (bottom - top - gapY * (maxRank - 1)) / 2) * 0.8;
  const Yr = (r) => y0 + (r - 1) * gapY;
  const nameSz = Math.min(28, Math.round(gapY * 0.36));
  const LW = Math.min(360, Math.max(...items.map((it) => UI.measure(String(it.name), nameSz, UI.F.bold))) + 70);
  const x0 = X + LW, x1 = X + W - LW;
  const Xs = (s) => x0 + (x1 - x0) * s / (m - 1);
  /* stage headers + guides */
  const colW = Math.min(260, (x1 - x0) / (m - 1) - 16);
  const HT = headType(stages.map((s) => s.toUpperCase()), colW, 20, 12), hsz = HT.size;
  const guides = stages.map((s, k) => {
    const x = Xs(k), hl = HT.lines[k];
    const lab = UI.el({ left: (x - colW / 2) + "px", top: (hdY + 40 - hl.length * hsz * 1.3) + "px", width: colW + "px", height: (hl.length * hsz * 1.3) + "px" }, cam);
    hl.forEach((l, q) => UI.text(lab, l, { left: "0px", width: colW + "px", textAlign: "center", top: (q * hsz * 1.3) + "px", fontSize: hsz + "px",
      letterSpacing: "0.12em", color: T.ink2, overflow: "hidden", textOverflow: "ellipsis" }));
    const ln = UI.el({ left: (x - 0.5) + "px", top: (top - 30) + "px", width: "1px", height: (Yr(maxRank) - top + 60) + "px", background: T.line2, transformOrigin: "50% 0" }, cam);
    return { lab, ln };
  });
  const sv = K.svgBox(1920, 1080, cam, { left: "0px", top: "0px" });
  const order = items.map((_, i) => i).sort((a, b) => !!items[a].current - !!items[b].current);   // current drawn last
  const segs = [], nodes = [];
  order.forEach((i) => {
    const cur = !!items[i].current, col = cur ? T.accent : "rgba(255,255,255,.30)", sw = cur ? 9 : 6;
    for (let s = 1; s < m; s++) {
      const xa = Xs(s - 1), ya = Yr(R[i][s - 1]), xb = Xs(s), yb = Yr(R[i][s]), dx = (xb - xa) / 2;
      const d = `M${xa} ${ya} C${xa + dx} ${ya} ${xb - dx} ${yb} ${xb} ${yb}`;
      const p = K.svg("path", { d, fill: "none", stroke: col, "stroke-width": sw, "stroke-linecap": "round" }, sv.svg);
      const len = p.getTotalLength ? p.getTotalLength() : Math.hypot(xb - xa, yb - ya) * 1.2;
      p.setAttribute("stroke-dasharray", `${len} ${len}`); p.setAttribute("stroke-dashoffset", String(len));
      if (cur) p.style.filter = "drop-shadow(0 0 10px rgba(244,222,25,.35))";
      segs.push({ p, len, s });
    }
  });
  order.forEach((i) => {
    const cur = !!items[i].current;
    for (let s = 0; s < m; s++) {
      const r = cur ? 22 : 18, x = Xs(s), yy = Yr(R[i][s]);
      const g = UI.el({ left: (x - r) + "px", top: (yy - r) + "px", width: (r * 2) + "px", height: (r * 2) + "px", borderRadius: "50%", boxSizing: "border-box",
        background: cur ? T.accent : T.surfaceSolid, border: cur ? "none" : "2px solid rgba(255,255,255,.55)" }, cam);
      UI.text(g, String(R[i][s]), { left: "0px", top: "0px", width: (r * 2) + "px", height: (r * 2) + "px", lineHeight: (r * 2) + "px", textAlign: "center",
        fontSize: (cur ? 20 : 17) + "px", color: cur ? "#111" : T.ink, fontVariantNumeric: "tabular-nums" });
      nodes.push({ g, s });
    }
  });
  const names = [];
  items.forEach((it, i) => {
    const cur = !!it.current, s0 = String(it.name);
    [[0, "right"], [m - 1, "left"]].forEach(([s, al]) => {
      const sz = nameSz, w = LW - 64;   // one size; long names end in an ellipsis
      const x = al === "right" ? Xs(s) - 40 - w : Xs(s) + 40;
      names.push({ s, el: UI.text(cam, s0, { left: x + "px", top: (Yr(R[i][s]) - sz * 0.62) + "px", width: w + "px", fontSize: sz + "px", overflow: "hidden",
        textOverflow: "ellipsis", textAlign: al, color: cur ? T.accent : T.ink2 }) });
    });
  });

  /* choreography */
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  FT(cam, { scale: 1 }, { scale: 1.03, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.imp - 0.2, t.inAt + 0.3);
  const bt = UI.beats(m, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.55 * (m - 1)));
  guides.forEach((g, k) => {
    UI.enter(tl, g.lab, t.inAt + 0.15 + k * 0.06, "rise", { d: 0.5, dy: 8 });
    FT(g.ln, { scaleY: 0 }, { scaleY: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt + 0.15 + k * 0.06);
  });
  segs.forEach((sg) => FT(sg.p, { attr: { "stroke-dashoffset": sg.len } }, { attr: { "stroke-dashoffset": 0 }, duration: Math.max(0.3, Math.min(0.7, bt[sg.s] - bt[sg.s - 1])),
    ease: "power2.inOut", immediateRender: false }, bt[sg.s - 1] + 0.05));
  nodes.forEach((nd) => UI.enter(tl, nd.g, nd.s ? bt[nd.s - 1] + 0.05 + Math.max(0.3, Math.min(0.7, bt[nd.s] - bt[nd.s - 1])) - 0.1 : bt[0], "scale", { d: 0.35, from: 0.6 }));
  names.forEach((nm) => UI.enter(tl, nm.el, nm.s ? bt[m - 1] + 0.5 : bt[0], nm.s ? "rise" : "slide", { d: 0.5, dx: -20, dy: 8 }));
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
