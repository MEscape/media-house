/* sc_days_left: a live-style "noch X Tage" countdown. Spec:
   {days, label?, date?, from?, unit?, prefix?, beats?}
   A pulsing live dot and the prefix ("noch"), the number ticking down from `from` (default a few
   more) to `days` so it lands on the spoken word, the unit beside it in the accent, the label
   (what the deadline is) and the date below.  Up to 14 days also show one cell per day that goes
   dark as the count passes it; longer spans show a thin remaining-time rule. */
SKINS.sc_days_left = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const num = (v) => { const p = UI.parse(v); return p ? Math.max(0, Math.round(p.num)) : 0; };
  const days = num(S.days);
  const from = Math.max(days, S.from != null && S.from !== "" ? num(S.from) : days + Math.max(3, Math.round(days * 0.1)));
  const fixedUnit = S.unit != null && S.unit !== "";
  const unitOf = (v) => (fixedUnit ? String(S.unit) : v === 1 ? "Tag" : "Tage");
  const unit = unitOf(days);
  const prefix = S.prefix != null ? String(S.prefix) : "noch";
  const label = S.label ? String(S.label).trim() : "", date = S.date ? String(S.date).trim() : "";
  const grouped = from >= 1000;
  const wrap = (s, size, fam, w, maxLines) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    if (out.length > maxLines) { let l = out.slice(maxLines - 1).join(" "); while (l.length > 1 && UI.measure(l + "…", size, fam) > w) l = l.slice(0, -1).trimEnd(); out.splice(maxLines - 1, out.length, l + "…"); }
    return out;
  };
  const W = 560, pad = 32, inner = W - pad * 2;
  const widest = UI.fmt(from, 0, grouped);
  const nSize = UI.fitSize(widest + "  " + unit, inner, 150, 56, UI.F.bold);
  const lSize = label ? UI.fitSize(label, inner, 30, 22, UI.F.bold) : 0;
  const lLines = label ? wrap(label, lSize, UI.F.bold, inner, 2) : [], llh = Math.round(lSize * 1.25);
  const dSize = 20, dText = date && UI.measure(date, dSize, UI.F.regular) > inner - 34 ? wrap(date, dSize, UI.F.regular, inner - 34, 1)[0] : date;
  const cells = from >= 1 && from <= 14 ? from : 0;
  const H = 28 + 32 + 12 + Math.round(nSize * 1.02) + 8 + (lLines.length ? 8 + lLines.length * llh : 0) + (date ? 16 + 30 : 0) + 28 + (cells ? 28 : 8) + 28;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let y = 28;
  /* live dot + prefix */
  const dot = UI.el({ left: pad + "px", top: (y + 9) + "px", width: "14px", height: "14px", borderRadius: "50%", background: T.accent }, card);
  const pulse = UI.el({ left: pad + "px", top: (y + 9) + "px", width: "14px", height: "14px", borderRadius: "50%", border: `2px solid ${T.accent}`, boxSizing: "border-box", opacity: 0 }, card);
  const pre = UI.label(card, prefix, pad + 28, y, { size: 22, color: T.ink2 });
  y += 32 + 12;
  const big = UI.text(card, UI.fmt(from, 0, grouped), { left: pad + "px", top: y + "px", fontSize: nSize + "px", lineHeight: Math.round(nSize * 1.02) + "px",
    fontVariantNumeric: "tabular-nums", letterSpacing: "-0.02em" });
  const un = UI.text(card, unit, { left: pad + "px", top: (y + nSize * 0.56) + "px", fontSize: Math.round(nSize * 0.3) + "px", color: T.accent });
  y += Math.round(nSize * 1.02) + 8;
  const labEls = lLines.map((l, k) => UI.text(card, l, { left: pad + "px", top: (y + 8 + k * llh) + "px", fontSize: lSize + "px", lineHeight: llh + "px" }));
  if (lLines.length) y += 8 + lLines.length * llh;
  let dateEl = null;
  if (date) {
    dateEl = UI.el({ left: pad + "px", top: (y + 16) + "px", width: inner + "px", height: "30px" }, card);
    UI.icon(dateEl, "calendar", 0, 3, 22, T.ink3, 2);
    UI.text(dateEl, dText, { left: "34px", top: "2px", fontSize: dSize + "px", lineHeight: "26px", fontFamily: UI.F.regular, color: T.ink2, fontVariantNumeric: "tabular-nums" });
    y += 16 + 30;
  }
  y += 28;
  /* day cells (short spans) or a remaining-time rule */
  const cellEls = [];
  let rest = null;
  if (cells) {
    const gap = 6, cw = (inner - gap * (cells - 1)) / cells;
    for (let i = 0; i < cells; i++) cellEls.push(UI.el({ left: (pad + i * (cw + gap)) + "px", top: y + "px", width: cw + "px", height: "12px", borderRadius: "3px", background: T.accent }, card));
  } else {
    UI.el({ left: pad + "px", top: y + "px", width: inner + "px", height: "4px", borderRadius: "2px", background: T.line2 }, card);
    rest = UI.el({ left: pad + "px", top: y + "px", width: inner + "px", height: "4px", borderRadius: "2px", background: T.accent, transformOrigin: "100% 50%" }, card);
  }

  /* choreography: the count ticks down linearly (one cell per passing day) and stops on the word */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  UI.enter(tl, pre, t.inAt + 0.1, "mask", { d: 0.5 });
  UI.enter(tl, big, t.inAt + 0.08, "rise", { d: 0.55, dy: 14 });
  labEls.forEach((e, k) => UI.enter(tl, e, t.inAt + 0.18 + k * 0.06, "rise", { d: 0.5, dy: 10 }));
  if (dateEl) UI.enter(tl, dateEl, t.inAt + 0.3, "rise", { d: 0.5, dy: 8 });
  const land = UI.beats(1, Math.max(t.imp + 0.2, t.inAt + 0.7), t.exitAt - 0.6)[0];
  const cd = Math.min(1.4, Math.max(0.5, (from - days) * 0.22)), c0 = Math.max(t.inAt + 0.3, land - cd);
  /* the unit follows the number's width while it ticks (10 -> 9 changes the width) */
  const st = { v: from }, show = () => { const s = UI.fmt(Math.round(st.v), 0, grouped); big.textContent = s; un.textContent = unitOf(Math.round(st.v)); un.style.left = (pad + UI.measure(s, nSize, UI.F.bold) + nSize * 0.14) + "px"; };
  show();
  if (from > days) tl.fromTo(st, { v: from }, { v: days, duration: land - c0, ease: "none", immediateRender: false, onUpdate: show }, c0);
  UI.enter(tl, un, t.inAt + 0.25, "rise", { d: 0.45, dy: 8 });
  cellEls.forEach((c, i) => {
    tl.set(c, { opacity: 0 }, 0);
    tl.to(c, { opacity: 1, duration: 0.3, ease: "power2.out" }, t.inAt + 0.3 + i * 0.03);
    if (i < from - days) tl.to(c, { background: T.line, duration: 0.18 }, c0 + (land - c0) * (i + 1) / Math.max(1, from - days) - 0.05);
  });
  if (rest) {
    tl.set(rest, { scaleX: 0 }, 0);
    tl.to(rest, { scaleX: 1, duration: 0.6, ease: "expo.out" }, t.inAt + 0.3);
    tl.to(rest, { scaleX: from ? days / from : 0, duration: land - c0, ease: "none" }, c0);
  }
  for (let p = t.inAt + 0.4; p < t.exitAt - 0.3; p += 1.2) {
    tl.fromTo(pulse, { opacity: 0.8, scale: 1 }, { opacity: 0, scale: 2.4, duration: 1.0, ease: "power2.out", immediateRender: false }, p);
  }
  tl.set(dot, { opacity: 0 }, 0); tl.to(dot, { opacity: 1, duration: 0.2 }, t.inAt + 0.15);
  UI.drift(tl, G, land + 0.2, t.exitAt);
  UI.leave(tl, card);
};
