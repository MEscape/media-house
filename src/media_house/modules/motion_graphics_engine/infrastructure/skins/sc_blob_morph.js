/* sc_blob_morph: a two-state contrast inside one card; a soft accent shape morphs behind the
   text as the state changes. Spec: {before, after, before_label?, after_label?, eyebrow?, beats?}
   The before state sets first; on the beat (the word that turns it) the before text lifts away,
   the shape behind morphs (calm, no bounce) and the after state rises in, its label in the
   accent.  Two small dots mark the state.  The shape keeps turning very slowly during the hold. */
SKINS.sc_blob_morph = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const str = (v) => String(v == null ? "" : v).trim();
  const before = str(S.before), after = str(S.after), bl = str(S.before_label), al = str(S.after_label), eyebrow = str(S.eyebrow);
  const wrap = (s, size, fam, w) => {
    const out = []; let c = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = c ? c + " " + wd : wd;
      if (c && UI.measure(nx, size, fam) > w) { out.push(c); c = wd; } else c = nx;
    }
    if (c) out.push(c);
    return out;
  };
  const W = 560, pad = 40, inner = W - pad * 2;
  /* one size for both states: the largest at which both fit 3 lines */
  let size = 60;
  const ok = (z) => [before, after].every((s) => wrap(s, z, UI.F.bold, inner).length <= 3 && !s.split(/\s+/).some((w) => UI.measure(w, z, UI.F.bold) > inner));
  while (size > 24 && !ok(size)) size -= 2;
  const clip = (s) => {
    const l = wrap(s, size, UI.F.bold, inner);
    if (l.length <= 3) return l;
    let last = l.slice(2).join(" "); while (last.length > 1 && UI.measure(last + "…", size, UI.F.bold) > inner) last = last.slice(0, -1).trimEnd();
    return [l[0], l[1], last + "…"];
  };
  const bLines = clip(before), aLines = clip(after), lh = Math.round(size * 1.12);
  const nL = Math.max(1, bLines.length, aLines.length);
  const headH = eyebrow ? 72 : 36, labH = bl || al ? 40 : 0;
  const H = headH + labH + nL * lh + 40 + 14 + 32;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { clip: true });
  /* the shape: 8-point closed spline, radii blend between two fixed outlines */
  const RA = [1, 0.82, 0.95, 0.78, 1.05, 0.85, 0.92, 0.8], RB = [0.84, 1.04, 0.8, 1.02, 0.86, 1.06, 0.82, 0.98];
  const sv = K.svgBox(W, H, card, { left: "0px", top: "0px" });
  const cx = W * 0.64, cy = H * 0.54, rx = Math.min(W * 0.36, H * 0.75), ry = H * 0.44;
  const blob = K.svg("path", { fill: T.accent, "fill-opacity": 0.065 }, sv.svg);
  const blob2 = K.svg("path", { fill: "none", stroke: T.accent, "stroke-opacity": 0.22, "stroke-width": 1.5 }, sv.svg);
  const st = { p: 0, r: 0 };
  const shape = (scale) => {
    const pts = RA.map((a, i) => { const r = a + (RB[i] - a) * st.p, th = (i / 8) * Math.PI * 2 + st.r; return [cx + Math.cos(th) * rx * r * scale, cy + Math.sin(th) * ry * r * scale]; });
    let d = `M${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
    for (let i = 0; i < 8; i++) {
      const p0 = pts[(i + 7) % 8], p1 = pts[i], p2 = pts[(i + 1) % 8], p3 = pts[(i + 2) % 8];
      d += `C${(p1[0] + (p2[0] - p0[0]) / 6).toFixed(1)} ${(p1[1] + (p2[1] - p0[1]) / 6).toFixed(1)} ${(p2[0] - (p3[0] - p1[0]) / 6).toFixed(1)} ${(p2[1] - (p3[1] - p1[1]) / 6).toFixed(1)} ${p2[0].toFixed(1)} ${p2[1].toFixed(1)}`;
    }
    return d + "Z";
  };
  const redraw = () => { blob.setAttribute("d", shape(1)); blob2.setAttribute("d", shape(0.78)); };
  redraw();
  const eb = eyebrow ? UI.label(card, eyebrow, pad, 30, { size: 20, color: T.ink2, w: inner }) : null;
  const state = (lines, label, accent) => {
    const g = UI.el({ left: "0px", top: headH + "px", width: W + "px", height: (labH + nL * lh) + "px" }, card);
    if (label) { let s = label; while (s.length > 1 && UI.measure(s.toUpperCase() + "…", 18, UI.F.bold, 0.14) > inner) s = s.slice(0, -1).trimEnd();
      UI.label(g, s === label ? s : s + "…", pad, 0, { size: 18, color: accent ? T.accent : T.ink3 }); }
    lines.forEach((l, k) => UI.text(g, l, { left: pad + "px", top: (labH + k * lh) + "px", fontSize: size + "px", lineHeight: lh + "px", letterSpacing: "-0.01em",
      color: accent ? T.ink : T.ink2, fontVariantNumeric: "tabular-nums" }));
    return g;
  };
  const gB = state(bLines, bl, false), gA = state(aLines, al, true);
  const dots = [0, 1].map((i) => UI.el({ left: (pad + i * 22) + "px", top: (H - 32 - 10) + "px", width: "10px", height: "10px", borderRadius: "50%", background: T.ink4 }, card));
  const dotOn = UI.el({ left: pad + "px", top: (H - 32 - 10) + "px", width: "10px", height: "10px", borderRadius: "50%", background: T.accent }, card);

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (eb) UI.enter(tl, eb, t.inAt + 0.1, "mask", { d: 0.5 });
  UI.enter(tl, gB, t.inAt + 0.15, "rise", { d: 0.55, dy: 12 });
  const turn = UI.beats(1, Math.max(t.imp + 0.5, t.inAt + 0.9), t.exitAt - 0.9)[0];
  tl.to(gB, { opacity: 0, y: -18, duration: 0.35, ease: "power2.in" }, turn - 0.1);
  UI.enter(tl, gA, turn + 0.2, "rise", { d: 0.6, dy: 16 });
  tl.fromTo(st, { p: 0 }, { p: 1, duration: 0.9, ease: "expo.inOut", immediateRender: false, onUpdate: redraw }, turn - 0.2);
  tl.fromTo(st, { r: 0 }, { r: 0.35, duration: Math.max(0.5, t.exitAt + t.ex - t.inAt), ease: "none", immediateRender: false, onUpdate: redraw }, t.inAt);
  tl.set(sv.box, { opacity: 0 }, 0); tl.to(sv.box, { opacity: 1, duration: 0.8, ease: "power2.out" }, t.inAt + 0.1);
  dots.forEach((d) => UI.enter(tl, d, t.inAt + 0.3, "rise", { d: 0.4, dy: 0 }));
  UI.enter(tl, dotOn, t.inAt + 0.3, "rise", { d: 0.4, dy: 0 });
  tl.to(dotOn, { x: 22, duration: 0.5, ease: "expo.inOut" }, turn);
  UI.leave(tl, card);
};
