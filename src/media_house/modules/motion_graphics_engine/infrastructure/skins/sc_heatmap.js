/* sc_heatmap: products x measures as a colour grid, full screen. Spec:
   {columns: [..], rows: [[name, v1, ...]], lower_wins?: [<col label or index>], title?, eyebrow?, beats?}
   Each cell is a tile whose strength (accent, faint -> full) shows where the value stands in its
   column: the best value of a column is the strongest tile (most, or least for `lower_wins`
   columns such as a price).  Values stay readable on every tile.  The grid builds column by
   column on the beats.  `columns` may lead with the name header (like `matrix`). */
SKINS.sc_heatmap = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const low = (s) => String(s == null ? "" : s).toLocaleLowerCase("de").trim();
  const show = (v) => (typeof v === "number" ? UI.fmt(v, Number.isInteger(v) ? 0 : Math.min(2, (String(v).split(".")[1] || "").length), Math.abs(v) >= 10000) : String(v == null ? "" : v));
  const val = (v) => (typeof v === "number" ? v : v != null && UI.parse(v) ? UI.parse(v).num : NaN);
  const rows = (S.rows || []).filter((r) => Array.isArray(r) && r.length).slice(0, 10);
  if (!rows.length) return;
  const cols = (S.columns || []).map(String);
  const nV = Math.max(1, ...rows.map((r) => r.length - 1));
  const nameHead = cols.length === nV + 1 ? cols[0] : "";
  const heads = cols.length === nV + 1 ? cols.slice(1) : Array.from({ length: nV }, (_, i) => cols[i] || "");
  const colIndex = (key) => {
    if (typeof key === "number" || /^\d+$/.test(String(key))) { const n = Number(key); return cols.length === nV + 1 ? (n >= 1 && n <= nV ? n - 1 : -1) : (n < nV ? n : -1); }
    return heads.findIndex((h) => low(h) === low(key));
  };
  const inv = new Set((S.lower_wins || []).map(colIndex).filter((i) => i >= 0));
  /* strength per cell: 0..1 within its column (1 = best) */
  const strength = heads.map((_, c) => {
    const vs = rows.map((r) => val(r[c + 1])), ok = vs.filter((x) => isFinite(x));
    const lo = Math.min(...ok), hi = Math.max(...ok);
    return vs.map((x) => (!isFinite(x) ? null : hi === lo ? 1 : inv.has(c) ? (hi - x) / (hi - lo) : (x - lo) / (hi - lo)));
  });
  const hex = String(T.accent).replace("#", ""), rgb = [0, 2, 4].map((i) => parseInt(hex.length === 3 ? hex[i / 2] + hex[i / 2] : hex.slice(i, i + 2), 16));
  const tint = (a) => `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${a.toFixed(3)})`;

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
  const nR = rows.length, pad = 40, hdH = 96, legH = 56;
  const availH = 1080 - (y || 96) - 80 - legH;
  const rowH = Math.max(60, Math.min(112, Math.floor((availH - hdH) / nR)));
  const tblH = hdH + rowH * nR + 24;
  const ty = y ? Math.round(y + Math.max(0, (1080 - 72 - legH - y - tblH) / 2) * 0.6) : Math.round((1080 - tblH - legH) / 2);
  const nameSz0 = Math.min(32, Math.round(rowH * 0.34));
  const nameW = Math.max(300, Math.min(500, Math.max(...rows.map((r) => UI.measure(String(r[0] || ""), nameSz0, UI.F.bold))) + pad + 40));
  const cw = (W - nameW - pad) / nV;
  const tbl = UI.panel(cam, X, ty, W, tblH, { r: 20 });
  if (nameHead) head.push(UI.label(tbl, nameHead, pad, hdH - 50, { size: 20, color: T.ink3 }));
  const nameEls = rows.map((r, i) => {
    const s = String(r[0] == null ? "" : r[0]), sz = nameSz0;   // one size, long names end in an ellipsis
    return UI.text(tbl, s, { left: pad + "px", top: (hdH + i * rowH + rowH / 2 - sz * 0.62) + "px", width: (nameW - pad - 24) + "px", fontSize: sz + "px",
      overflow: "hidden", textOverflow: "ellipsis" });
  });
  const HT = headType(heads.map((h) => String(h).toUpperCase()), cw - 20, 20, 12);
  const gp = 6, valSz0 = Math.min(34, Math.round(rowH * 0.36));
  const colEls = heads.map((h, c) => {
    const x0 = nameW + c * cw;
    const hs = HT.size, hl = HT.lines[c], hEl = UI.el({ left: x0 + "px", top: (hdH - 26 - hl.length * hs * 1.3) + "px", width: cw + "px", height: (hl.length * hs * 1.3) + "px" }, tbl);
    hl.forEach((l, k) => UI.text(hEl, l, { left: "0px", width: cw + "px", textAlign: "center", top: (k * hs * 1.3) + "px", fontSize: hs + "px",
      letterSpacing: "0.12em", color: T.ink2, overflow: "hidden", textOverflow: "ellipsis" }));
    const cells = rows.map((r, i) => {
      const k = strength[c][i], s = show(r[c + 1]);
      const a = k == null ? 0 : 0.1 + 0.9 * Math.pow(k, 1.1);
      const cell = UI.el({ left: (x0 + gp) + "px", top: (hdH + i * rowH + gp) + "px", width: (cw - gp * 2) + "px", height: (rowH - gp * 2) + "px", borderRadius: "10px",
        background: k == null ? T.raised : tint(a), boxShadow: k === 1 ? `0 0 22px ${tint(0.25)}` : "none" }, tbl);
      const sz = UI.fitSize(s, cw - gp * 2 - 20, valSz0, 13, UI.F.bold);
      UI.text(cell, s, { left: "0px", width: (cw - gp * 2) + "px", textAlign: "center", top: ((rowH - gp * 2) / 2 - sz * 0.62) + "px", fontSize: sz + "px",
        color: a > 0.55 ? "#111" : k == null ? T.ink2 : T.ink, fontVariantNumeric: "tabular-nums" });
      return cell;
    });
    return { hEl, cells };
  });
  /* legend: faint -> strong */
  const lg = UI.el({ left: (X + W - 420) + "px", top: (ty + tblH + 24) + "px", width: "420px", height: "28px" }, cam);
  UI.label(lg, "schwächer", 0, 2, { size: 16, color: T.ink3 });
  const lw1 = UI.measure("SCHWÄCHER", 16, UI.F.bold, 0.14), lw2 = UI.measure("STÄRKER", 16, UI.F.bold, 0.14);
  UI.el({ left: (lw1 + 16) + "px", top: "8px", width: (420 - lw1 - lw2 - 32) + "px", height: "12px", borderRadius: "6px",
    background: `linear-gradient(90deg, ${tint(0.1)}, ${tint(1)})` }, lg);
  UI.label(lg, "stärker", 420 - lw2, 2, { size: 16, color: T.ink3 });

  /* choreography */
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  FT(cam, { scale: 1 }, { scale: 1.03, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  UI.enter(tl, tbl, t.inAt + 0.1, "rise", { d: 0.7, dy: 24 });
  nameEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.3 + i * 0.06, "slide", { d: 0.55, dx: -24 }));
  const first = Math.max(t.imp, t.inAt + 0.45 + nR * 0.06);
  const hasBeats = (S.beats || []).length > 0;
  const bt = UI.beats(nV, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.35 * (nV - 1)));
  colEls.forEach((C, c) => {
    UI.enter(tl, C.hEl, bt[c], "mask", { d: 0.5 });
    C.cells.forEach((cell, i) => UI.enter(tl, cell, bt[c] + 0.05 + i * 0.05, "scale", { d: 0.5, from: 0.92 }));
  });
  UI.enter(tl, lg, bt[nV - 1] + 0.3, "rise", { d: 0.45, dy: 8 });
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
