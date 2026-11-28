/* sc_versus: two options head to head, full screen. Spec:
   {left: {name, sub?, price?}, right: {name, sub?, price?},
    rows?: [{label, left, right, win?: "left" | "right" | "high" | "low"}], title?, beats?}
   + 0..2 pictures (images[0] left, images[1] right; cut-outs with alpha).
   The two sides slide in from their edges around a quiet "VS" mark; below, each row is a
   butterfly: the label in the middle, each side's value with a bar growing outward (scaled per
   row).  `win` names the better side ("high"/"low" = the larger/smaller number wins); its value
   and bar take the accent once both are in.  Rows enter on their beats. */
SKINS.sc_versus = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const side = (o) => (o && typeof o === "object" ? o : { name: o });
  const A = side(S.left), B = side(S.right);
  if (!has(A.name) || !has(B.name)) return;
  const pv = (v) => (typeof v === "number" ? { num: v, dec: Number.isInteger(v) ? 0 : Math.min(3, (String(v).split(".")[1] || "").length), grouped: Math.abs(v) >= 10000 }
    : has(v) && UI.parse(v) ? UI.parse(v) : null);
  const txt = (v, p) => (typeof v === "number" && p ? UI.fmt(p.num, p.dec, p.grouped) : String(v == null ? "" : v));
  const rows = (S.rows || []).filter((r) => r && has(r.label)).slice(0, 6).map((r) => {
    const a = pv(r.left), b = pv(r.right), w = String(r.win || "").toLowerCase();
    let win = w === "left" || w === "right" ? w : "";
    if (!win && a && b && a.num !== b.num && (w === "high" || w === "low")) win = (a.num > b.num) === (w === "high") ? "left" : "right";
    return { label: String(r.label), a, b, ta: txt(r.left, a), tb: txt(r.right, b), win };
  });
  const imgs = (P.images || []).length;
  const wrap = (s, size, maxW) => {
    const words = String(s || "").split(/\s+/).filter(Boolean), out = [];
    let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, UI.F.bold) > maxW) { out.push(cur); cur = w; } else cur = nx; }
    if (cur) out.push(cur);
    return out;
  };
  const setType = (s, maxW, max, min, maxLines) => {
    let size = max, lines = wrap(s, size, maxW);
    while (size > min && (lines.length > maxLines || lines.some((l) => UI.measure(l, size, UI.F.bold) > maxW))) { size -= 1; lines = wrap(s, size, maxW); }
    if (lines.length > maxLines) { lines = lines.slice(0, maxLines); lines[maxLines - 1] += " …"; }
    return { size, lines };
  };

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);
  const CX = 960, half = 760;                         // each side's column: CX +- (96 .. half)
  let y = 72;
  const head = [];
  if (has(S.title)) {
    const ts = UI.fitSize(String(S.title), 1648, 44, 28, UI.F.bold);
    head.push(UI.text(cam, S.title, { left: "136px", width: "1648px", textAlign: "center", top: y + "px", fontSize: ts + "px", color: T.ink2, overflow: "hidden", textOverflow: "ellipsis" }));
    y += ts * 1.25 + 24;
  }
  const rh = rows.length > 4 ? 76 : 88, rowsH = rows.length * rh;
  const colW = half - 120;
  const nA = setType(A.name, colW, 52, 26, 2), nB = setType(B.name, colW, 52, 26, 2);
  const nSize = Math.min(nA.size, nB.size), nLines = Math.max(nA.lines.length, nB.lines.length);
  const subH = has(A.sub) || has(B.sub) || has(A.price) || has(B.price) ? 52 : 0;
  const nameH = nLines * nSize * 1.15 + subH;
  const avail = 1080 - 64 - y - rowsH - (rows.length ? 56 : 0) - nameH;
  const picH = imgs ? Math.max(0, Math.min(300, avail - 24)) : 0;
  const free = (rows.length ? 1080 - 64 - rowsH - 28 - 32 : 1080 - 64) - y, stackH = picH + (picH ? 24 : 0) + nameH;
  const blockTop = y + Math.max(0, (free - stackH) / 2);   // the two sides centred in the room above the rows
  const sides = [[A, nA, -1, 0], [B, nB, 1, 1]].map(([o, nt, dir, idx]) => {
    const cx = CX + dir * (96 + colW / 2 + 24);
    const g = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px" }, cam);
    let yy = blockTop;
    if (picH && (P.images || [])[idx]) { UI.picture(g, idx, cx - colW / 2, yy, colW, picH, { edge: 0 }); }
    if (picH) yy += picH + 24;
    const lh = nSize * 1.15;
    nt.lines.forEach((l, k) => UI.text(g, l, { left: (cx - colW / 2) + "px", width: colW + "px", textAlign: "center", top: (yy + k * lh + (nLines - nt.lines.length) * lh / 2) + "px",
      fontSize: nSize + "px", lineHeight: lh + "px", letterSpacing: "-0.01em" }));
    yy += nLines * lh + 12;
    if (subH) {
      const parts = [];
      if (has(o.sub)) parts.push(["sub", String(o.sub)]);
      if (has(o.price)) parts.push(["price", String(o.price)]);
      const subS = has(o.sub) ? UI.fitSize(String(o.sub).toUpperCase(), colW - (has(o.price) ? 200 : 0), 18, 12, UI.F.bold, 0.14) : 18;
      const sw = has(o.sub) ? UI.measure(String(o.sub).toUpperCase(), subS, UI.F.bold, 0.14) : 0;
      const pw = has(o.price) ? UI.measure(String(o.price).toUpperCase(), 20, UI.F.bold, 0.12) + 28 : 0;
      const tw = sw + (sw && pw ? 20 : 0) + pw;
      let x = cx - tw / 2;
      if (has(o.sub)) { UI.label(g, o.sub, x, yy + 8, { size: subS, color: T.ink2 }); x += sw + 20; }
      if (has(o.price)) UI.chip(g, o.price, x, yy + 2, { size: 20 });
    }
    return { g, dir };
  });
  const vsY = blockTop + (picH ? picH + 24 : 0) + nLines * nSize * 1.15 / 2;
  const vs = UI.el({ left: (CX - 44) + "px", top: (vsY - 44) + "px", width: "88px", height: "88px", borderRadius: "44px", background: T.surfaceSolid,
    border: `1px solid ${T.line}`, boxSizing: "border-box", boxShadow: T.shadowSoft }, cam);
  UI.text(vs, "VS", { left: "0px", top: "0px", width: "86px", height: "86px", lineHeight: "86px", textAlign: "center", fontSize: "26px", letterSpacing: "0.08em", color: T.ink2 });
  const divider = UI.el({ left: (CX - 0.5) + "px", top: (blockTop - 10) + "px", width: "1px", height: Math.max(0, vsY - 54 - blockTop + 10) + "px", background: T.line, transformOrigin: "50% 100%" }, cam);

  /* rows (butterfly) */
  const ry0 = 1080 - 64 - rowsH;
  const tbl = rows.length ? UI.panel(cam, CX - half - 24, ry0 - 28, (half + 24) * 2, rowsH + 40, { r: 20 }) : null;
  const barMax = half - 150 - 244 - 16;
  const rowEls = rows.map((r, i) => {
    const yy = ry0 + i * rh, cy = yy + rh / 2;
    if (i) UI.hairline(cam, CX - half, yy, half * 2, { color: T.line2 });
    const ls = UI.fitSize(r.label.toUpperCase(), 260, 18, 11, UI.F.bold, 0.12);
    const lab = UI.text(cam, r.label.toUpperCase(), { left: (CX - 140) + "px", width: "280px", textAlign: "center", top: (cy - ls * 0.62) + "px", fontSize: ls + "px",
      letterSpacing: "0.12em", color: T.ink2 });
    const mx = Math.max(r.a ? Math.abs(r.a.num) : 0, r.b ? Math.abs(r.b.num) : 0) || 1;
    const mk = (p, s, dir, won) => {
      const vsz = UI.fitSize(s, 220, rh > 80 ? 34 : 30, 16, UI.F.bold);
      const x0 = CX + dir * 150;
      const val = UI.text(cam, s, { left: (dir < 0 ? x0 - 220 : x0) + "px", width: "220px", textAlign: dir < 0 ? "right" : "left", top: (cy - vsz * 0.62) + "px",
        fontSize: vsz + "px", fontVariantNumeric: "tabular-nums", color: T.ink });
      const len = p ? Math.max(6, barMax * Math.abs(p.num) / mx) : 0;
      const bx0 = x0 + dir * (220 + 24);                // bars start on one line per side
      const bar = p && p.num ? UI.el({ left: (dir < 0 ? bx0 - len : bx0) + "px", top: (cy - 5) + "px", width: len + "px", height: "10px", borderRadius: "5px",
        background: "rgba(255,255,255,.42)", transformOrigin: dir < 0 ? "100% 50%" : "0 50%" }, cam) : null;
      return { val, bar, won };
    };
    return { lab, L: mk(r.a, r.ta, -1, r.win === "left"), R: mk(r.b, r.tb, 1, r.win === "right"), r };
  });

  /* choreography */
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  FT(cam, { scale: 1 }, { scale: 1.03, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h) => UI.enter(tl, h, t.inAt, "rise", { d: 0.6, dy: 12 }));
  sides.forEach((s) => UI.enter(tl, s.g, t.inAt + 0.08, "slide", { d: 0.7, dx: s.dir * 80 }));
  UI.enter(tl, vs, t.inAt + 0.3, "scale", { d: 0.5, from: 0.8 });
  FT(divider, { scaleY: 0 }, { scaleY: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.3);
  if (tbl) UI.enter(tl, tbl, t.inAt + 0.25, "rise", { d: 0.6, dy: 16 });
  const n = rowEls.length, hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.imp, t.inAt + 0.55);
  const starts = n ? UI.beats(n, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.32 * (n - 1))) : [];
  rowEls.forEach((re, i) => {
    const at = starts[i];
    UI.enter(tl, re.lab, at, "rise", { d: 0.45, dy: 8 });
    [re.L, re.R].forEach((s) => {
      UI.enter(tl, s.val, at + 0.08, "rise", { d: 0.5, dy: 8 });
      if (s.bar) FT(s.bar, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, at + 0.1);
      if (s.won) {
        tl.to(s.val, { color: T.accent, duration: 0.25 }, at + 0.55);
        if (s.bar) tl.to(s.bar, { backgroundColor: T.accent, boxShadow: "0 0 16px rgba(244,222,25,.3)", duration: 0.25 }, at + 0.55);
      }
    });
  });
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
