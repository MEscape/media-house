/* sc_sparklines: tiny trend lines or histograms, one row per item. Spec:
   {title?, kind?: "line" | "bars", rows: [{label, series: [numbers], value?, unit?, current?}], beats?}
   Each row: label, headline value (`value`, else the last point of the series) and a word-sized
   chart of the series: "line" (default) a trend that draws left to right and ends in a dot,
   "bars" a histogram (distribution, events per minute) whose columns grow.  Every row is scaled
   to itself (shape, not size).  One row gets a larger chart.  Rows enter on their beats. */
SKINS.sc_sparklines = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const num = (x) => (typeof x === "number" ? x : UI.parse(x) ? UI.parse(x).num : NaN);
  const rows0 = (S.rows || []).filter((r) => r && has(r.label) && Array.isArray(r.series))
    .map((r) => ({ r, ser: r.series.map(num).filter((x) => isFinite(x)).slice(0, 60) })).filter((o) => o.ser.length >= 2).slice(0, 6);
  if (!rows0.length) return;
  const bars = String(S.kind || "").toLowerCase() === "bars";
  const n = rows0.length, W = 560, pad = 32, inner = W - pad * 2;
  const sh = n === 1 ? 190 : n <= 3 ? 70 : 52, rowH = 56 + sh + 24;
  const top = has(S.title) ? 92 : 32, H = top + n * rowH - 8 + 16;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  const head = [];
  if (has(S.title)) {
    const tTxt = String(S.title).toUpperCase(), tSize = UI.fitSize(tTxt, inner, 20, 13, UI.F.bold, 0.14);
    const title = UI.label(card, tTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: inner });
    Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
    head.push(title, UI.hairline(card, 0, 72, W, { color: T.line2 }));
  }
  const items = rows0.map(({ r, ser }, i) => {
    const cur = !!r.current, col = cur ? T.accent : "rgba(255,255,255,.78)";
    const y = top + i * rowH;
    const g = UI.el({ left: "0px", top: y + "px", width: W + "px", height: rowH + "px" }, card);
    if (i) UI.hairline(g, pad, -12, inner, { color: T.line2 });
    const last = ser[ser.length - 1], dec = Number.isInteger(last) ? 0 : 1;
    const vTxt = has(r.value) ? String(r.value) : UI.fmt(last, dec, Math.abs(last) >= 10000);
    const uTxt = has(r.unit) ? String(r.unit) : "";
    const vs = n === 1 ? 34 : 24, us = 16;
    const vW = UI.measure(vTxt, vs, UI.F.bold) * 1.08, uW = uTxt ? UI.measure(uTxt, us, UI.F.bold) + 8 : 0;
    const vx = W - pad - vW - uW;
    UI.text(g, vTxt, { left: (vx - 8) + "px", width: (vW + 8) + "px", textAlign: "right", top: (n === 1 ? -6 : 0) + "px", fontSize: vs + "px", color: cur ? T.accent : T.ink, fontVariantNumeric: "tabular-nums" });
    if (uTxt) UI.text(g, uTxt, { left: (W - pad - uW + 8) + "px", top: (n === 1 ? 10 : 6) + "px", fontSize: us + "px", color: T.ink3 });
    const lw = vx - pad - 16, ls = 20;   // one size for every row; long labels end in an ellipsis
    UI.text(g, String(r.label), { left: pad + "px", top: (12 - ls * 0.6 + 6) + "px", width: lw + "px", fontSize: ls + "px", overflow: "hidden", textOverflow: "ellipsis",
      fontFamily: cur ? UI.F.bold : UI.F.regular, color: cur ? T.ink : T.ink2 });
    const cy = 56, mn = Math.min(...ser, bars ? 0 : Infinity), mx = Math.max(...ser), k = ser.length;
    const Yv = (v) => cy + sh - sh * (v - mn) / ((mx - mn) || 1);
    const act = [];
    if (bars) {
      const slot = inner / k, bw = Math.max(2, slot - Math.min(6, slot * 0.25));
      UI.hairline(g, pad, cy + sh, inner, { color: T.line });
      ser.forEach((v, j) => {
        const h = Math.max(v > 0 ? 2 : 0, sh * (v - mn) / ((mx - mn) || 1));
        act.push(UI.el({ left: (pad + j * slot + (slot - bw) / 2) + "px", top: (cy + sh - h) + "px", width: bw + "px", height: h + "px", borderRadius: "2px 2px 0 0",
          background: cur ? T.accent : "rgba(255,255,255,.55)", transformOrigin: "50% 100%" }, g));
      });
    } else {
      const sv = K.svgBox(W, sh + 20, g, { left: "0px", top: (cy - 10) + "px" });
      const xy = ser.map((v, j) => [pad + inner * j / (k - 1), Yv(v) - cy + 10]);
      const d = xy.map((q, j) => (j ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1)).join(" ");
      UI.hairline(g, pad, Math.round(cy + sh * 0.5), inner, { color: "rgba(255,255,255,.06)" });
      const len = xy.slice(1).reduce((a, q, j) => a + Math.hypot(q[0] - xy[j][0], q[1] - xy[j][1]), 0);
      const p = K.svg("path", { d, fill: "none", stroke: col, "stroke-width": n === 1 ? 3.5 : 2.5, "stroke-linecap": "round", "stroke-linejoin": "round",
        "stroke-dasharray": `${len} ${len}`, "stroke-dashoffset": len }, sv.svg);
      if (cur) p.style.filter = "drop-shadow(0 0 6px rgba(244,222,25,.4))";
      const end = xy[k - 1];
      const dot = K.svg("circle", { cx: end[0], cy: end[1], r: n === 1 ? 6 : 4.5, fill: col, opacity: 0 }, sv.svg);
      act.push({ p, len, dot });
    }
    return { g, act };
  });

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  head.forEach((h2, k) => UI.enter(tl, h2, t.inAt + 0.1 + k * 0.05, "rise", { d: 0.45, dy: 8 }));
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.3, hasBeats ? 0 : t.imp - 0.25);
  const starts = UI.beats(n, first, hasBeats ? t.exitAt - 1.0 : Math.min(t.exitAt - 1.0, first + 0.16 * (n - 1)));
  items.forEach((it, i) => {
    const at = starts[i];
    UI.enter(tl, it.g, at, "rise", { d: 0.45, dy: 8 });
    if (bars) {
      it.act.forEach((b, j) => {
        tl.set(b, { scaleY: 0 }, 0);
        tl.fromTo(b, { scaleY: 0 }, { scaleY: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, at + 0.1 + j * Math.min(0.03, 0.7 / it.act.length));
      });
    } else {
      const a = it.act[0];
      tl.fromTo(a.p, { attr: { "stroke-dashoffset": a.len } }, { attr: { "stroke-dashoffset": 0 }, duration: 0.8, ease: "power2.inOut", immediateRender: false }, at + 0.1);
      tl.fromTo(a.dot, { attr: { opacity: 0 } }, { attr: { opacity: 1 }, duration: 0.2, immediateRender: false }, at + 0.85);
    }
  });
  UI.drift(tl, G, starts[n - 1] + 0.6, t.exitAt);
  UI.leave(tl, card);
};
