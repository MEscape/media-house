/* sc_fluid_type: letterforms that change in place.  Spec: {to, from?, beats?}
   from + to: a two-state contrast ("teuer" -> "günstig"): the first word stands in light weight,
   then a wave runs left to right and each letter collapses as the new word's letters grow out of
   the same baseline, in the accent.  to alone: the word stands in light weight and a weight
   wave turns it heavy letter by letter (per-letter variable-font look from the regular and
   black cuts), the letters easing to their heavier spacing.  beats: [when the change is said].
   Centred low in the frame on a soft shadow field; one line, fitted. */
SKINS.sc_fluid_type = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const clean = (v) => (v == null ? "" : String(v)).trim().replace(/\s+/g, " ");
  const to = clean(S.to), from = clean(S.from);
  const W = 1690, H = 238, maxW = 1500, reg = UI.F.regular, blk = UI.F.black;
  const clip = (s, size, fam) => { if (UI.measure(s, size, fam) <= maxW) return s; while (s.length > 1 && UI.measure(s + "…", size, fam) > maxW) s = s.slice(0, -1).trimEnd(); return s + "…"; };
  const size = Math.min(UI.fitSize(to, maxW, 132, 48, blk), from ? UI.fitSize(from, maxW, 132, 48, reg) : 132, UI.fitSize(to, maxW, 132, 48, reg));
  const toT = clip(to, size, blk), fromT = from ? clip(from, size, reg) : "";
  const lh = Math.round(size * 1.15), top = H - lh - 18;
  /* letters of s in font fam, centred: [{ch, x}] */
  const letters = (s, fam) => {
    const ch = Array.from(s), total = UI.measure(s, size, fam), x0 = (W - total) / 2;
    return ch.map((c, i) => ({ c, x: x0 + UI.measure(ch.slice(0, i).join(""), size, fam), w: UI.measure(c, size, fam) }));
  };
  const R = UI.room(W, H, "center", "bottom"), G = R.g;
  const spanW = Math.max(UI.measure(toT, size, blk), fromT ? UI.measure(fromT, size, reg) : 0);
  const field = UI.el({ left: ((W - spanW) / 2 - 160) + "px", top: (top - 50) + "px", width: (spanW + 320) + "px", height: (lh + 110) + "px",
    background: "radial-gradient(closest-side, rgba(0,0,0,.45), rgba(0,0,0,.2) 60%, rgba(0,0,0,0))" }, G);
  const shadow = "0 2px 20px rgba(0,0,0,.45), 0 1px 3px rgba(0,0,0,.35)";
  const line = UI.el({ left: "0px", top: top + "px", width: W + "px", height: lh + "px" }, G);
  const glyph = (L, fam, color) => UI.text(line, L.c, { left: L.x + "px", top: "0px", fontFamily: fam, fontSize: size + "px", lineHeight: lh + "px", color,
    textShadow: shadow, transformOrigin: "50% 78%" });

  const b = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const waveAt = Math.min(Math.max(b.length ? b[0] - 0.15 : t.imp, t.inAt + 0.7), t.exitAt - 1.0);
  const waveD = 0.5, x0 = (W - spanW) / 2;
  const delay = (L) => waveAt + waveD * Math.min(1, Math.max(0, (L.x + L.w / 2 - x0) / Math.max(1, spanW)));
  tl.fromTo(field, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power2.out", immediateRender: false }, t.inAt);
  tl.set(field, { opacity: 0 }, 0);
  let last = waveAt + waveD + 0.45;
  if (fromT) {
    const A = letters(fromT, reg).map((L) => ({ L, e: glyph(L, reg, T.ink2) }));
    const B = letters(toT, blk).map((L) => ({ L, e: glyph(L, blk, T.accent) }));
    A.forEach(({ L, e }, i) => {
      tl.fromTo(e, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.5, ease: "expo.out", immediateRender: false }, t.inAt + 0.05 + i * 0.012);
      tl.set(e, { opacity: 0, y: 16, scaleY: 1 }, 0);
      tl.to(e, { opacity: 0, scaleY: 0.2, y: -size * 0.06, duration: 0.28, ease: "power2.in" }, delay(L) - 0.1);
    });
    B.forEach(({ L, e }) => {
      tl.fromTo(e, { opacity: 0, scaleY: 0.2 }, { opacity: 1, scaleY: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, delay(L) + 0.05);
      tl.set(e, { opacity: 0 }, 0);
    });
  } else {
    const A = letters(toT, reg), B = letters(toT, blk);
    A.forEach((La, i) => {
      const Lb = B[i], ea = glyph(La, reg, T.ink2), eb = glyph(La, blk, T.ink), dx = Lb.x - La.x + (Lb.w - La.w) / 2;
      tl.fromTo(ea, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.5, ease: "expo.out", immediateRender: false }, t.inAt + 0.05 + i * 0.012);
      tl.set(ea, { opacity: 0, y: 16, x: 0 }, 0);
      tl.set(eb, { opacity: 0, x: 0 }, 0);
      const at = delay(Lb);
      tl.to(ea, { opacity: 0, x: dx, duration: 0.42, ease: "power2.inOut" }, at);
      tl.fromTo(eb, { opacity: 0, x: 0 }, { opacity: 1, x: Lb.x - La.x, duration: 0.42, ease: "power2.inOut", immediateRender: false }, at);
    });
  }
  UI.drift(tl, G, Math.min(last, t.exitAt), t.exitAt);
  tl.to(G, { opacity: 0, y: -10, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
