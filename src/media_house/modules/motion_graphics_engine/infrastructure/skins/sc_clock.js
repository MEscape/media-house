/* sc_clock: a time of day as a clean instrument. Spec: {time, strike?, label?, beats?}
   A minimal dial (hands sweep to the time, the seconds hand ticks) beside the digits set large.
   strike: a red rule is drawn through the digits on the first beat, the digits dim and the
   seconds hand stops.  Unparseable time text: the text is set as given, the dial shows 10:10. */
SKINS.sc_clock = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.32);
  const raw = String(S.time == null ? "" : S.time).trim();
  const m = /(\d{1,2})\s*[:.h]\s*(\d{2})/.exec(raw);
  const hh = m ? Number(m[1]) % 24 : 10, mm = m ? Math.min(59, Number(m[2])) : 10;
  const strike = S.strike === true || S.strike === "true" || S.strike === 1;
  const label = S.label != null ? String(S.label).trim() : "";
  const W = 560, pad = 32, D = 168, colX = pad + D + 32, colW = W - colX - pad;

  /* greedy word wrap at a size (local: the kit has no wrap helper) */
  const wrap = (s, size, fam, w, sp) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam, sp) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    return out.length ? out : [""];
  };

  const shown = raw || "--:--";
  /* one line as large as fits; a worded time ("halb fünf morgens") that would fall below 56 px
     is set on two lines instead, each as large as the longer one allows */
  let size = UI.fitSize(shown, colW, 104, 40, UI.F.bold), lines = [shown];
  if (size < 56 && /\s/.test(shown)) {
    for (let sz = 80; sz >= 34; sz -= 2) {
      const l2 = wrap(shown, sz, UI.F.bold, colW);
      if (l2.length <= 2 && l2.every((l) => UI.measure(l, sz, UI.F.bold) <= colW)) { size = sz; lines = l2; break; }
    }
  }
  if (lines.length === 1 && UI.measure(shown, size, UI.F.bold) > colW) lines = wrap(shown, size, UI.F.bold, colW).slice(0, 2);
  const lh = size * 1.04;
  const labSize = label ? UI.fitSize(label.toUpperCase(), colW, 20, 15, UI.F.bold, 0.14) : 0;
  const labLines = label ? wrap(label.toUpperCase(), labSize, UI.F.bold, colW, 0.14).slice(0, 2) : [];
  const labH = labLines.length ? labLines.length * labSize * 1.3 + 10 : 0;
  const colH = labH + lines.length * lh;
  const H = Math.max(D, colH) + pad * 2;

  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);

  /* dial */
  const dy = (H - D) / 2, c = D / 2;
  const dial = K.svgBox(D, D, card, { left: pad + "px", top: dy + "px" });
  const sv = dial.svg;
  K.svg("circle", { cx: c, cy: c, r: c - 3, fill: "rgba(255,255,255,.035)", stroke: T.line, "stroke-width": 2 }, sv);
  for (let i = 0; i < 60; i++) {
    const major = i % 15 === 0, hour = i % 5 === 0, a = (i / 60) * Math.PI * 2;
    const r1 = c - 12, r0 = major ? c - 26 : hour ? c - 22 : c - 15;
    if (!hour) continue;
    K.svg("line", { x1: c + Math.sin(a) * r0, y1: c - Math.cos(a) * r0, x2: c + Math.sin(a) * r1, y2: c - Math.cos(a) * r1,
      stroke: major ? T.ink : hour ? T.ink2 : T.ink4, "stroke-width": major ? 3.5 : hour ? 2.5 : 1.2, "stroke-linecap": "round" }, sv);
  }
  const hand = (len, tail, w, color) => {
    const g = K.svg("g", {}, sv);
    K.svg("line", { x1: c, y1: c + tail, x2: c, y2: c - len, stroke: color, "stroke-width": w, "stroke-linecap": "round" }, g);
    gsap.set(g, { svgOrigin: `${c} ${c}`, rotation: 0 });
    return g;
  };
  const hourH = hand(c * 0.5, 8, 7, T.ink), minH = hand(c * 0.74, 10, 4.5, T.ink), secH = hand(c * 0.8, 16, 2, T.accent);
  K.svg("circle", { cx: c, cy: c, r: 5.5, fill: T.accent }, sv);
  K.svg("circle", { cx: c, cy: c, r: 2, fill: T.surfaceSolid }, sv);

  /* label + digits */
  const colY = (H - colH) / 2;
  const labEls = labLines.map((s, i) => UI.text(card, s, { left: colX + "px", top: (colY + i * labSize * 1.3) + "px", fontSize: labSize + "px",
    letterSpacing: "0.14em", color: T.ink2 }));
  const digY = colY + labH;
  const digEls = lines.map((s, i) => UI.text(card, s, { left: colX + "px", top: (digY + i * lh) + "px", fontSize: size + "px",
    lineHeight: lh + "px", fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" }));
  /* strike: one rule per line, each tilted about its centre (crosses the glyphs' middle), drawn from the left */
  const rules = !strike ? [] : lines.map((s, i) => {
    const lw = UI.measure(s, size, UI.F.bold), tiltDeg = lines.length > 1 ? -3 : -6;
    const rh = Math.max(5, Math.round(size * 0.065)), ry = digY + i * lh + lh / 2 - rh / 2 + size * 0.02;
    const tilt = UI.el({ left: (colX - 10) + "px", top: ry + "px", width: (lw + 20) + "px", height: rh + "px", transformOrigin: "50% 50%" }, card);
    gsap.set(tilt, { rotation: tiltDeg });
    return UI.el({ left: "0px", top: "0px", width: (lw + 20) + "px", height: rh + "px", borderRadius: rh / 2 + "px",
      background: T.red, transformOrigin: "0 50%", boxShadow: "0 2px 10px rgba(0,0,0,.35)" }, tilt);
  });

  /* choreography: card rises, hands sweep to the time, digits land on the word; seconds tick */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  labEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.12 + i * 0.06, "mask", { d: 0.5 }));
  digEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.16 + i * 0.08, "rise", { d: 0.6, dy: 14 }));
  const hA = ((hh % 12) + mm / 60) * 30, mA = mm * 6;
  tl.fromTo(hourH, { rotation: hA - 60 }, { rotation: hA, duration: 0.9, ease: "expo.out", immediateRender: false }, t.inAt + 0.08);
  tl.fromTo(minH, { rotation: mA - 180 }, { rotation: mA, duration: 1.0, ease: "expo.out", immediateRender: false }, t.inAt + 0.08);
  tl.set(hourH, { rotation: hA - 60 }, 0); tl.set(minH, { rotation: mA - 180 }, 0);
  const strikeAt = strike ? UI.beats(1, t.imp + 0.45, t.exitAt - 0.6)[0] : t.exitAt;
  for (let k = 0, at = t.imp; at < Math.min(strikeAt, t.exitAt); k++, at += 1) {
    tl.to(secH, { rotation: 6 * (k + 1), duration: 0.16, ease: "back.out(1.4)" }, at);
  }
  if (rules.length) {
    rules.forEach((r, i) => {
      tl.fromTo(r, { scaleX: 0 }, { scaleX: 1, duration: 0.42, ease: "power3.out", immediateRender: false }, strikeAt + i * 0.12);
      tl.set(r, { scaleX: 0 }, 0);
    });
    digEls.forEach((e) => tl.to(e, { color: T.ink3, duration: 0.3, ease: "power2.out" }, strikeAt + 0.08));
    tl.to(dial.box, { opacity: 0.55, duration: 0.4, ease: "power2.out" }, strikeAt + 0.08);
  }
  UI.drift(tl, G, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
