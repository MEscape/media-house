/* sc_small_multiples: one mini bar chart per measure, side by side on one grid, full screen. Spec:
   {columns: [..], rows: [[name, v1, ...]], current?: <row index | name>, title?, eyebrow?, beats?}
   The item names run down the left once; each measure gets its own glass panel with a bar per
   item on the same rows, scaled to that measure, so one product can be followed across every
   measure (the current row lit in the accent).  Panels build left to right on the beats.
   `columns` may lead with the name header (like `matrix`); non-numeric cells show as text. */
SKINS.sc_small_multiples = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const low = (s) => String(s == null ? "" : s).toLocaleLowerCase("de").trim();
  const pv = (v) => (typeof v === "number" ? { num: v, dec: Number.isInteger(v) ? 0 : Math.min(2, (String(v).split(".")[1] || "").length), grouped: Math.abs(v) >= 10000 }
    : v != null && UI.parse(v) ? UI.parse(v) : null);
  const rows = (S.rows || []).filter((r) => Array.isArray(r) && r.length).slice(0, 8);
  if (!rows.length) return;
  const cols = (S.columns || []).map(String);
  const nAll = Math.max(1, ...rows.map((r) => r.length - 1)), nV = Math.min(6, nAll);
  const heads = (cols.length === nAll + 1 ? cols.slice(1) : cols).slice(0, nV);
  while (heads.length < nV) heads.push("");
  let cur = -1;
  if (typeof S.current === "number") cur = S.current;
  else if (S.current != null) cur = rows.findIndex((r) => low(r[0]) === low(S.current));

  /* column heads: one size for all, up to two lines each */
  const headType = (hs0, w, max, min) => {
    const wrapH = (s, z) => { const L = [""]; s.split(/\s+/).filter(Boolean).forEach((wd) => { const k = L.length - 1, nx = L[k] ? L[k] + " " + wd : wd;
      if (!L[k] || UI.measure(nx, z, UI.F.bold, 0.12) <= w) L[k] = nx; else L.push(wd); }); return L; };
    let z = max;
    const ok = () => hs0.every((s) => { const L = wrapH(s, z); return L.length <= 2 && L.every((l) => UI.measure(l, z, UI.F.bold, 0.12) <= w); });
    while (z > min && !ok()) z -= 1;
    return { size: z, lines: hs0.map((s) => wrapH(s, z).slice(0, 2)) };
  };
  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);
  const X = 136, W = 1920 - X * 2, head = [];
  let y = 0;
  if (S.title || S.eyebrow) {
    y = 88;
    if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X, y, { size: 22, color: T.accent })); y += 40; }
    if (S.title) {                                   // one line if it fits at >= 40 px, else two lines (never off the frame)
      const tt = String(S.title), one = UI.fitSize(tt, W, 56, 40, UI.F.bold), two = UI.measure(tt, one, UI.F.bold) > W;
      const ts = two ? UI.fitSize(tt, W * 1.8, 48, 28, UI.F.bold) : one, nl = two ? 2 : 1;
      head.push(UI.text(cam, tt, { left: X + "px", top: y + "px", width: W + "px", fontSize: ts + "px", letterSpacing: "-0.01em", whiteSpace: "normal",
        lineHeight: "1.12", maxHeight: (ts * 1.12 * nl + 2) + "px", overflow: "hidden" }));
      y += ts * 1.12 * nl + ts * 0.1;
    }
    y += 32;
  }
  const nR = rows.length, hdH = 92, gap = 16;
  const availH = 1080 - (y || 120) - 96;
  const rowH = Math.max(56, Math.min(104, Math.floor((availH - hdH - 16) / nR)));
  const pH = hdH + rowH * nR + 16;
  const ty = y ? Math.round(y + Math.max(0, (1080 - 72 - y - pH) / 2) * 0.6) : Math.round((1080 - pH) / 2);
  const nameSz0 = Math.min(30, Math.round(rowH * 0.36));
  const nameW = Math.max(240, Math.min(420, Math.max(...rows.map((r) => UI.measure(String(r[0] || ""), nameSz0, UI.F.bold))) + 32));
  const pw = (W - nameW - gap * (nV - 1)) / nV;
  const HT = headType(heads.map((h) => String(h).toUpperCase()), pw - 36, 18, 11);
  const nameEls = rows.map((r, i) => {
    const s = String(r[0] == null ? "" : r[0]), sz = nameSz0;   // one size, long names end in an ellipsis
    return UI.text(cam, s, { left: X + "px", top: (ty + hdH + i * rowH + rowH / 2 - sz * 0.62) + "px", width: (nameW - 32) + "px", fontSize: sz + "px",
      color: i === cur ? T.accent : T.ink, overflow: "hidden", textOverflow: "ellipsis" });
  });
  const rules = rows.map((_, i) => (i ? UI.hairline(cam, X, ty + hdH + i * rowH, W, { color: "rgba(255,255,255,.05)" }) : null)).filter(Boolean);
  const panels = heads.map((h, c) => {
    const px = X + nameW + c * (pw + gap);
    const pn = UI.panel(cam, px, ty, pw, pH, { r: 14 });
    const ip = 18, iw = pw - ip * 2;
    const hs = HT.size, hl = HT.lines[c];
    hl.forEach((l, k) => UI.text(pn, l, { left: ip + "px", top: ((hdH - 12 - hl.length * hs * 1.3) / 2 + k * hs * 1.3) + "px", width: iw + "px", fontSize: hs + "px",
      letterSpacing: "0.12em", color: T.ink2, overflow: "hidden", textOverflow: "ellipsis" }));
    UI.hairline(pn, 0, hdH - 12, pw, { color: T.line2 });
    const ps = rows.map((r) => pv(r[c + 1]));
    const mx = Math.max(0, ...ps.filter(Boolean).map((p) => p.num)) || 1;
    const txts = rows.map((r, i) => (ps[i] ? UI.fmt(ps[i].num, ps[i].dec, ps[i].grouped) : String(r[c + 1] == null ? "" : r[c + 1])));
    const vs = Math.min(24, Math.round(rowH * 0.3)), vW = Math.min(iw * 0.5, Math.max(...txts.map((s) => UI.measure(s, vs, UI.F.bold))) + 10);
    const bw = iw - vW;
    const bars = rows.map((r, i) => {
      const cy = hdH + i * rowH + rowH / 2, on = i === cur, p = ps[i];
      const vsz = UI.fitSize(txts[i], vW - 4, vs, 11, UI.F.bold);
      const vEl = UI.text(pn, txts[i], { left: (ip + bw) + "px", width: vW + "px", textAlign: "right", top: (cy - vsz * 0.62) + "px", fontSize: vsz + "px",
        color: on ? T.accent : p ? T.ink : T.ink3, fontVariantNumeric: "tabular-nums", overflow: "hidden" });
      const bh = Math.max(8, Math.min(16, Math.round(rowH * 0.18)));
      const bar = p ? UI.el({ left: ip + "px", top: (cy - bh / 2) + "px", width: (p.num > 0 ? Math.max(bh, (bw - 12) * p.num / mx) : 0) + "px", height: bh + "px",
        borderRadius: (bh / 2) + "px", background: on ? T.accent : "rgba(255,255,255,.55)", transformOrigin: "0 50%",
        boxShadow: on ? "0 0 16px rgba(244,222,25,.25)" : "none" }, pn) : null;
      return { vEl, bar, p };
    });
    return { pn, bars };
  });

  /* choreography */
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  FT(cam, { scale: 1 }, { scale: 1.03, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  nameEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.2 + i * 0.06, "slide", { d: 0.55, dx: -24 }));
  rules.forEach((l) => FT(l, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt + 0.25));
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.imp - 0.2, t.inAt + 0.35);
  const bt = UI.beats(nV, first, hasBeats ? t.exitAt - 1.0 : Math.min(t.exitAt - 1.0, first + 0.3 * (nV - 1)));
  panels.forEach((pn, c) => {
    UI.enter(tl, pn.pn, bt[c], "rise", { d: 0.6, dy: 18 });
    pn.bars.forEach((b, i) => {
      if (b.bar) FT(b.bar, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, bt[c] + 0.15 + i * 0.05);
      if (b.p) UI.roll(tl, b.vEl, 0, b.p.num, bt[c] + 0.15 + i * 0.05, 0.8, { dec: b.p.dec, grouped: b.p.grouped });
    });
  });
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
