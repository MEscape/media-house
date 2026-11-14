/* sc_matrix: products x measures as an editorial comparison table, full screen. Spec:
   {columns: [..], rows: [[name, v1, ...]], winners?: {"<col label or index>": <row index | row name | [..]>},
    approx_cols?: [<col label or index>], title?, eyebrow?, beats?}
   `columns` holds the measure headers (optionally led by the name header).  The name column sets
   first, then the table builds column by column on the beats (a soft light scans into the column,
   values rise row by row), and each column's winner cell takes an accent chip. */
SKINS.sc_matrix = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };   // from-state holds until the tween starts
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
  const low = (s) => String(s == null ? "" : s).toLocaleLowerCase("de").trim();
  const show = (v) => (typeof v === "number" ? UI.fmt(v, Number.isInteger(v) ? 0 : Math.min(2, (String(v).split(".")[1] || "").length), Math.abs(v) >= 10000) : String(v == null ? "" : v));

  const rows = (S.rows || []).filter((r) => Array.isArray(r) && r.length).slice(0, 10);
  const cols = (S.columns || []).map(String);
  const nV = Math.max(1, ...rows.map((r) => r.length - 1), cols.length && rows.length ? 0 : cols.length);
  const nameHead = cols.length === nV + 1 ? cols[0] : "";
  const heads = cols.length === nV + 1 ? cols.slice(1) : Array.from({ length: nV }, (_, i) => cols[i] || "");
  const colIndex = (key) => {                       // a column given by label or index -> measure index
    if (typeof key === "number" || /^\d+$/.test(String(key))) {
      const n = Number(key);
      return cols.length === nV + 1 ? (n >= 1 && n <= nV ? n - 1 : n < nV ? n : -1) : (n < nV ? n : -1);
    }
    const i = heads.findIndex((h) => low(h) === low(key));
    return i;
  };
  const rowIndex = (v) => {
    if (typeof v === "number") return v >= 0 && v < rows.length ? v : -1;
    const q = low(v); let i = rows.findIndex((r) => low(r[0]) === q);
    if (i < 0 && q) i = rows.findIndex((r) => low(r[0]).includes(q));
    return i;
  };
  const win = Array.from({ length: nV }, () => new Set());
  Object.entries(S.winners || {}).forEach(([k, v]) => {
    const ci = colIndex(k); if (ci < 0) return;
    (Array.isArray(v) ? v : [v]).forEach((x) => { const ri = rowIndex(x); if (ri >= 0) win[ci].add(ri); });
  });
  const approx = new Set((S.approx_cols || []).map(colIndex).filter((i) => i >= 0));

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);

  /* header */
  const X = 136, W = 1920 - X * 2;
  const head = [];
  let y = 0;
  if (S.title || S.eyebrow) {
    y = 88;
    if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X, y, { size: 22, color: T.accent })); y += 40; }
    if (S.title) { const ts = UI.fitSize(String(S.title), W, 56, 32, UI.F.bold); head.push(UI.text(cam, S.title, { left: X + "px", top: y + "px", fontSize: ts + "px", letterSpacing: "-0.01em" })); y += ts * 1.2; }
    y += 32;
  }

  /* table geometry */
  const nR = Math.max(1, rows.length), pad = 40;
  const hdH = 104, availH = 1080 - (y || 96) - 96;
  const rowH = Math.max(64, Math.min(116, Math.floor((availH - hdH) / nR)));
  const tblH = hdH + rowH * nR + 16;
  const ty = y ? Math.round(y + Math.max(0, (1080 - 72 - y - tblH) / 2) * 0.7) : Math.round((1080 - tblH) / 2);
  const nameSz0 = Math.min(34, Math.round(rowH * 0.36));
  const nameW = Math.max(320, Math.min(520, Math.max(...rows.map((r) => UI.measure(String(r[0] || ""), nameSz0, UI.F.bold)), 0) + pad + 48));
  const cw = (W - nameW - pad) / nV;
  const tbl = UI.panel(cam, X, ty, W, tblH, { r: 20 });
  /* column scan lights (one per column, behind the values) */
  const scans = heads.map((_, c) => UI.el({ left: (nameW + c * cw) + "px", top: "8px", width: cw + "px", height: (tblH - 16) + "px", borderRadius: "14px",
    background: "linear-gradient(180deg, rgba(255,255,255,.07), rgba(255,255,255,.02))", opacity: 0 }, tbl));
  /* row zebra + hairlines */
  const lines = [];
  for (let r = 0; r < nR; r++) {
    lines.push(UI.hairline(tbl, pad, hdH + r * rowH, W - pad * 2, { color: r === 0 ? T.line : T.line2 }));
  }
  if (nameHead) head.push(UI.label(tbl, nameHead, pad, hdH - 50, { size: 20, color: T.ink3 }));
  /* name column */
  const nameEls = rows.map((r, i) => {
    const s = String(r[0] == null ? "" : r[0]);
    const nt = setType(s, nameW - pad - 24, nameSz0, 16, rowH >= 84 ? 2 : 1, UI.F.bold, 0), lh = Math.round(nt.size * 1.18);
    const g = UI.el({ left: pad + "px", top: (hdH + i * rowH + (rowH - lh * nt.lines.length) / 2) + "px", width: (nameW - pad) + "px", height: (lh * nt.lines.length) + "px" }, tbl);
    nt.lines.forEach((l, j) => UI.text(g, l, { left: "0px", top: (j * lh) + "px", fontSize: nt.size + "px", lineHeight: lh + "px" }));
    return g;
  });
  /* columns */
  const valSz0 = Math.min(38, Math.round(rowH * 0.38));
  const colEls = heads.map((h, c) => {
    const cx = nameW + c * cw + cw / 2;
    const ht = setType(String(h).toUpperCase(), cw - 24, 20, 13, 2, UI.F.bold, 0.12);
    const hEls = ht.lines.map((s, k) => UI.text(tbl, s, { left: (cx - cw / 2) + "px", width: cw + "px", textAlign: "center",
      top: (hdH - 30 - (ht.lines.length - 1 - k) * ht.size * 1.3 - ht.size) + "px", fontSize: ht.size + "px", letterSpacing: "0.12em", color: T.ink2 }));
    const vals = rows.map((r, i) => {
      const raw = r[c + 1], s = (approx.has(c) && raw !== "" && raw != null ? "≈ " : "") + show(raw);
      const sz = UI.fitSize(s, cw - 48, valSz0, 16, UI.F.bold);
      const isW = win[c].has(i), cy = hdH + i * rowH + rowH / 2;
      let pill = null;
      if (isW && s) {
        const pw = UI.measure(s, sz, UI.F.bold) + 36, ph = Math.round(sz * 1.55);
        pill = UI.el({ left: (cx - pw / 2) + "px", top: (cy - ph / 2) + "px", width: pw + "px", height: ph + "px", borderRadius: (ph / 2) + "px",
          background: T.accent, boxShadow: `0 8px 24px ${T.accent}40` }, tbl);
      }
      const el = UI.text(tbl, s, { left: (cx - cw / 2) + "px", width: cw + "px", textAlign: "center", top: (cy - sz * 0.62) + "px", fontSize: sz + "px",
        lineHeight: (sz * 1.24) + "px", fontVariantNumeric: "tabular-nums", color: T.ink });
      return { el, pill, isW };
    });
    return { hEls, vals };
  });

  /* ---------- choreography ---------- */
  FT(cam, { scale: 1 }, { scale: 1.04, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  UI.enter(tl, tbl, t.inAt + 0.1, "rise", { d: 0.7, dy: 24 });
  lines.forEach((l, i) => FT(l, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt + 0.25 + i * 0.04));
  nameEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.3 + i * 0.07, "slide", { d: 0.55, dx: -24 }));
  const first = Math.max(t.imp, t.inAt + 0.45 + nR * 0.07);
  /* winner_beats (local s): the speaker names each category's winner; the table builds fast
     before the first one and each winner chip lands on its word */
  const wb = {};
  (S.winner_beats || []).forEach((w) => { if (w && isFinite(w.at)) wb[colIndex(String(w.col))] = Number(w.at); });
  const named = Object.keys(wb).length > 0;
  const lastBuild = named ? Math.max(first, Math.min(first + 1.6, Math.min(...Object.values(wb)) - 0.3)) : Math.max(first, t.exitAt - 1.2);
  const bt = named ? Array.from({ length: nV }, (_, c) => first + (lastBuild - first) * (nV <= 1 ? 0 : c / (nV - 1))) : UI.beats(nV, first, lastBuild);
  colEls.forEach((C, c) => {
    const b = bt[c];
    FT(scans[c], { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, b - 0.05);
    tl.to(scans[c], { opacity: 0, duration: 0.6, ease: "power2.inOut" }, (c + 1 < nV ? bt[c + 1] : b + 0.7));
    C.hEls.forEach((h) => UI.enter(tl, h, b, "mask", { d: 0.5 }));
    C.vals.forEach((v, i) => UI.enter(tl, v.el, b + 0.06 + i * 0.06, "rise", { d: 0.5, dy: 12 }));
    const wAt = (c in wb) ? Math.min(Math.max(wb[c], b + 0.4), t.exitAt - 0.3) : b + 0.12 + nR * 0.06 + 0.15;
    C.vals.forEach((v) => {
      if (!v.pill) return;
      FT(v.pill, { opacity: 0, scale: 0.8 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.5)", immediateRender: false }, wAt);
      tl.set(v.pill, { opacity: 0 }, 0);
      tl.to(v.el, { color: "#111111", duration: 0.2 }, wAt + 0.05);
    });
  });
  /* exit */
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
