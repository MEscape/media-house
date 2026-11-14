/* sc_barcode: shots as ticks at their real rate. Spec:
   {rate, seconds, label, compare?: {label, rate}, unit?, title?, beats?}
   The rate is set as the hero figure; below, one strip per item on a shared time axis: a playhead
   sweeps left to right and leaves one tick per shot at its real spacing, so a denser rhythm reads
   as a denser barcode.  The visible window is a slice of `seconds` (so ticks stay countable) and
   is time-compressed into the hold; the footnote says so.  The sweep starts on beats[0]. */
SKINS.sc_barcode = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const pz = (v) => { if (typeof v === "number") return UI.parse(v); return has(v) ? UI.parse(v) : null; };
  const r1p = pz(S.rate) || { num: 0, dec: 1, grouped: false };
  const r1 = Math.max(0, r1p.num);
  const cmp = S.compare && pz(S.compare.rate) ? { label: String(S.compare.label || ""), p: pz(S.compare.rate) } : null;
  const r2 = cmp ? Math.max(0, cmp.p.num) : 0;
  const total = Math.max(0, (pz(S.seconds) || { num: 0 }).num);
  const maxRate = Math.max(r1, r2, 0.0001);
  /* a round window that keeps the ticks countable (~56 on the denser strip), never longer than the show */
  const NICE = [[1, 1], [2, 2], [3, 3], [4, 4], [5, 5], [6, 3], [8, 4], [10, 5], [12, 4], [15, 3], [20, 4], [30, 3], [40, 4], [60, 4], [90, 3], [120, 4], [180, 3], [240, 4], [300, 5], [600, 4]];
  const goal = Math.min(56 / maxRate, total || 1e9);
  let pick = NICE[0];
  NICE.forEach((x) => { if (x[0] <= goal + 1e-9) pick = x; });
  let win = pick[0], nTick = pick[1];
  if (total && total < 1) { win = total; nTick = 1; }
  const dec = Math.max(1, r1p.dec || 0);
  const fmtR = (p) => UI.fmt(p.num, Math.max(1, p.dec || 0), p.grouped);

  const W = 560, pad = 32, inner = W - pad * 2;
  const head = has(S.title) ? 64 : 24;
  const heroS = 96, heroY = head + 4;
  const stripH = 48, rowGap = 28, rowH = 32 + stripH;
  const rowsY = heroY + Math.round(heroS * 1.05) + 24;
  const nRows = cmp ? 2 : 1;
  const axisY = rowsY + nRows * rowH + (nRows - 1) * rowGap + 12;
  const H = axisY + 28 + 36 + 16;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let titleEl = null;
  if (head > 24) {
    const tt = String(S.title).toUpperCase(), ts = UI.fitSize(tt, inner, 20, 14, UI.F.bold, 0.14);
    titleEl = UI.label(card, tt, pad, 32, { size: ts, color: T.ink2, w: inner });
    Object.assign(titleEl.style, { overflow: "hidden", textOverflow: "ellipsis" });
  }

  /* hero: the rate */
  const heroTxt = UI.fmt(r1, dec, r1p.grouped);
  const unit = has(S.unit) ? String(S.unit) : "Schuss pro Sekunde";
  const hs = UI.fitSize(heroTxt, inner * 0.55, heroS, 48, UI.F.bold);
  const heroW = UI.measure(heroTxt, hs, UI.F.bold);
  const hero = UI.text(card, heroTxt, { left: pad + "px", top: heroY + "px", fontSize: hs + "px", lineHeight: Math.round(hs * 1.05) + "px", fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" });
  const uW = inner - heroW - 20, us = UI.fitSize(unit, uW, 26, 15, UI.F.bold);
  const unitEl = UI.text(card, unit, { left: (pad + heroW + 18) + "px", top: (heroY + hs * 0.62) + "px", fontSize: us + "px", color: T.accent, width: uW + "px", overflow: "hidden", textOverflow: "ellipsis" });

  /* strips */
  const items = [{ label: String(S.label || ""), rate: r1, txt: fmtR(r1p), main: true }];
  if (cmp) items.push({ label: cmp.label, rate: r2, txt: fmtR(cmp.p), main: false });
  const rows = items.map((it, i) => {
    const y = rowsY + i * (rowH + rowGap);
    const g = UI.el({ left: "0px", top: y + "px", width: W + "px", height: rowH + "px" }, card);
    const vTxt = it.txt + " / s", vW = UI.measure(vTxt, 20, UI.F.bold);
    UI.text(g, vTxt, { left: (W - pad - vW - 2) + "px", width: (vW + 2) + "px", textAlign: "right", top: "0px", fontSize: "20px", color: it.main ? T.accent : T.ink2, fontVariantNumeric: "tabular-nums" });
    const lW = inner - vW - 16, ls = UI.fitSize(it.label, lW, 20, 14, it.main ? UI.F.bold : UI.F.regular);
    UI.text(g, it.label, { left: pad + "px", top: (12 - ls * 0.62 + 0) + "px", fontSize: ls + "px", fontFamily: it.main ? UI.F.bold : UI.F.regular, color: it.main ? T.ink : T.ink2,
      width: lW + "px", overflow: "hidden", textOverflow: "ellipsis" });
    const strip = UI.el({ left: pad + "px", top: "32px", width: inner + "px", height: stripH + "px", borderRadius: T.r.sm + "px", background: "rgba(255,255,255,.04)",
      border: `1px solid ${T.line2}`, boxSizing: "border-box", overflow: "hidden" }, g);
    const ticks = [];
    if (it.rate > 0) {
      const n = Math.min(240, Math.floor(win * it.rate + 1e-9) + 1);
      for (let k = 0; k < n; k++) {
        const f = (k / it.rate) / win;
        if (f > 1) break;
        const x = Math.min(inner - 5, 2 + f * (inner - 6));
        const tk = UI.el({ left: x + "px", top: "8px", width: "3px", height: (stripH - 18) + "px", borderRadius: "1.5px",
          background: it.main ? T.accent : "rgba(255,255,255,.7)", transformOrigin: "50% 100%" }, strip);
        ticks.push({ el: tk, f });
      }
    }
    return { g, strip, ticks };
  });

  /* time axis + playhead */
  const axis = UI.el({ left: pad + "px", top: axisY + "px", width: inner + "px", height: "20px" }, card);
  const nT = nTick;
  const axisTicks = [];
  for (let k = 0; k <= nT; k++) {
    const v = (win * k) / nT, x = (inner * k) / nT;
    UI.el({ left: Math.min(inner - 1, x) + "px", top: "0px", width: "1px", height: "6px", background: T.ink4 }, axis);
    const txt = UI.fmt(v, Number.isInteger(v) ? 0 : 1, true) + " s", w = UI.measure(txt, 14, UI.F.regular);
    axisTicks.push(UI.text(axis, txt, { left: (k === 0 ? 0 : k === nT ? inner - w : x - w / 2) + "px", top: "8px", fontSize: "14px", fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" }));
  }
  const phTop = rowsY + 32 - 6, phBot = rowsY + (nRows - 1) * (rowH + rowGap) + rowH + 6;
  const playhead = UI.el({ left: (pad - 1) + "px", top: phTop + "px", width: "2px", height: (phBot - phTop) + "px", background: T.ink, borderRadius: "1px",
    boxShadow: "0 0 10px rgba(255,255,255,.35)" }, card);

  /* footnote: what slice, how compressed */
  const hasBeats = (S.beats || []).length > 0;
  const sweep0 = hasBeats ? UI.beats(1, t.inAt + 0.4, t.exitAt - 1.2)[0] : Math.max(t.inAt + 0.45, t.imp - 0.1);
  const sweepD = Math.max(0.8, Math.min(2.6, t.exitAt - sweep0 - 0.6));
  const factor = win / sweepD;
  const parts = [];
  if (total && total > win + 1e-6) parts.push("Ausschnitt: " + UI.fmt(win, Number.isInteger(win) ? 0 : 1, true) + " von " + UI.fmt(total, 0, true) + " s");
  if (factor > 1.2) parts.push("Zeitraffer ×" + UI.fmt(factor, factor < 5 ? 1 : 0, true));
  const foot = parts.length ? UI.text(card, parts.join("  ·  "), { left: pad + "px", top: (axisY + 40) + "px", fontSize: "16px", fontFamily: UI.F.regular, color: T.ink3,
    width: inner + "px", overflow: "hidden", textOverflow: "ellipsis", letterSpacing: "0.02em" }) : null;

  /* choreography: card, hero figure, strips; then the playhead sweeps and leaves the ticks */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (titleEl) UI.enter(tl, titleEl, t.inAt + 0.1, "mask", { d: 0.5 });
  UI.roll(tl, hero, 0, r1, t.inAt + 0.1, Math.max(0.4, Math.min(0.8, t.imp - t.inAt)), { dec, grouped: r1p.grouped });
  UI.enter(tl, hero, t.inAt + 0.08, "rise", { d: 0.5, dy: 10 });
  UI.enter(tl, unitEl, t.inAt + 0.2, "mask", { d: 0.5 });
  rows.forEach((r, i) => UI.enter(tl, r.g, t.inAt + 0.2 + i * 0.08, "rise", { d: 0.5, dy: 10 }));
  UI.enter(tl, axis, t.inAt + 0.3, "rise", { d: 0.5, dy: 6 });
  tl.set(playhead, { opacity: 0, x: 0 }, 0);
  tl.to(playhead, { opacity: 1, duration: 0.15 }, sweep0 - 0.1);
  tl.to(playhead, { x: inner, duration: sweepD, ease: "none" }, sweep0);
  tl.to(playhead, { opacity: 0, duration: 0.25, ease: "power2.in" }, sweep0 + sweepD);
  rows.forEach((r) => r.ticks.forEach((tk) => {
    const at = sweep0 + tk.f * sweepD;
    tl.set(tk.el, { opacity: 0 }, 0);
    tl.fromTo(tk.el, { opacity: 1, scaleY: 0.35 }, { opacity: 1, scaleY: 1, duration: 0.22, ease: "expo.out", immediateRender: false }, at);
  }));
  if (foot) UI.enter(tl, foot, sweep0 + 0.2, "rise", { d: 0.45, dy: 6 });
  UI.drift(tl, G, sweep0 + sweepD, t.exitAt);
  UI.leave(tl, card);
};
