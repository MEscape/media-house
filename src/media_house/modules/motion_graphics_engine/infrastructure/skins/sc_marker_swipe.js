/* sc_marker_swipe: a key line, then an accent marker swipes over the phrase that matters.
   Spec: {text, mark, label?, beats?}
   text: the exact words (1-3 lines, fitted); mark: the phrase inside text to highlight (matched
   word by word, case and punctuation ignored; not found = the last word); label: small eyebrow.
   beats: [when the phrase is said] -> the swipe lands then (else just after the line is in).
   The swipe runs left to right across the phrase (line by line if it wraps); the marked words
   turn dark on the accent as it passes. */
SKINS.sc_marker_swipe = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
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
  const setType = (s, maxW, max, min, maxLines, fam, tr) => {
    const fits = (ls, sz) => ls.length <= maxLines && ls.every((l) => UI.measure(l, sz, fam, tr) <= maxW);
    let size = max, lines = wrap(s, size, fam, maxW, tr);
    while (size > min && !fits(lines, size)) { size -= 1; lines = wrap(s, size, fam, maxW, tr); }
    if (!fits(lines, size)) {
      const clip = (l) => { if (UI.measure(l, size, fam, tr) <= maxW) return l; while (l.length > 1 && UI.measure(l + "…", size, fam, tr) > maxW) l = l.slice(0, -1).trimEnd(); return l + "…"; };
      lines = [...lines.slice(0, maxLines - 1), lines.slice(maxLines - 1).join(" ")].map(clip);
    } else if (lines.length > 1) {   // balance: shrink the measure while the line count holds
      let w = maxW;
      for (let k = 0; k < 20; k++) { const nw = w * 0.96, nl = wrap(s, size, fam, nw, tr); if (nl.length > lines.length || nl.some((l) => UI.measure(l, size, fam, tr) > nw)) break; w = nw; lines = nl; }
    }
    return { size, lines };
  };

  const text = clean(S.text), label = clean(S.label).toUpperCase();
  const W = 1690, H = 238, X = 32, maxW = 1500, fam = UI.F.bold;
  const labH = label ? 38 : 0;
  const ty = setType(text, maxW, 76, 34, 3, fam, -0.01);
  let size = ty.size, lh = Math.round(size * 1.2);
  if (labH + ty.lines.length * lh > H - 16) { size = Math.floor((H - 16 - labH) / ty.lines.length / 1.2); lh = Math.round(size * 1.2); }
  const lines = ty.lines.map((l) => l.split(" "));
  /* which words are marked: the first run matching the mark's words */
  const norm = (s) => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
  const flat = lines.flat(), want = clean(S.mark).split(" ").map(norm).filter(Boolean);
  let from = -1;
  for (let i = 0; want.length && i + want.length <= flat.length && from < 0; i++) if (want.every((w, k) => norm(flat[i + k]) === w)) from = i;
  const marked = new Set();
  if (from >= 0) want.forEach((_, k) => marked.add(from + k)); else marked.add(flat.length - 1);

  const blockH = labH + lines.length * lh, top0 = H - blockH - 8;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  const maxLineW = Math.max(...ty.lines.map((l) => UI.measure(l, size, fam, -0.01)), label ? UI.measure(label, 20, UI.F.bold, 0.14) + 40 : 0);
  const field = UI.el({ left: "-80px", top: (top0 - 50) + "px", width: (maxLineW + 300) + "px", height: (blockH + 110) + "px",
    background: "radial-gradient(closest-side, rgba(0,0,0,.42), rgba(0,0,0,.18) 60%, rgba(0,0,0,0))" }, G);
  const shadow = "0 2px 20px rgba(0,0,0,.45), 0 1px 3px rgba(0,0,0,.35)";
  let lab = null, bar = null;
  if (label) {
    bar = UI.el({ left: X + "px", top: (top0 + 9) + "px", width: "28px", height: "3px", background: T.accent, transformOrigin: "0 50%" }, G);
    lab = UI.label(G, label, X + 40, top0, { size: 20, color: T.ink });
    lab.style.textShadow = shadow;
  }
  /* lines: each in a mask; words placed by measured prefixes; swipe segments sit behind the words */
  const segs = [], words = [], rows = [];
  let wi = 0;
  const sp = UI.measure(" ", size, fam, -0.01);
  lines.forEach((ln, li) => {
    const ly = top0 + labH + li * lh;
    const m = UI.el({ left: (X - 16) + "px", top: (ly - Math.round(size * 0.12)) + "px", width: (maxW + 40) + "px", height: Math.ceil(lh + size * 0.34) + "px", overflow: "hidden" }, G);
    const row = UI.el({ left: "0px", top: "0px", width: (maxW + 40) + "px", height: Math.ceil(lh + size * 0.34) + "px" }, m);
    rows.push(row);
    let x = 16, run = null;
    ln.forEach((w) => {
      const ww = UI.measure(w, size, fam, -0.01), on = marked.has(wi);
      if (on) { if (!run) { run = { x0: x, x1: x + ww, row, words: [] }; segs.push(run); } else run.x1 = x + ww; }
      else run = null;
      const s = UI.text(row, w, { left: x + "px", top: Math.round(size * 0.12) + "px", fontFamily: fam, fontSize: size + "px", lineHeight: lh + "px", letterSpacing: "-0.01em", textShadow: shadow });
      words.push({ s, on, x, ww });
      if (on) run.words.push(words[words.length - 1]);
      x += ww + sp; wi++;
    });
  });
  const padH = size * 0.14;
  segs.forEach((g) => {
    g.el = UI.el({ left: (g.x0 - padH) + "px", top: Math.round(size * 0.12 + lh * 0.2) + "px", width: (g.x1 - g.x0 + padH * 2) + "px", height: Math.round(lh * 0.7) + "px",
      borderRadius: T.r.sm + "px", background: T.accent, transformOrigin: "0 50%", boxShadow: "0 4px 18px rgba(0,0,0,.25)" }, g.row);
    g.row.insertBefore(g.el, g.row.firstChild);
  });

  /* choreography: field, label, lines rise; the swipe lands on the beat */
  const first = Math.max(t.inAt + 0.08, t.imp - 0.4);
  tl.fromTo(field, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power2.out", immediateRender: false }, Math.max(0, first - 0.15));
  tl.set(field, { opacity: 0 }, 0);
  if (lab) {
    tl.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, Math.max(0, first - 0.12));
    tl.set(bar, { scaleX: 0 }, 0);
    UI.enter(tl, lab, Math.max(0, first - 0.06), "mask", { d: 0.5 });
  }
  rows.forEach((r, i) => { tl.fromTo(r, { yPercent: 100 }, { yPercent: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, first + i * 0.1); tl.set(r, { yPercent: 100 }, 0); });
  const b = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const swipeAt = Math.min(Math.max(b.length ? b[0] - 0.15 : first + 0.55 + rows.length * 0.1, first + 0.45), t.exitAt - 0.9);
  const totalW = segs.reduce((a, g) => a + (g.x1 - g.x0), 0) || 1, swipeD = Math.min(0.6, 0.32 + segs.length * 0.1);
  let at = swipeAt;
  segs.forEach((g) => {
    const d = swipeD * (g.x1 - g.x0) / totalW;
    tl.fromTo(g.el, { scaleX: 0 }, { scaleX: 1, duration: Math.max(0.16, d), ease: segs.length > 1 ? "power1.inOut" : "power3.inOut", immediateRender: false }, at);
    tl.set(g.el, { scaleX: 0 }, 0);
    g.words.forEach((w) => {
      const wt = at + Math.max(0.16, d) * ((w.x + w.ww * 0.5 - g.x0) / Math.max(1, g.x1 - g.x0));
      tl.to(w.s, { color: "#111111", duration: 0.12, ease: "none" }, wt - 0.06);
      tl.set(w.s, { textShadow: "none" }, wt - 0.06);
      tl.set(w.s, { color: T.ink, textShadow: shadow }, 0);
    });
    at += Math.max(0.16, d);
  });
  UI.drift(tl, G, at + 0.2, t.exitAt);
  rows.forEach((r, i) => tl.to(r, { yPercent: -100, duration: t.ex, ease: "power2.in" }, t.exitAt - 0.08 + i * 0.025));
  [field, bar, lab].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt - 0.05));
};
