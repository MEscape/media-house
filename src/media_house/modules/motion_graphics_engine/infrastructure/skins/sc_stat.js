/* sc_stat: one measure, set as an editorial figure. Spec:
   {label, value, unit?, eyebrow?, approx?, source?, compare?: [{label, value, current?}], beats?}
   The value counts up and lands on the spoken word; compare rows (same unit) build below as
   proportional bars, the current item lit in the accent.  Empty compare = the figure alone. */
SKINS.sc_stat = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const val = UI.parse(S.value) || { num: 0, dec: 0, pre: "", suf: "", grouped: false };
  const unit = S.unit != null ? String(S.unit) : (val.suf || "");
  const rows = (S.compare || []).filter((r) => r && r.label != null && UI.parse(r.value));
  const W = 560, pad = 32, rowH = 58;
  const H = 214 + (S.eyebrow ? 0 : -6) + (rows.length ? 26 + rows.length * rowH : 0) + (S.approx || S.source ? 52 : 0);
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let y = 28;
  const lab = UI.label(card, S.label, pad, y, { size: 20, color: T.ink2, w: W - pad * 2 });
  if (S.eyebrow) { UI.chip(card, S.eyebrow, W - pad - UI.measure(String(S.eyebrow).toUpperCase(), 16, UI.F.bold, 0.12) - 28, y - 4, { size: 16 }); }
  y += 40;
  const approx = S.approx ? "≈ " : "";
  const shown = approx + (val.pre || "") + UI.fmt(val.num, val.dec, val.grouped) ;
  const size = UI.fitSize(shown + "  " + unit, W - pad * 2, 112, 56, UI.F.bold);
  const num = UI.text(card, "", { left: pad + "px", top: y + "px", fontSize: size + "px", lineHeight: (size * 1.05) + "px", fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" });
  const numW = UI.measure(shown, size, UI.F.bold);
  const un = UI.text(card, unit, { left: (pad + numW + size * 0.18) + "px", top: (y + size * 0.52) + "px", fontSize: Math.round(size * 0.36) + "px", color: T.accent, letterSpacing: "0.02em" });
  y += size * 1.05 + 14;
  const rule = UI.hairline(card, pad, y, W - pad * 2);
  const lit = UI.hairline(card, pad, y - 1, (W - pad * 2) * 0.22, { h: 3, color: T.accent });
  y += 22;
  const max = Math.max(val.num, ...rows.map((r) => UI.parse(r.value).num)) || 1;
  const rowEls = rows.map((r, i) => {
    const v = UI.parse(r.value), ry = y + i * rowH, cur = !!r.current;
    const g = UI.el({ left: "0px", top: ry + "px", width: W + "px", height: rowH + "px" }, card);
    UI.text(g, r.label, { left: pad + "px", top: "0px", fontSize: "22px", color: cur ? T.ink : T.ink2, fontFamily: cur ? UI.F.bold : UI.F.regular });
    UI.text(g, UI.fmt(v.num, v.dec, v.grouped) + (unit ? " " + unit : ""), { left: (W - pad - 200) + "px", width: "200px", textAlign: "right", top: "0px", fontSize: "22px",
      color: cur ? T.accent : T.ink2, fontVariantNumeric: "tabular-nums" });
    const track = UI.el({ left: pad + "px", top: "34px", width: (W - pad * 2) + "px", height: "6px", borderRadius: "3px", background: T.line2 }, g);
    const fill = UI.el({ left: "0px", top: "0px", width: Math.max(4, (W - pad * 2) * v.num / max) + "px", height: "6px", borderRadius: "3px",
      background: cur ? T.accent : "rgba(255,255,255,.42)", transformOrigin: "0 50%" }, track);
    return { g, fill };
  });
  if (rows.length) y += rows.length * rowH + 4;
  let foot = null;
  if (S.approx || S.source) {
    foot = UI.text(card, (S.approx ? "≈ Näherung, gerechnet" : "") + (S.approx && S.source ? "  ·  " : "") + (S.source ? String(S.source) : ""),
      { left: pad + "px", top: (y + 10) + "px", fontSize: "17px", color: T.ink3, fontFamily: UI.F.regular, letterSpacing: "0.02em" });
  }

  /* choreography: card rises, label wipes, the number counts and lands on the word */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  UI.enter(tl, lab, t.inAt + 0.12, "mask", { d: 0.5 });
  const countAt = Math.max(t.inAt + 0.1, t.imp - 0.55), countD = Math.min(0.85, Math.max(0.35, t.exitAt - countAt - 0.3));
  if ((val.pre || "").trim()) {   // "über 50": a bound, not a count: it is set, never counted from 0
    num.textContent = shown;
    UI.enter(tl, num, countAt, "maskUp", { d: 0.55 });
  } else {
    UI.roll(tl, num, 0, val.num, countAt, countD, { dec: val.dec, grouped: val.grouped, pre: approx + (val.pre || "") });
  }
  UI.enter(tl, un, countAt + countD * 0.6, "rise", { d: 0.4, dy: 8 });
  tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.2);
  tl.fromTo(lit, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, countAt + countD * 0.7);
  const starts = UI.beats(rowEls.length, countAt + countD * 0.8, t.exitAt - 0.8);
  rowEls.forEach((r, i) => {
    UI.enter(tl, r.g, starts[i], "rise", { d: 0.45, dy: 10 });
    tl.fromTo(r.fill, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, starts[i] + 0.05);
  });
  if (foot) UI.enter(tl, foot, countAt + countD, "rise", { d: 0.4, dy: 6 });
  UI.drift(tl, G, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
