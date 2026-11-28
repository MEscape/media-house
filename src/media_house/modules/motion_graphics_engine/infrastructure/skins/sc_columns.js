/* sc_columns: vertical columns of one measure (animated bar chart). Spec:
   {title, unit?, columns: [{label, value, current?}], approx?, note?, beats?}
   Columns grow from a common baseline on their beats, the value sits on top of each mark and
   counts up with it; the current column is lit in the accent.  Faint nice-number gridlines. */
SKINS.sc_columns = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const cols = (S.columns || []).filter((c) => c && has(c.label) && has(c.value) && UI.parse(c.value))
    .slice(0, 8).map((c) => ({ label: String(c.label), v: UI.parse(c.value), cur: !!c.current }));
  if (!cols.length) return;
  const n = cols.length, approx = S.approx ? "≈ " : "";
  const unit = has(S.unit) ? String(S.unit) : (cols[0].v.suf || "");
  const W = 560, pad = 32, inner = W - pad * 2, slot = inner / n;
  const colW = Math.min(76, slot * 0.62);
  /* labels: up to two lines per slot, ellipsized */
  const lab = (s, size, w) => {
    const words = s.split(/\s+/), L = [""];
    words.forEach((wd) => { const k = L.length - 1, nx = L[k] ? L[k] + " " + wd : wd; if (!L[k] || UI.measure(nx, size, UI.F.regular) <= w) L[k] = nx; else L.push(wd); });
    const out = L.slice(0, 2); if (L.length > 2) out[1] += " " + L.slice(2).join(" ");
    return out.map((ln) => { if (UI.measure(ln, size, UI.F.regular) <= w) return ln; let x = ln; while (x.length > 1 && UI.measure(x + "…", size, UI.F.regular) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; });
  };
  const labSz = Math.max(13, Math.min(18, Math.floor(slot / 6)));
  const labs = cols.map((c) => lab(c.label, labSz, slot - 8));
  const labLines = Math.max(...labs.map((l) => l.length));
  const vmax = Math.max(...cols.map((c) => c.v.num), 0) || 1;
  const raw = vmax / 4, mag = Math.pow(10, Math.floor(Math.log10(raw))), nr = raw / mag;
  const stepV = (nr <= 1 ? 1 : nr <= 2 ? 2 : nr <= 2.5 ? 2.5 : nr <= 5 ? 5 : 10) * mag;
  const axisMax = Math.ceil(vmax / stepV - 1e-9) * stepV;
  const foot = (S.approx ? "≈ Näherung" : "") + (S.approx && has(S.note) ? "  ·  " : "") + (has(S.note) ? String(S.note) : "");
  const top = 84, valH = 36, chartH = 300, base = top + valH + chartH;
  const H = base + 14 + labLines * Math.round(labSz * 1.3) + 22 + (foot ? 34 : 0);
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);

  /* header */
  const unitTxt = unit ? unit.toUpperCase() : "", unitW = unitTxt ? UI.measure(unitTxt, 16, UI.F.bold, 0.14) : 0;
  const tTxt = String(S.title || "").toUpperCase(), tW = inner - (unitW ? unitW + 24 : 0);
  const tSize = UI.fitSize(tTxt, tW, 20, 13, UI.F.bold, 0.14);
  const title = UI.label(card, tTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: tW });
  Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
  const unitEl = unitTxt ? UI.label(card, unitTxt, W - pad - unitW - 2, 35, { size: 16, color: T.ink3, w: unitW + 2, align: "right" }) : null;
  const divider = UI.hairline(card, 0, 72, W, { color: T.line2 });

  const yOf = (v) => base - chartH * (v / axisMax);
  const grid = [];
  for (let v = stepV; v <= axisMax + 1e-9; v += stepV) grid.push(UI.hairline(card, pad, Math.round(yOf(v)), inner, { color: T.line2 }));
  const baseLine = UI.hairline(card, pad, base, inner, { color: T.line });

  const items = cols.map((c, i) => {
    const cx = pad + slot * (i + 0.5), h = c.v.num > 0 ? Math.max(4, chartH * c.v.num / axisMax) : 0;
    const bar = UI.el({ left: (cx - colW / 2) + "px", top: (base - h) + "px", width: colW + "px", height: h + "px", borderRadius: "6px 6px 0 0",
      background: c.cur ? T.accent : "rgba(255,255,255,.58)", transformOrigin: "50% 100%", boxShadow: c.cur ? "0 0 22px rgba(244,222,25,.22)" : "none" }, card);
    const txt = approx + UI.fmt(c.v.num, c.v.dec, c.v.grouped);
    const vs = UI.fitSize(txt, slot - 6, 26, 13, UI.F.bold);
    const val = UI.text(card, txt, { left: (cx - slot / 2) + "px", width: slot + "px", textAlign: "center", top: (base - h - vs * 1.3 - 6) + "px",
      fontSize: vs + "px", color: c.cur ? T.accent : T.ink, fontVariantNumeric: "tabular-nums" });
    const lh = Math.round(labSz * 1.3);
    const lg = UI.el({ left: (cx - slot / 2) + "px", top: (base + 12) + "px", width: slot + "px", height: (labs[i].length * lh) + "px" }, card);
    labs[i].forEach((ln, k) => UI.text(lg, ln, { left: "0px", width: slot + "px", textAlign: "center", top: (k * lh) + "px", fontSize: labSz + "px",
      lineHeight: lh + "px", fontFamily: c.cur ? UI.F.bold : UI.F.regular, color: c.cur ? T.ink : T.ink2 }));
    return { bar, val, lg, c, h };
  });
  const footEl = foot ? UI.text(card, foot, { left: pad + "px", top: (H - 44) + "px", fontSize: "16px", fontFamily: UI.F.regular, color: T.ink3,
    width: inner + "px", overflow: "hidden", textOverflow: "ellipsis", letterSpacing: "0.02em" }) : null;

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  UI.enter(tl, title, t.inAt + 0.1, "mask", { d: 0.5 });
  if (unitEl) UI.enter(tl, unitEl, t.inAt + 0.18, "rise", { d: 0.45, dy: 8 });
  [divider, baseLine, ...grid].forEach((l, k) => {
    tl.set(l, { scaleX: 0 }, 0);
    tl.fromTo(l, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.12 + k * 0.04);
  });
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.3, hasBeats ? 0 : t.imp - 0.25);
  const starts = UI.beats(n, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.12 * (n - 1)));
  items.forEach((it, i) => {
    const at = starts[i];
    UI.enter(tl, it.lg, at, "rise", { d: 0.45, dy: 8 });
    tl.set(it.bar, { scaleY: 0 }, 0);
    tl.fromTo(it.bar, { scaleY: 0 }, { scaleY: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, at + 0.05);
    UI.enter(tl, it.val, at + 0.05, "rise", { d: 0.8, dy: it.h });   // the value rides the top of its column
    UI.roll(tl, it.val, 0, it.c.v.num, at + 0.05, 0.8, { dec: it.c.v.dec, grouped: it.c.v.grouped, pre: approx });
  });
  if (footEl) UI.enter(tl, footEl, starts[n - 1] + 0.3, "rise", { d: 0.4, dy: 6 });
  UI.drift(tl, G, starts[n - 1] + 0.5, t.exitAt);
  UI.leave(tl, card);
};
