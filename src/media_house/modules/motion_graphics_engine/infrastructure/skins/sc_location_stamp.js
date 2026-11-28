/* sc_location_stamp: a small place-and-time label that opens a scene ("where and when").
   Spec: {place, time?, sub?, beats?}
   place: the location (set in tracked capitals); time: date / hour; sub: one more detail
   (joined to time with " · ").  An accent square marks it, the place is stamped in letter by
   letter (a quick, even cadence), a hairline draws, then the time line types in.  Bottom-left,
   no box: a soft shadow field keeps it legible. */
SKINS.sc_location_stamp = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const clean = (v) => (v == null ? "" : String(v)).trim().replace(/\s+/g, " ");
  const clip = (s, size, fam, tr, maxW) => { if (UI.measure(s, size, fam, tr) <= maxW) return s; while (s.length > 1 && UI.measure(s + "…", size, fam, tr) > maxW) s = s.slice(0, -1).trimEnd(); return s + "…"; };
  const place = clean(S.place).toUpperCase();
  const second = [clean(S.time), clean(S.sub)].filter(Boolean).join("  ·  ").toUpperCase();
  const W = 1690, H = 238, X = 32, tx = X + 30, maxW = 1100;
  /* the place on one line, or split into two balanced lines when it would shrink below 24 px */
  let pSize = UI.fitSize(place, maxW, 38, 24, UI.F.bold, 0.1), pLines = [place];
  const pw = place.split(" ");
  if (UI.measure(place, pSize, UI.F.bold, 0.1) > maxW && pw.length > 1) {
    let best = null;
    for (let k = 1; k < pw.length; k++) {
      const a = pw.slice(0, k).join(" "), b = pw.slice(k).join(" ");
      const sz = Math.min(UI.fitSize(a, maxW, 34, 22, UI.F.bold, 0.1), UI.fitSize(b, maxW, 34, 22, UI.F.bold, 0.1));
      if (!best || sz > best.sz) best = { sz, lines: [a, b] };
    }
    pSize = best.sz; pLines = best.lines;
  }
  pLines = pLines.map((l) => clip(l, pSize, UI.F.bold, 0.1, maxW));
  const pTxt = pLines.join("\n");
  const sSize = second ? UI.fitSize(second, maxW, 22, 17, UI.F.regular, 0.12) : 0, sTxt = second ? clip(second, sSize, UI.F.regular, 0.12, maxW) : "";
  const pLh = Math.round(pSize * 1.2), pH = pLh * pLines.length, sLh = Math.round(sSize * 1.4);
  const blockH = pH + (second ? 14 + sLh : 0), top0 = H - blockH - 12;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  const lineW = Math.max(...pLines.map((l) => UI.measure(l, pSize, UI.F.bold, 0.1)), second ? UI.measure(sTxt, sSize, UI.F.regular, 0.12) : 0);
  const field = UI.el({ left: "-80px", top: (top0 - 50) + "px", width: (lineW + 320) + "px", height: (blockH + 110) + "px",
    background: "radial-gradient(closest-side, rgba(0,0,0,.42), rgba(0,0,0,.18) 60%, rgba(0,0,0,0))" }, G);
  const shadow = "0 2px 16px rgba(0,0,0,.5), 0 1px 3px rgba(0,0,0,.35)";
  const sq = UI.el({ left: X + "px", top: (top0 + pLh * 0.5 - 7) + "px", width: "14px", height: "14px", borderRadius: "3px", background: T.accent }, G);
  const pEl = UI.text(G, "", { left: tx + "px", top: top0 + "px", fontSize: pSize + "px", lineHeight: pLh + "px", letterSpacing: "0.1em", whiteSpace: "pre", textShadow: shadow });
  let rule = null, sEl = null;
  if (second) {
    rule = UI.hairline(G, tx, top0 + pH + 6, Math.min(lineW, 420), { color: "rgba(255,255,255,.5)" });
    sEl = UI.text(G, "", { left: tx + "px", top: (top0 + pH + 14) + "px", fontFamily: UI.F.regular, fontSize: sSize + "px", lineHeight: sLh + "px", letterSpacing: "0.12em",
      color: T.ink2, textShadow: shadow });
  }
  /* type a string into an element over [t0, t1] (characters appear evenly) */
  const type = (el2, s, t0, t1) => {
    const ch = Array.from(s), st = { k: 0 };
    tl.fromTo(st, { k: 0 }, { k: ch.length, duration: Math.max(0.1, t1 - t0), ease: "none", immediateRender: false,
      onUpdate: () => { el2.textContent = ch.slice(0, Math.round(st.k)).join(""); } }, t0);
  };
  const b = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const t0 = Math.min(Math.max(b.length ? b[0] : t.inAt + 0.18, t.inAt + 0.1), t.exitAt - 1);
  const pD = Math.min(0.9, Math.max(0.3, Array.from(pTxt).length * 0.035));
  const sAt = t0 + pD + 0.15, sD = second ? Math.min(0.8, Math.max(0.25, Array.from(sTxt).length * 0.025)) : 0;

  tl.fromTo(field, { opacity: 0 }, { opacity: 1, duration: 0.35, ease: "power2.out", immediateRender: false }, t.inAt);
  tl.set(field, { opacity: 0 }, 0);
  UI.punch(tl, sq, t.inAt + 0.04);
  type(pEl, pTxt, t0, t0 + pD);
  if (rule) { tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, t0 + pD * 0.6); tl.set(rule, { scaleX: 0 }, 0); }
  if (sEl) type(sEl, sTxt, sAt, sAt + sD);
  UI.drift(tl, G, sAt + sD, t.exitAt);
  tl.to(G, { opacity: 0, y: -10, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
