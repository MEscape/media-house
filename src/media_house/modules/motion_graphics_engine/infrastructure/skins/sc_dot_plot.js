/* sc_dot_plot: one dot per item on a shared axis (a Cleveland dot plot). Spec:
   {title, unit?, items: [{label, value, current?}], approx?, note?, beats?}
   Each row is a label and a hairline track; the dot glides along the shared axis to its value on
   its beat, the value set beside it.  The axis spans the data (nice numbers, not from zero), so
   close values stay apart: the part for "how far apart are they", where `bars` shows sizes. */
SKINS.sc_dot_plot = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const its = (S.items || []).filter((b) => b && has(b.label) && has(b.value) && UI.parse(b.value)).slice(0, 8)
    .map((b) => ({ label: String(b.label), v: UI.parse(b.value), cur: !!b.current }));
  if (!its.length) return;
  const n = its.length, approx = S.approx ? "≈ " : "";
  const unit = has(S.unit) ? String(S.unit) : (its[0].v.suf || "");
  const W = 560, pad = 32, inner = W - pad * 2;
  const lo0 = Math.min(...its.map((b) => b.v.num)), hi0 = Math.max(...its.map((b) => b.v.num));
  const span = (hi0 - lo0) || Math.abs(hi0) || 1;
  const raw = span / 3, mag = Math.pow(10, Math.floor(Math.log10(raw))), nr = raw / mag;
  const step = (nr <= 1 ? 1 : nr <= 2 ? 2 : nr <= 2.5 ? 2.5 : nr <= 5 ? 5 : 10) * mag;
  let lo = Math.floor((lo0 - span * 0.08) / step) * step; if (lo0 >= 0 && lo < 0) lo = 0;
  const hi = Math.ceil((hi0 + span * 0.08) / step) * step;
  const stepDec = Number.isInteger(step) ? 0 : (String(step).split(".")[1] || "").length;
  const ticks = []; for (let v = lo; v <= hi + 1e-9; v += step) ticks.push(v);
  const foot = (S.approx ? "≈ Näherung" : "") + (S.approx && has(S.note) ? "  ·  " : "") + (has(S.note) ? String(S.note) : "");
  const rowH = n <= 4 ? 64 : n <= 6 ? 56 : 48, fs = n <= 6 ? 20 : 18;
  const top = 92, chartH = n * rowH, H = top + chartH + 40 + (foot ? 34 : 0) + 16;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  const unitTxt = unit ? unit.toUpperCase() : "", unitW = unitTxt ? UI.measure(unitTxt, 16, UI.F.bold, 0.14) : 0;
  const tTxt = String(S.title || "").toUpperCase(), tW = inner - (unitW ? unitW + 24 : 0);
  const tSize = UI.fitSize(tTxt, tW, 20, 13, UI.F.bold, 0.14);
  const title = UI.label(card, tTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: tW });
  Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
  const unitEl = unitTxt ? UI.label(card, unitTxt, W - pad - unitW - 2, 35, { size: 16, color: T.ink3, w: unitW + 2, align: "right" }) : null;
  const divider = UI.hairline(card, 0, 72, W, { color: T.line2 });

  /* geometry: label column, then the axis */
  const vals = its.map((b) => approx + UI.fmt(b.v.num, b.v.dec, b.v.grouped));
  const valW = Math.max(...vals.map((s) => UI.measure(s, fs, UI.F.bold))) + 14;
  const labW = Math.min(200, Math.max(...its.map((b) => UI.measure(b.label, fs, b.cur ? UI.F.bold : UI.F.regular))) + 16);
  const ax0 = pad + labW + 8, ax1 = W - pad - valW - 4, aw = ax1 - ax0;
  const X = (v) => ax0 + aw * (v - lo) / ((hi - lo) || 1);
  const grid = ticks.map((v, k) => {
    const x = Math.round(X(v));
    const line = UI.el({ left: x + "px", top: (top - 8) + "px", width: "1px", height: (chartH + 8) + "px", background: k ? T.line2 : T.line, transformOrigin: "50% 0" }, card);
    const s = UI.fmt(v, stepDec, true), w = UI.measure(s, 14, UI.F.regular);
    const lab = UI.text(card, s, { left: Math.min(x - w / 2, W - pad - w) + "px", top: (top + chartH + 10) + "px", fontSize: "14px", fontFamily: UI.F.regular,
      color: T.ink3, fontVariantNumeric: "tabular-nums" });
    return { line, lab };
  });
  const rows = its.map((b, i) => {
    const cy = top + i * rowH + rowH / 2;
    const g = UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px" }, card);
    const ls = fs;   // one size for every row; long names end in an ellipsis
    UI.text(g, b.label, { left: pad + "px", top: (cy - ls * 0.62) + "px", width: (labW - 8) + "px", fontSize: ls + "px", overflow: "hidden", textOverflow: "ellipsis",
      fontFamily: b.cur ? UI.F.bold : UI.F.regular, color: b.cur ? T.ink : T.ink2 });
    UI.el({ left: ax0 + "px", top: (cy - 0.5) + "px", width: aw + "px", height: "1px", background: "rgba(255,255,255,.10)" }, g);
    const x = X(b.v.num), r = b.cur ? 11 : 8;
    const stem = UI.el({ left: ax0 + "px", top: (cy - 1) + "px", width: Math.max(0, x - ax0) + "px", height: "2px", background: b.cur ? "rgba(244,222,25,.55)" : "rgba(255,255,255,.22)",
      transformOrigin: "0 50%" }, g);
    const dot = UI.el({ left: (x - r) + "px", top: (cy - r) + "px", width: (r * 2) + "px", height: (r * 2) + "px", borderRadius: "50%", boxSizing: "border-box",
      background: b.cur ? T.accent : T.surfaceSolid, border: b.cur ? "none" : "2.5px solid rgba(255,255,255,.82)",
      boxShadow: b.cur ? "0 0 16px rgba(244,222,25,.4)" : "none" }, g);
    const val = UI.text(g, vals[i], { left: (ax1 + 14) + "px", top: (cy - fs * 0.62) + "px", fontSize: fs + "px", color: b.cur ? T.accent : T.ink, fontVariantNumeric: "tabular-nums" });
    return { g, dot, stem, val, x, b };
  });
  const footEl = foot ? UI.text(card, foot, { left: pad + "px", top: (H - 42) + "px", fontSize: "16px", fontFamily: UI.F.regular, color: T.ink3,
    width: inner + "px", overflow: "hidden", textOverflow: "ellipsis", letterSpacing: "0.02em" }) : null;

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  UI.enter(tl, title, t.inAt + 0.1, "mask", { d: 0.5 });
  if (unitEl) UI.enter(tl, unitEl, t.inAt + 0.18, "rise", { d: 0.45, dy: 8 });
  tl.set(divider, { scaleX: 0 }, 0);
  tl.fromTo(divider, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.12);
  grid.forEach((gr, k) => {
    tl.set(gr.line, { scaleY: 0 }, 0);
    tl.fromTo(gr.line, { scaleY: 0 }, { scaleY: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.15 + k * 0.05);
    UI.enter(tl, gr.lab, t.inAt + 0.25 + k * 0.05, "rise", { d: 0.4, dy: 6 });
  });
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.3, hasBeats ? 0 : t.imp - 0.25);
  const starts = UI.beats(n, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.12 * (n - 1)));
  rows.forEach((r, i) => {
    const at = starts[i];
    UI.enter(tl, r.g, at, "rise", { d: 0.45, dy: 8 });
    tl.set(r.stem, { scaleX: 0 }, 0);
    tl.fromTo(r.stem, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, at + 0.05);
    tl.set(r.dot, { x: ax0 - r.x }, 0);
    tl.fromTo(r.dot, { x: ax0 - r.x }, { x: 0, duration: 0.8, ease: "expo.out", immediateRender: false }, at + 0.05);
    UI.roll(tl, r.val, lo, r.b.v.num, at + 0.05, 0.8, { dec: r.b.v.dec, grouped: r.b.v.grouped, pre: approx });
  });
  if (footEl) UI.enter(tl, footEl, starts[n - 1] + 0.3, "rise", { d: 0.4, dy: 6 });
  UI.drift(tl, G, starts[n - 1] + 0.5, t.exitAt);
  UI.leave(tl, card);
};
