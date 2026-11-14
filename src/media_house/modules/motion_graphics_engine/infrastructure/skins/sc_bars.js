/* sc_bars: horizontal bars of one measure. Spec:
   {title, unit, bars: [{label, value, current?, ghost?}], approx?, note?, beats?}
   An editorial bar chart: a nice-number axis with faint gridlines, one row per bar (label, value,
   bar), the current bar in the accent.  `ghost` draws the previous value as a dashed outline and
   shows the delta, so a change reads at a glance.  Bars grow on their beats (beats[i]; without
   beats a short stagger after the entrance); each value counts up with its bar. */
SKINS.sc_bars = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  /* local helper: s wrapped into at most two measured lines (tracking em counted), last line ellipsized */
  const wrap2 = (s, size, fam, w, em) => {
    const toks = [], re = /(\s*)([^\s-]+-?|-)/g; let m;
    while ((m = re.exec(String(s)))) toks.push([m[1] ? " " : "", m[2]]);
    const L = [""], fits = (t) => UI.measure(t, size, fam, em) <= w;
    toks.forEach(([sp, tk]) => { const k = L.length - 1, t = L[k] ? L[k] + sp + tk : tk; if (!L[k] || fits(t)) L[k] = t; else L.push(tk); });
    const out = L.slice(0, 2);
    if (L.length > 2) out[1] += " " + L.slice(2).join(" ");
    return out.map((ln) => { if (fits(ln)) return ln; let x = ln; while (x.length > 1 && !fits(x + "…")) x = x.slice(0, -1); return x.trimEnd() + "…"; }).join("\n");
  };
  const has = (v) => v != null && String(v).trim() !== "";
  const pz = (v) => (has(v) ? UI.parse(v) : null);
  const bars = (S.bars || []).filter((b) => b && has(b.label) && pz(b.value)).map((b) => {
    const v = pz(b.value), g = pz(b.ghost);
    return { label: String(b.label), v, g, cur: !!b.current };
  });
  if (!bars.length) return;
  const n = bars.length, approx = S.approx ? "≈ " : "";
  const unit = has(S.unit) ? String(S.unit) : (bars[0].v.suf || "");
  const W = 560, pad = 32, inner = W - pad * 2;
  const rowH = n <= 4 ? 72 : n <= 6 ? 64 : Math.max(44, Math.floor(448 / n));
  const fs = rowH >= 64 ? 22 : rowH >= 56 ? 20 : 18;
  /* nice axis */
  const vmax = Math.max(...bars.map((b) => Math.max(b.v.num, b.g ? b.g.num : 0)), 0) || 1;
  const raw = vmax / 4, mag = Math.pow(10, Math.floor(Math.log10(raw))), nr = raw / mag;
  const stepV = (nr <= 1 ? 1 : nr <= 2 ? 2 : nr <= 2.5 ? 2.5 : nr <= 5 ? 5 : 10) * mag;
  const axisMax = Math.ceil(vmax / stepV - 1e-9) * stepV;
  const ticks = []; for (let v = 0; v <= axisMax + 1e-9; v += stepV) ticks.push(v);
  const stepDec = Number.isInteger(stepV) ? 0 : (String(stepV).split(".")[1] || "").length;
  const foot = (S.approx ? "≈ Näherung" : "") + (S.approx && has(S.note) ? "  ·  " : "") + (has(S.note) ? String(S.note) : "");
  const top = 84, chartH = n * rowH, H = top + chartH + 36 + (foot ? 36 : 0) + 20;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);

  /* header */
  const unitTxt = unit ? String(unit).toUpperCase() : "";
  const unitW = unitTxt ? UI.measure(unitTxt, 16, UI.F.bold, 0.14) : 0;
  /* title: one line as large as fits (20..15 px), else two lines at 15 px */
  const tTxt = String(S.title || "").toUpperCase(), tW = inner - (unitW ? unitW + 24 : 0);
  const tSize = UI.fitSize(tTxt, tW, 20, 15, UI.F.bold, 0.14);
  const title = UI.label(card, tTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: tW });
  if (UI.measure(tTxt, tSize, UI.F.bold, 0.14) > tW) {
    title.textContent = wrap2(tTxt, 15, UI.F.bold, tW, 0.14);
    Object.assign(title.style, { top: "25px", whiteSpace: "pre", lineHeight: "19px", height: "38px" });
  }
  const unitEl = unitTxt ? UI.label(card, unitTxt, W - pad - unitW - 2, 35, { size: 16, color: T.ink3, w: unitW + 2, align: "right" }) : null;
  const divider = UI.hairline(card, 0, 72, W, { color: T.line2 });

  /* gridlines + tick labels */
  const xOf = (v) => pad + inner * (v / axisMax);
  const grid = ticks.map((v, k) => {
    const x = Math.round(xOf(v));
    const line = UI.el({ left: x + "px", top: top + "px", width: "1px", height: (chartH + 4) + "px", background: k ? T.line2 : T.line, transformOrigin: "50% 0" }, card);
    const txt = UI.fmt(v, stepDec, true);
    const w = UI.measure(txt, 14, UI.F.regular);
    const lx = k === 0 ? x : k === ticks.length - 1 ? x - w : x - w / 2;
    const lab = UI.text(card, txt, { left: lx + "px", top: (top + chartH + 12) + "px", fontSize: "14px", fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" });
    return { line, lab };
  });

  /* rows */
  const barH = rowH >= 64 ? 12 : 10, barY = Math.round(rowH - barH - (rowH >= 64 ? 14 : 10));
  const rows = bars.map((b, i) => {
    const g = UI.el({ left: "0px", top: (top + i * rowH) + "px", width: W + "px", height: rowH + "px" }, card);
    const valTxt = approx + UI.fmt(b.v.num, b.v.dec, b.v.grouped);
    const vW = UI.measure(valTxt, fs, UI.F.bold);
    const value = UI.text(g, valTxt, { left: (W - pad - vW - 2) + "px", width: (vW + 2) + "px", textAlign: "right", top: (barY - fs * 1.15 - 6) + "px", fontSize: fs + "px",
      color: b.cur ? T.accent : T.ink2, fontVariantNumeric: "tabular-nums" });
    let delta = null, dW = 0;
    if (b.g) {
      const d = b.v.num - b.g.num, dec = Math.max(b.v.dec, b.g.dec);
      const dTxt = (d > 0 ? "+" : d < 0 ? "−" : "±") + UI.fmt(Math.abs(d), dec, b.v.grouped);
      dW = UI.measure(dTxt, 15, UI.F.bold);
      delta = UI.text(g, dTxt, { left: (W - pad - vW - 12 - dW - 14) + "px", width: (dW + 14) + "px", height: "22px", lineHeight: "22px", textAlign: "center",
        top: (barY - fs * 0.6 - 15) + "px", fontSize: "15px", color: T.ink2, background: T.raised, borderRadius: "11px", fontVariantNumeric: "tabular-nums" });
      dW += 14 + 12;
    }
    const lW = inner - vW - dW - 16;
    const lSize = UI.fitSize(b.label, lW, fs, 14, b.cur ? UI.F.bold : UI.F.regular);
    const label = UI.text(g, b.label, { left: pad + "px", top: (barY - lSize * 1.15 - 6) + "px", fontSize: lSize + "px", fontFamily: b.cur ? UI.F.bold : UI.F.regular,
      color: b.cur ? T.ink : T.ink2, width: lW + "px", overflow: "hidden", textOverflow: "ellipsis" });
    const ghost = b.g ? UI.el({ left: pad + "px", top: barY + "px", width: Math.max(barH, inner * b.g.num / axisMax) + "px", height: barH + "px", boxSizing: "border-box",
      borderRadius: barH / 2 + "px", border: `1.5px dashed ${T.ink3}`, background: "rgba(255,255,255,.04)" }, g) : null;
    const fill = UI.el({ left: pad + "px", top: barY + "px", width: (b.v.num > 0 ? Math.max(barH, inner * b.v.num / axisMax) : 0) + "px", height: barH + "px", borderRadius: barH / 2 + "px",
      background: b.cur ? T.accent : "rgba(255,255,255,.62)", transformOrigin: "0 50%",
      boxShadow: b.cur ? "0 0 18px rgba(244,222,25,.22)" : "none" }, g);
    return { g, value, delta, label, ghost, fill, b };
  });
  const footEl = foot ? UI.text(card, foot, { left: pad + "px", top: (top + chartH + 44) + "px", fontSize: "17px", fontFamily: UI.F.regular, color: T.ink3,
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
    if (r.ghost) UI.enter(tl, r.ghost, at, "mask", { d: 0.5 });
    tl.set(r.fill, { scaleX: 0 }, 0);
    tl.fromTo(r.fill, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, at + (r.ghost ? 0.2 : 0.05));
    UI.roll(tl, r.value, 0, r.b.v.num, at + (r.ghost ? 0.2 : 0.05), 0.8, { dec: r.b.v.dec, grouped: r.b.v.grouped, pre: approx });
    if (r.delta) UI.enter(tl, r.delta, at + 0.6, "rise", { d: 0.4, dy: 6 });
  });
  if (footEl) UI.enter(tl, footEl, starts[n - 1] + 0.3, "rise", { d: 0.4, dy: 6 });
  UI.drift(tl, G, starts[n - 1] + 0.5, t.exitAt);
  UI.leave(tl, card);
};
