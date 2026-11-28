/* sc_donut: parts of a whole as a donut with a legend. Spec:
   {title?, unit?, slices: [{label, value, current?}], center?: {value?, label?}, beats?}
   Segments sweep in clockwise on their beats (current slice in the accent, the others in calm
   greys); the legend rows (label, value, share) build with them.  The centre shows the current
   slice's share, else the total (or `center` when given).  More than six slices: the smallest
   are summed into "Weitere". */
SKINS.sc_donut = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  let sl = (S.slices || []).filter((s) => s && has(s.label) && has(s.value) && UI.parse(s.value) && UI.parse(s.value).num > 0)
    .map((s) => ({ label: String(s.label), v: UI.parse(s.value), cur: !!s.current }));
  if (!sl.length) return;
  if (sl.length > 6) {
    const keep = sl.slice().sort((a, b) => (b.cur - a.cur) || (b.v.num - a.v.num)).slice(0, 5), rest = sl.filter((s) => !keep.includes(s));
    const dec = Math.max(...rest.map((s) => s.v.dec));
    sl = sl.filter((s) => keep.includes(s)).concat([{ label: "Weitere", v: { num: rest.reduce((a, s) => a + s.v.num, 0), dec, grouped: false, pre: "", suf: "" }, cur: false }]);
  }
  const n = sl.length, sum = sl.reduce((a, s) => a + s.v.num, 0);
  const unit = has(S.unit) ? String(S.unit) : (sl[0].v.suf || "");
  const dec = Math.max(...sl.map((s) => s.v.dec)), grouped = sum >= 10000;
  const greys = ["rgba(255,255,255,.74)", "rgba(255,255,255,.52)", "rgba(255,255,255,.36)", "rgba(255,255,255,.24)", "rgba(255,255,255,.16)", "rgba(255,255,255,.10)"];
  let gi = 0; sl.forEach((s) => { s.col = s.cur ? T.accent : greys[gi++ % greys.length]; });
  const pct = (v) => { const p = 100 * v / sum; return (p < 10 && p % 1 ? UI.fmt(p, 1) : UI.fmt(Math.round(p), 0)) + " %"; };

  const W = 560, pad = 32, inner = W - pad * 2, D = 300, rowH = 50;
  const hasHead = has(S.title);
  const top = hasHead ? 84 : 32;
  const H = top + D + 28 + n * rowH + 20;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let title = null, divider = null;
  if (hasHead) {
    const tTxt = String(S.title).toUpperCase(), tSize = UI.fitSize(tTxt, inner, 20, 13, UI.F.bold, 0.14);
    title = UI.label(card, tTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: inner });
    Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
    divider = UI.hairline(card, 0, 72, W, { color: T.line2 });
  }

  /* ring */
  const sw = 46, rr = (D - sw) / 2, circ = 2 * Math.PI * rr, gap = n > 1 ? 4 : 0;
  const sv = K.svgBox(D, D, card, { left: ((W - D) / 2) + "px", top: top + "px" });
  K.svg("circle", { cx: D / 2, cy: D / 2, r: rr, fill: "none", stroke: T.line2, "stroke-width": sw }, sv.svg);
  let acc = 0;
  const segs = sl.map((s) => {
    const len = Math.max(0.5, circ * s.v.num / sum - gap);
    const c = K.svg("circle", { cx: D / 2, cy: D / 2, r: rr, fill: "none", stroke: s.col, "stroke-width": sw,
      "stroke-dasharray": `0 ${circ}`, transform: `rotate(${-90 + 360 * acc / sum} ${D / 2} ${D / 2})` }, sv.svg);
    if (s.cur) c.style.filter = "drop-shadow(0 0 10px rgba(244,222,25,.30))";
    acc += s.v.num;
    return { c, len };
  });
  /* centre */
  const curS = sl.find((s) => s.cur);
  const cv = S.center && has(S.center.value) ? String(S.center.value)
    : curS ? pct(curS.v.num) : UI.fmt(sum, dec, grouped) + (unit ? " " + unit : "");
  const cl = S.center && has(S.center.label) ? String(S.center.label) : curS ? curS.label : "gesamt";
  const cIn = D - sw * 2 - 24;
  const cvs = UI.fitSize(cv, cIn, 52, 20, UI.F.bold);
  const cls = UI.fitSize(cl.toUpperCase(), cIn - 8, 16, 11, UI.F.bold, 0.14);
  const cvEl = UI.text(card, cv, { left: ((W - D) / 2) + "px", width: D + "px", textAlign: "center", top: (top + D / 2 - cvs * 0.72) + "px",
    fontSize: cvs + "px", fontVariantNumeric: "tabular-nums", color: curS ? T.accent : T.ink });
  const clEl = UI.label(card, cl, (W - D) / 2 + sw + 12, top + D / 2 + cvs * 0.5, { size: cls, color: T.ink2, w: D - sw * 2 - 24, align: "center" });
  Object.assign(clEl.style, { overflow: "hidden", textOverflow: "ellipsis" });

  /* legend */
  const ly = top + D + 28;
  const rows = sl.map((s, i) => {
    const g = UI.el({ left: "0px", top: (ly + i * rowH) + "px", width: W + "px", height: rowH + "px" }, card);
    UI.el({ left: pad + "px", top: "17px", width: "14px", height: "14px", borderRadius: "4px", background: s.col }, g);
    const pTxt = pct(s.v.num), vTxt = UI.fmt(s.v.num, s.v.dec, s.v.grouped) + (unit ? " " + unit : "");
    const pW = 86, vW = Math.min(170, UI.measure(vTxt, 20, UI.F.regular) + 4);
    UI.text(g, pTxt, { left: (W - pad - pW) + "px", width: pW + "px", textAlign: "right", top: "11px", fontSize: "22px", color: s.cur ? T.accent : T.ink, fontVariantNumeric: "tabular-nums" });
    UI.text(g, vTxt, { left: (W - pad - pW - 16 - vW) + "px", width: vW + "px", textAlign: "right", top: "13px", fontSize: "19px", fontFamily: UI.F.regular, color: T.ink3,
      fontVariantNumeric: "tabular-nums", overflow: "hidden" });
    const lW = inner - 28 - pW - 16 - vW - 16, ls = 20;   // one size for every row; long labels end in an ellipsis
    UI.text(g, s.label, { left: (pad + 28) + "px", top: (25 - ls * 0.6) + "px", fontSize: ls + "px", width: lW + "px", overflow: "hidden", textOverflow: "ellipsis",
      fontFamily: s.cur ? UI.F.bold : UI.F.regular, color: s.cur ? T.ink : T.ink2 });
    if (i) UI.hairline(g, pad, 0, inner, { color: T.line2 });
    return g;
  });

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (title) UI.enter(tl, title, t.inAt + 0.1, "mask", { d: 0.5 });
  if (divider) { tl.set(divider, { scaleX: 0 }, 0); tl.fromTo(divider, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.12); }
  UI.enter(tl, sv.box, t.inAt + 0.1, "scale", { d: 0.6, from: 0.94 });
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.3, hasBeats ? 0 : t.imp - 0.3);
  const starts = UI.beats(n, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.16 * (n - 1)));
  segs.forEach((s, i) => {
    const st = { k: 0 };
    tl.fromTo(st, { k: 0 }, { k: 1, duration: 0.7, ease: "power3.out", immediateRender: false,
      onUpdate: () => s.c.setAttribute("stroke-dasharray", `${s.len * st.k} ${circ}`) }, starts[i]);
    UI.enter(tl, rows[i], starts[i], "rise", { d: 0.45, dy: 8 });
  });
  const cAt = curS ? starts[sl.indexOf(curS)] + 0.3 : starts[n - 1] + 0.3;
  UI.enter(tl, cvEl, cAt, "rise", { d: 0.5, dy: 10 });
  UI.enter(tl, clEl, cAt + 0.08, "rise", { d: 0.5, dy: 8 });
  UI.drift(tl, G, starts[n - 1] + 0.5, t.exitAt);
  UI.leave(tl, card);
};
