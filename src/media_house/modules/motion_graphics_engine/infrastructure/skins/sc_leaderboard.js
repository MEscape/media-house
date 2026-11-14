/* sc_leaderboard: the winner per category as an awards board, full screen. Spec:
   {title, eyebrow?, categories: [{label, winner, value}], beats?}
   Category cards (one row up to 4, two rows above) build on the beats: the category label wipes
   in, the winner's name rises out of its mask, the value counts up in the accent under a lit
   hairline.  The title sets the frame first. */
SKINS.sc_leaderboard = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  const wrap = (s, size, fam, maxW, tr) => {
    const words = String(s || "").split(/\s+/).filter(Boolean), lines = [];
    let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam, tr) > maxW) { lines.push(cur); cur = w; } else cur = nx; }
    if (cur) lines.push(cur);
    return lines;
  };
  const setType = (s, maxW, max, min, maxLines, fam, tr) => {
    let size = max, lines = wrap(s, size, fam, maxW, tr);
    while (size > min && (lines.length > maxLines || lines.some((l) => UI.measure(l, size, fam, tr) > maxW))) { size -= 1; lines = wrap(s, size, fam, maxW, tr); }
    return { size, lines };
  };

  const cats = (S.categories || []).filter((c) => c && (c.label != null || c.winner != null)).slice(0, 8);
  const n = Math.max(1, cats.length);
  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);

  /* header */
  const X = 136, W = 1920 - X * 2, head = [];
  let y = 96;
  if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X, y, { size: 22, color: T.accent })); y += 42; }
  if (S.title) {
    const tt = setType(String(S.title), W, 64, 34, 2, UI.F.bold);
    tt.lines.forEach((l, i) => head.push(UI.text(cam, l, { left: X + "px", top: (y + i * tt.size * 1.12) + "px", fontSize: tt.size + "px", letterSpacing: "-0.01em" })));
    y += tt.lines.length * tt.size * 1.12;
  }
  const top = Math.max(y + 56, 260), bottom = 1080 - 104;

  /* grid of cards */
  const cols = n <= 4 ? n : Math.ceil(n / 2), rows = n <= 4 ? 1 : 2, gap = 24;
  const cw = (W - gap * (cols - 1)) / cols, ch = Math.min(rows === 1 ? 470 : 320, (bottom - top - gap * (rows - 1)) / rows);
  const gy = top + Math.max(0, (bottom - top - (ch * rows + gap * (rows - 1))) / 2) * 0.6;
  const pad = 36;
  /* shared type sizes so the board reads as one system */
  const nameSz = Math.min(...cats.map((c) => setType(String(c.winner == null ? "" : c.winner), cw - pad * 2, rows === 1 ? 60 : 40, 24, 2, UI.F.bold).size), rows === 1 ? 60 : 40);
  const valSz = Math.min(...cats.map((c) => UI.fitSize(String(c.value == null ? "" : c.value), cw - pad * 2, rows === 1 ? 72 : 52, 24, UI.F.bold)), rows === 1 ? 72 : 52);
  const cards = cats.map((c, i) => {
    const col = i % cols, row = Math.floor(i / cols);
    const cx = X + col * (cw + gap), cy = gy + row * (ch + gap);
    const card = UI.panel(cam, cx, cy, cw, ch, { r: 20, clip: true });
    const glow = UI.el({ left: (-cw * 0.2) + "px", top: (-ch * 0.6) + "px", width: (cw * 1.4) + "px", height: (ch * 1.0) + "px", borderRadius: "50%",
      background: `radial-gradient(closest-side, ${T.accent}1A, transparent)` }, card);
    const ghostSz = rows === 1 ? 220 : 150;
    const ghost = UI.text(card, String(i + 1), { left: (cw - pad - 400) + "px", width: "400px", textAlign: "right", top: (-ghostSz * 0.12) + "px", fontFamily: UI.F.black,
      fontSize: ghostSz + "px", lineHeight: ghostSz + "px", color: "rgba(255,255,255,.045)", letterSpacing: "-0.04em" });
    const idx = UI.text(card, String(i + 1).padStart(2, "0"), { left: pad + "px", top: (pad - 4) + "px", fontSize: "22px", color: T.accent, fontVariantNumeric: "tabular-nums", letterSpacing: "0.06em" });
    const ls = setType(String(c.label == null ? "" : c.label).toUpperCase(), cw - pad * 2 - 56, 22, 14, 2, UI.F.bold, 0.12);
    const lab = UI.el({ left: (pad + 52) + "px", top: (pad - 2) + "px", width: (cw - pad * 2 - 52) + "px", height: "64px" }, card);
    ls.lines.forEach((l, j) => UI.text(lab, l, { left: "0px", top: (j * ls.size * 1.35) + "px", fontSize: ls.size + "px", letterSpacing: "0.12em", color: T.ink2 }));
    /* winner name, set in masks so it rises out of a clean edge */
    const nt = setType(String(c.winner == null ? "" : c.winner), cw - pad * 2, nameSz, 18, 2, UI.F.bold);
    if (nt.lines.length > 1) {                     // balance two-line names (no orphan word)
      let bw = cw - pad * 2;
      for (let k = 0; k < 20; k++) { const nl = wrap(String(c.winner), nt.size, UI.F.bold, bw * 0.95); if (nl.length > nt.lines.length) break; bw *= 0.95; nt.lines = nl; }
    }
    const nlh = Math.round(nt.size * 1.12);
    const valY = ch - pad - valSz * 1.1, ruleY = valY - 22;
    const nameY = rows === 1 ? Math.max(pad + 90, ruleY - 40 - nt.lines.length * nlh) : pad + 64;
    const names = nt.lines.map((l, j) => {
      const m = UI.el({ left: pad + "px", top: (nameY + j * nlh) + "px", width: (cw - pad * 2) + "px", height: Math.round(nt.size * 1.3) + "px", overflow: "hidden" }, card);
      const tx = UI.text(m, l, { left: "0px", top: "0px", fontSize: nt.size + "px", lineHeight: (nt.size * 1.2) + "px", letterSpacing: "-0.01em" });
      return tx;
    });
    const rule = UI.hairline(card, pad, ruleY, cw - pad * 2, { color: T.line });
    const lit = UI.hairline(card, pad, ruleY - 1, Math.min(120, cw * 0.3), { h: 3, color: T.accent });
    const pv = UI.parse(c.value);
    const vEl = UI.text(card, String(c.value == null ? "" : c.value), { left: pad + "px", top: valY + "px", fontSize: valSz + "px", lineHeight: (valSz * 1.1) + "px",
      color: T.accent, fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" });
    return { card, glow, ghost, idx, lab, names, rule, lit, vEl, pv };
  });

  /* ---------- choreography ---------- */
  FT(cam, { scale: 1 }, { scale: 1.04, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.08, "rise", { d: 0.6, dy: 14 }));
  const first = Math.max(t.imp - 0.1, t.inAt + 0.3 + head.length * 0.08);
  const bt = UI.beats(cards.length, first, Math.max(first, t.exitAt - 1.3));
  cards.forEach((C, i) => {
    const b = bt[i];
    UI.enter(tl, C.card, b, "rise", { d: 0.65, dy: 28 });
    FT(C.glow, { opacity: 0 }, { opacity: 1, duration: 1.2, ease: "power2.out", immediateRender: false }, b + 0.1);
    FT(C.ghost, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 1.2, ease: "expo.out", immediateRender: false }, b + 0.1);
    UI.enter(tl, C.idx, b + 0.12, "rise", { d: 0.45, dy: 8 });
    UI.enter(tl, C.lab, b + 0.14, "mask", { d: 0.55 });
    C.names.forEach((tx, j) => FT(tx, { yPercent: 110 }, { yPercent: 0, duration: 0.7, ease: "expo.out", immediateRender: false }, b + 0.2 + j * 0.08));
    FT(C.rule, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, b + 0.25);
    FT(C.lit, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, b + 0.5);
    UI.enter(tl, C.vEl, b + 0.35, "rise", { d: 0.5, dy: 10 });
    if (C.pv && C.pv.num > 0) UI.roll(tl, C.vEl, 0, C.pv.num, b + 0.35, 0.8, { dec: C.pv.dec, grouped: C.pv.grouped, pre: C.pv.pre, suf: C.pv.suf ? " " + C.pv.suf : "" });
  });
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
