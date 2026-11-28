/* sc_slope_chart: two values per item joined by a line (before -> after, A -> B). Spec:
   {title?, unit?, left_label, right_label, items: [{label, from, to, current?}], approx?, beats?}
   Two vertical axes share one scale; each item's line draws from its left value to its right
   value on its beat and the right value counts up.  Labels sit left with the first value and are
   spread so they never collide; the current item is lit in the accent. */
SKINS.sc_slope_chart = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const its = (S.items || []).filter((b) => b && has(b.label) && has(b.from) && has(b.to) && UI.parse(b.from) && UI.parse(b.to)).slice(0, 8)
    .map((b) => ({ label: String(b.label), a: UI.parse(b.from), b: UI.parse(b.to), cur: !!b.current }));
  if (!its.length) return;
  const n = its.length, approx = S.approx ? "≈ " : "";
  const unit = has(S.unit) ? String(S.unit) : (its[0].a.suf || "");
  const W = 560, pad = 32, inner = W - pad * 2;
  const all = its.flatMap((b) => [b.a.num, b.b.num]);
  const lo = Math.min(...all), hi = Math.max(...all);
  const fs = n <= 5 ? 20 : 17, gap = Math.round(fs * 1.45);
  const top = has(S.title) ? 92 : 40, colHead = 44, chartH = Math.max(300, n * gap + 40), y0 = top + colHead + 16;
  const H = y0 + chartH + 28;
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
  /* geometry */
  const vs = (p) => approx + UI.fmt(p.num, p.dec, p.grouped);
  const aW = Math.max(...its.map((b) => UI.measure(vs(b.a), fs, UI.F.bold))) + 10;
  const bW = Math.max(...its.map((b) => UI.measure(vs(b.b), fs, UI.F.bold))) + 10;
  const xR = W - pad - bW - 14, xL = Math.max(pad + 150 + aW + 14, Math.min(pad + 250 + aW + 14, xR - 150));
  const Y = (v) => y0 + chartH * (1 - (v - lo) / ((hi - lo) || 1)) * 0.9 + chartH * 0.05;
  /* spread label positions (left column by `from`, right column by `to`) so rows never touch */
  const spread = (ys) => {
    const idx = ys.map((y, i) => i).sort((p, q) => ys[p] - ys[q]), out = ys.slice();
    for (let k = 1; k < idx.length; k++) out[idx[k]] = Math.max(out[idx[k]], out[idx[k - 1]] + gap);
    const over = out[idx[idx.length - 1]] - (y0 + chartH);
    if (over > 0) idx.forEach((i) => { out[i] -= over; });
    for (let k = idx.length - 2; k >= 0; k--) out[idx[k]] = Math.min(out[idx[k]], out[idx[k + 1]] - gap);
    return out;
  };
  const ly = spread(its.map((b) => Y(b.a.num))), ry = spread(its.map((b) => Y(b.b.num)));
  /* column heads + axes */
  /* column heads: the first right-aligned over the left values, the second right-aligned to the
     edge over the right values; each up to two lines in its own half so they never meet */
  const mid = (xL + xR) / 2;
  const hs = (s, x0, x1) => {
    const tx = String(s || "").toUpperCase(), bw = x1 - x0, words = tx.split(/\s+/).filter(Boolean);
    let size = 16, lines = [tx];
    const lay = () => { lines = [""]; words.forEach((w) => { const k = lines.length - 1, nx = lines[k] ? lines[k] + " " + w : w;
      if (!lines[k] || UI.measure(nx, size, UI.F.bold, 0.14) <= bw) lines[k] = nx; else lines.push(w); }); };
    lay();
    while (size > 11 && (lines.length > 2 || lines.some((l) => UI.measure(l, size, UI.F.bold, 0.14) > bw))) { size -= 1; lay(); }
    if (lines.length > 2) lines = [lines[0], lines.slice(1).join(" ")];
    const g = UI.el({ left: x0 + "px", top: (top + 34 - lines.length * size * 1.3) + "px", width: bw + "px", height: (lines.length * size * 1.3) + "px", overflow: "hidden" }, card);
    lines.forEach((l, k) => UI.text(g, l, { left: "0px", width: bw + "px", textAlign: "right", top: (k * size * 1.3) + "px", fontSize: size + "px",
      letterSpacing: "0.14em", color: T.ink2, overflow: "hidden", textOverflow: "ellipsis" }));
    return g;
  };
  const hL = hs(S.left_label, pad, xL + 8), hR = hs(S.right_label, mid + 16, W - pad);
  const axL = UI.el({ left: xL + "px", top: y0 + "px", width: "1px", height: chartH + "px", background: T.line, transformOrigin: "50% 0" }, card);
  const axR = UI.el({ left: xR + "px", top: y0 + "px", width: "1px", height: chartH + "px", background: T.line, transformOrigin: "50% 0" }, card);
  const sv = K.svgBox(W, H, card, { left: "0px", top: "0px" });
  const rows = its.map((b, i) => {
    const ya = Y(b.a.num), yb = Y(b.b.num), col = b.cur ? T.accent : "rgba(255,255,255,.5)";
    const len = Math.hypot(xR - xL, yb - ya);
    const line = K.svg("line", { x1: xL, y1: ya, x2: xR, y2: yb, stroke: col, "stroke-width": b.cur ? 4 : 2.5, "stroke-linecap": "round",
      "stroke-dasharray": `${len} ${len}`, "stroke-dashoffset": len }, sv.svg);
    if (b.cur) line.style.filter = "drop-shadow(0 0 8px rgba(244,222,25,.4))";
    const dA = K.svg("circle", { cx: xL, cy: ya, r: b.cur ? 7 : 5.5, fill: col, opacity: 0 }, sv.svg);
    const dB = K.svg("circle", { cx: xR, cy: yb, r: b.cur ? 7 : 5.5, fill: col, opacity: 0 }, sv.svg);
    const left = UI.el({ left: "0px", top: (ly[i] - fs * 0.62) + "px", width: (xL - 12) + "px", height: (fs * 1.3) + "px" }, card);
    const lw = xL - 14 - aW - pad - 8, lsz = fs;   // one size for every row; long names end in an ellipsis
    UI.text(left, b.label, { left: pad + "px", width: lw + "px", top: ((fs - lsz) * 0.6) + "px", fontSize: lsz + "px", overflow: "hidden", textOverflow: "ellipsis",
      fontFamily: b.cur ? UI.F.bold : UI.F.regular, color: b.cur ? T.ink : T.ink2 });
    UI.text(left, vs(b.a), { left: (xL - 14 - aW) + "px", width: aW + "px", textAlign: "right", top: "0px", fontSize: fs + "px", color: b.cur ? T.accent : T.ink2,
      fontVariantNumeric: "tabular-nums" });
    const right = UI.text(card, vs(b.b), { left: (xR + 14) + "px", top: (ry[i] - fs * 0.62) + "px", fontSize: fs + "px", color: b.cur ? T.accent : T.ink,
      fontVariantNumeric: "tabular-nums" });
    return { line, dA, dB, left, right, len, b };
  });
  /* draw the current line on top */
  rows.filter((r) => r.b.cur).forEach((r) => { sv.svg.appendChild(r.line); sv.svg.appendChild(r.dA); sv.svg.appendChild(r.dB); });

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  head.forEach((h, k) => UI.enter(tl, h, t.inAt + 0.1 + k * 0.05, "rise", { d: 0.45, dy: 8 }));
  [hL, hR].forEach((h, k) => UI.enter(tl, h, t.inAt + 0.2 + k * 0.1, "mask", { d: 0.5 }));
  [axL, axR].forEach((a, k) => {
    tl.set(a, { scaleY: 0 }, 0);
    tl.fromTo(a, { scaleY: 0 }, { scaleY: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.2 + k * 0.1);
  });
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.4, hasBeats ? 0 : t.imp - 0.2);
  const starts = UI.beats(n, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.14 * (n - 1)));
  rows.forEach((r, i) => {
    const at = starts[i];
    UI.enter(tl, r.left, at, "rise", { d: 0.45, dy: 8 });
    tl.fromTo(r.dA, { attr: { opacity: 0 } }, { attr: { opacity: 1 }, duration: 0.2, immediateRender: false }, at);
    tl.fromTo(r.line, { attr: { "stroke-dashoffset": r.len } }, { attr: { "stroke-dashoffset": 0 }, duration: 0.7, ease: "power3.inOut", immediateRender: false }, at + 0.1);
    tl.fromTo(r.dB, { attr: { opacity: 0 } }, { attr: { opacity: 1 }, duration: 0.2, immediateRender: false }, at + 0.65);
    UI.enter(tl, r.right, at + 0.6, "rise", { d: 0.45, dy: 6 });
    UI.roll(tl, r.right, r.b.a.num, r.b.b.num, at + 0.1, 0.8, { dec: Math.max(r.b.a.dec, r.b.b.dec), grouped: r.b.b.grouped, pre: approx });
  });
  UI.drift(tl, G, starts[n - 1] + 0.6, t.exitAt);
  UI.leave(tl, card);
};
