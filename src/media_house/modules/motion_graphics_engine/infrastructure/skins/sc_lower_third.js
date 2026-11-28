/* sc_lower_third: the channel's lower-third family (name, title and source bars that match).
   Spec: {text, sub?, label?, kind?: "name"|"title"|"source"}
   name: a person or brand with a role line (largest); title: a topic line, up to two lines;
   source: a compact footnote bar.  A glass bar bottom-left: the accent spine grows, the bar opens
   from it, the lines rise out of their masks; on exit the bar closes back into the spine. */
SKINS.sc_lower_third = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.32);
  const clean = (v) => (v == null ? "" : String(v)).trim().replace(/\s+/g, " ");
  const wrap = (s, size, fam, maxW, tr) => {
    const out = []; let cur = "";
    for (const w of s.split(" ").filter(Boolean)) {
      const nx = cur ? cur + " " + w : w;
      if (cur && UI.measure(nx, size, fam, tr) > maxW) { out.push(cur); cur = w; } else cur = nx;
    }
    if (cur) out.push(cur);
    return out;
  };
  /* largest size <= max at which s needs <= maxLines lines; at min the tail is ellipsised */
  const setType = (s, maxW, max, min, maxLines, fam, tr) => {
    const fits = (ls, sz) => ls.length <= maxLines && ls.every((l) => UI.measure(l, sz, fam, tr) <= maxW);
    let size = max, lines = wrap(s, size, fam, maxW, tr);
    while (size > min && !fits(lines, size)) { size -= 1; lines = wrap(s, size, fam, maxW, tr); }
    if (!fits(lines, size)) {
      const clip = (l) => { if (UI.measure(l, size, fam, tr) <= maxW) return l; while (l.length > 1 && UI.measure(l + "…", size, fam, tr) > maxW) l = l.slice(0, -1).trimEnd(); return l + "…"; };
      lines = [...lines.slice(0, maxLines - 1), lines.slice(maxLines - 1).join(" ")].map(clip);
    }
    return { size, lines };
  };

  const kind = ["name", "title", "source"].includes(String(S.kind || "").toLowerCase()) ? String(S.kind).toLowerCase() : "name";
  const text = clean(S.text), sub = clean(S.sub), label = clean(S.label);
  const Z = { name: { max: 48, min: 30, lines: 1, sub: 26, fam: UI.F.bold },
    title: { max: 40, min: 26, lines: 2, sub: 24, fam: UI.F.bold },
    source: { max: 28, min: 20, lines: 2, sub: 22, fam: UI.F.regular } }[kind];
  const W = 1690, H = 238, spine = 6, padL = 28, padR = 36, padY = kind === "source" ? 16 : 20, maxW = kind === "source" ? 980 : 1080;
  const main = setType(text, maxW, Z.max, Z.min, Z.lines, Z.fam, -0.005);
  const subT = sub ? setType(sub, maxW, Z.sub, 18, 1, UI.F.regular, 0) : null;
  const labSize = kind === "source" ? 16 : 17, labH = label ? labSize + 12 : 0;
  const lh = Math.round(main.size * 1.2), subLh = subT ? Math.round(subT.size * 1.35) : 0;
  const barH = Math.round(padY * 2 + labH + main.lines.length * lh + (subT ? 4 + subLh : 0));
  const txtW = Math.max(...main.lines.map((l) => UI.measure(l, main.size, Z.fam, -0.005)),
    subT ? UI.measure(subT.lines[0], subT.size, UI.F.regular) : 0, label ? UI.measure(label.toUpperCase(), labSize, UI.F.bold, 0.14) : 0);
  const barW = Math.round(Math.max(kind === "source" ? 260 : 360, txtW + padL + padR + 8));

  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  const y0 = H - barH - 8;
  const bar = UI.panel(G, spine, y0, barW, barH, { r: T.r.sm, clip: true, bg: "rgba(16,17,20,.88)" });
  const sp = UI.el({ left: "0px", top: y0 + "px", width: spine + "px", height: barH + "px", borderRadius: "2px", background: T.accent, transformOrigin: "50% 100%" }, G);
  /* lines in their own masks */
  const masked = (s, x, y, size, lhh, css) => {
    const m = UI.el({ left: x + "px", top: (y - Math.round(size * 0.1)) + "px", width: (barW - x) + "px", height: Math.ceil(lhh + size * 0.3) + "px", overflow: "hidden" }, bar);
    const tx = UI.text(m, s, Object.assign({ left: "0px", top: Math.round(size * 0.1) + "px", fontSize: size + "px", lineHeight: lhh + "px" }, css));
    return tx;
  };
  let y = padY - 1;
  const els = [];
  if (label) { els.push(masked(label.toUpperCase(), padL, y, labSize, labSize + 2, { letterSpacing: "0.14em", color: kind === "source" ? T.ink3 : T.accent })); y += labH; }
  main.lines.forEach((l, i) => els.push(masked(l, padL, y + i * lh, main.size, lh, { fontFamily: Z.fam, letterSpacing: "-0.005em", color: kind === "source" ? T.ink2 : T.ink })));
  y += main.lines.length * lh + 4;
  if (subT) els.push(masked(subT.lines[0], padL, y, subT.size, subLh, { fontFamily: UI.F.regular, color: T.ink2 }));

  /* choreography: spine grows, the bar opens from it, lines rise 70 ms apart */
  tl.fromTo(sp, { scaleY: 0 }, { scaleY: 1, duration: 0.45, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.set(sp, { scaleY: 0 }, 0);
  UI.enter(tl, bar, t.inAt + 0.12, "mask", { d: 0.6 });
  els.forEach((e, i) => {
    tl.fromTo(e, { yPercent: 125 }, { yPercent: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt + 0.22 + i * 0.07);
    tl.set(e, { yPercent: 125 }, 0);
  });
  UI.drift(tl, G, t.inAt + 0.9, t.exitAt);
  tl.to(bar, { clipPath: "inset(0 100% 0 0)", duration: t.ex, ease: "power2.in" }, t.exitAt - 0.04);
  tl.to(bar, { opacity: 0, duration: 0.05 }, t.exitAt + t.ex - 0.05);
  tl.to(sp, { scaleY: 0, opacity: 0, duration: t.ex * 0.8, ease: "power2.in" }, t.exitAt + t.ex * 0.2);
};
