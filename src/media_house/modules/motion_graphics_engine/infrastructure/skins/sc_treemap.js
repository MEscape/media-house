/* sc_treemap: shares of a whole as nested rectangles (squarified). Spec:
   {title?, unit?, items: [{label, value, current?}], beats?}
   Tiles are sized by value, largest first; each carries its label, value and share when it has
   the room (small tiles drop the text, never overflow).  The current tile is lit in the accent,
   the others are calm greys by size.  Tiles settle in on their beats (largest first). */
SKINS.sc_treemap = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const its = (S.items || []).filter((b) => b && has(b.label) && has(b.value) && UI.parse(b.value) && UI.parse(b.value).num > 0).slice(0, 12)
    .map((b) => ({ label: String(b.label), v: UI.parse(b.value), cur: !!b.current }));
  if (!its.length) return;
  const sum = its.reduce((a, b) => a + b.v.num, 0);
  const unit = has(S.unit) ? String(S.unit) : (its[0].v.suf || "");
  const W = 560, pad = 32, inner = W - pad * 2, boxH = 420;
  const top = has(S.title) ? 92 : 32, H = top + boxH + pad;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  const head = [];
  if (has(S.title)) {
    const unitTxt = unit ? unit.toUpperCase() : "", unitW = unitTxt ? UI.measure(unitTxt, 16, UI.F.bold, 0.14) : 0;
    const tTxt = String(S.title).toUpperCase(), tW = inner - (unitW ? unitW + 24 : 0);
    const tSize = UI.fitSize(tTxt, tW, 20, 13, UI.F.bold, 0.14);
    const title = UI.label(card, tTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: tW });
    Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
    head.push(title);
    if (unitTxt) head.push(UI.label(card, unitTxt, W - pad - unitW - 2, 35, { size: 16, color: T.ink3, w: unitW + 2, align: "right" }));
    head.push(UI.hairline(card, 0, 72, W, { color: T.line2 }));
  }

  /* squarified layout (Bruls et al.) in the box */
  const order = its.map((b, i) => i).sort((a, b) => its[b].v.num - its[a].v.num);
  const scale = (inner * boxH) / sum;
  const rects = [];
  let x = pad, y = top, w = inner, h = boxH, row = [];
  const worst = (r, len) => {
    const s = r.reduce((a, i) => a + its[i].v.num * scale, 0), mx = Math.max(...r.map((i) => its[i].v.num * scale)), mn = Math.min(...r.map((i) => its[i].v.num * scale));
    return Math.max((len * len * mx) / (s * s), (s * s) / (len * len * mn));
  };
  const lay = (r) => {
    const s = r.reduce((a, i) => a + its[i].v.num * scale, 0);
    if (w >= h) { const cw = s / h; let yy = y; r.forEach((i) => { const ch = its[i].v.num * scale / cw; rects[i] = [x, yy, cw, ch]; yy += ch; }); x += cw; w -= cw; }
    else { const rh = s / w; let xx = x; r.forEach((i) => { const rw = its[i].v.num * scale / rh; rects[i] = [xx, y, rw, rh]; xx += rw; }); y += rh; h -= rh; }
  };
  order.forEach((i) => {
    const len = Math.min(w, h);
    if (!row.length || worst(row.concat(i), len) <= worst(row, len)) row.push(i);
    else { lay(row); row = [i]; }
  });
  if (row.length) lay(row);

  const greys = ["rgba(255,255,255,.20)", "rgba(255,255,255,.15)", "rgba(255,255,255,.11)", "rgba(255,255,255,.08)"];
  const pct = (v) => { const p = 100 * v / sum; return (p < 10 && p % 1 ? UI.fmt(p, 1) : UI.fmt(Math.round(p), 0)) + " %"; };
  let gi = 0;
  const tiles = order.map((i) => {
    const b = its[i], [rx, ry, rw, rh] = rects[i], g2 = 3;
    const tw = rw - g2 * 2, th = rh - g2 * 2;
    const tile = UI.el({ left: (rx + g2) + "px", top: (ry + g2) + "px", width: Math.max(0, tw) + "px", height: Math.max(0, th) + "px", borderRadius: "8px",
      background: b.cur ? T.accent : greys[Math.min(gi++, greys.length - 1)], overflow: "hidden", transformOrigin: "50% 50%",
      boxShadow: b.cur ? "0 0 26px rgba(244,222,25,.25)" : "none" }, card);
    const ink = b.cur ? "#111" : T.ink, ink2 = b.cur ? "rgba(17,17,17,.72)" : T.ink2;
    const ip = Math.min(16, Math.max(8, Math.min(tw, th) * 0.12)), aw = tw - ip * 2;
    const vTxt = UI.fmt(b.v.num, b.v.dec, b.v.grouped) + (unit ? " " + unit : ""), pTxt = pct(b.v.num);
    if (aw >= 70 && th >= 76) {
      const ls = UI.fitSize(b.label, aw, Math.min(24, Math.round(th / 4)), 13, UI.F.bold);
      UI.text(tile, b.label, { left: ip + "px", top: ip + "px", width: aw + "px", fontSize: ls + "px", color: ink, overflow: "hidden", textOverflow: "ellipsis" });
      const ps = Math.max(14, Math.min(40, Math.round(Math.min(th / 3.2, aw / 4))));
      const pS = UI.fitSize(pTxt, aw, ps, 14, UI.F.bold);
      UI.text(tile, pTxt, { left: ip + "px", top: (th - ip - pS * 1.15 - (th >= 120 ? 22 : 0)) + "px", fontSize: pS + "px", color: ink, fontVariantNumeric: "tabular-nums" });
      if (th >= 120) UI.text(tile, vTxt, { left: ip + "px", top: (th - ip - 20) + "px", width: aw + "px", fontSize: UI.fitSize(vTxt, aw, 16, 12, UI.F.regular) + "px",
        fontFamily: UI.F.regular, color: ink2, fontVariantNumeric: "tabular-nums", overflow: "hidden", textOverflow: "ellipsis" });
    } else if (aw >= 44 && th >= 30) {
      const pS = UI.fitSize(pTxt, aw, 18, 11, UI.F.bold);
      UI.text(tile, pTxt, { left: ip + "px", top: ((th - pS * 1.15) / 2) + "px", fontSize: pS + "px", color: ink, fontVariantNumeric: "tabular-nums" });
    }
    return tile;
  });

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  head.forEach((h2, k) => UI.enter(tl, h2, t.inAt + 0.1 + k * 0.05, "rise", { d: 0.45, dy: 8 }));
  const n = tiles.length, hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.3, hasBeats ? 0 : t.imp - 0.25);
  const starts = UI.beats(n, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.09 * (n - 1)));
  tiles.forEach((tile, k) => UI.enter(tl, tile, starts[hasBeats ? order[k] : k], "scale", { d: 0.55, from: 0.9 }));   // beats follow the spec order
  UI.drift(tl, G, Math.max(...starts) + 0.5, t.exitAt);
  UI.leave(tl, card);
};
