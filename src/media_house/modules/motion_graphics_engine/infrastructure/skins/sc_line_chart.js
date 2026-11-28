/* sc_line_chart: one series over time, the line drawing across a grid while a glowing value tag
   rides its end. Spec:
   {title, unit?, points: [{label, value}], callout?, approx?, note?, beats?}
   points are in time order (label = the time: "2022", "Jan", "Tag 3").  The line reaches point i
   at beats[i] (else an even draw after the entrance); the tag shows the running value and parks
   on the last point with `callout` (a short word, e.g. "heute") above it. */
SKINS.sc_line_chart = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const pts = (S.points || []).filter((p) => p && has(p.value) && UI.parse(p.value)).slice(0, 24)
    .map((p) => ({ label: has(p.label) ? String(p.label) : "", v: UI.parse(p.value) }));
  if (pts.length < 2) return;
  const n = pts.length, approx = S.approx ? "≈ " : "";
  const unit = has(S.unit) ? String(S.unit) : (pts[0].v.suf || "");
  const money = unit === "€" || unit === "EUR";
  const dec = money ? 2 : Math.max(...pts.map((p) => p.v.dec)), grouped = pts.some((p) => p.v.grouped);
  const show = (v) => approx + UI.fmt(v, dec, grouped) + (unit ? " " + unit : "");
  const W = 560, pad = 32, inner = W - pad * 2;
  /* nice y range around the data (not from zero: a trend, not a size) */
  const lo0 = Math.min(...pts.map((p) => p.v.num)), hi0 = Math.max(...pts.map((p) => p.v.num));
  const span = (hi0 - lo0) || Math.abs(hi0) || 1;
  const raw = span / 3, mag = Math.pow(10, Math.floor(Math.log10(raw))), nr = raw / mag;
  const step = (nr <= 1 ? 1 : nr <= 2 ? 2 : nr <= 2.5 ? 2.5 : nr <= 5 ? 5 : 10) * mag;
  let lo = Math.floor((lo0 - span * 0.12) / step) * step; if (lo0 >= 0 && lo < 0) lo = 0;
  const hi = Math.ceil((hi0 + span * 0.12) / step) * step;
  const stepDec = Number.isInteger(step) ? 0 : (String(step).split(".")[1] || "").length;
  const ticks = []; for (let v = lo; v <= hi + 1e-9; v += step) ticks.push(v);
  const foot = (S.approx ? "≈ Näherung" : "") + (S.approx && has(S.note) ? "  ·  " : "") + (has(S.note) ? String(S.note) : "");

  const top = 84, tagRoom = 56, chartH = 280, base = top + tagRoom + chartH, H = base + 46 + (foot ? 36 : 0) + 8;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  const unitTxt = unit ? unit.toUpperCase() : "", unitW = unitTxt ? UI.measure(unitTxt, 16, UI.F.bold, 0.14) : 0;
  const tTxt = String(S.title || "").toUpperCase(), tW = inner - (unitW ? unitW + 24 : 0);
  const tSize = UI.fitSize(tTxt, tW, 20, 13, UI.F.bold, 0.14);
  const title = UI.label(card, tTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: tW });
  Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
  const unitEl = unitTxt ? UI.label(card, unitTxt, W - pad - unitW - 2, 35, { size: 16, color: T.ink3, w: unitW + 2, align: "right" }) : null;
  const divider = UI.hairline(card, 0, 72, W, { color: T.line2 });

  /* plot area: tick labels on the left inside the card */
  const tickW = Math.max(...ticks.map((v) => UI.measure(UI.fmt(v, stepDec, true), 14, UI.F.regular))) + 12;
  const x0 = pad + tickW, x1 = W - pad - 12, pw = x1 - x0;
  const X = (i) => x0 + pw * (n === 1 ? 0.5 : i / (n - 1));
  const Y = (v) => base - chartH * (v - lo) / ((hi - lo) || 1);
  const grid = ticks.map((v) => {
    const y = Math.round(Y(v));
    const line = UI.hairline(card, x0, y, pw, { color: v === lo ? T.line : T.line2 });
    const l = UI.text(card, UI.fmt(v, stepDec, true), { left: pad + "px", width: (tickW - 12) + "px", textAlign: "right", top: (y - 10) + "px", fontSize: "14px",
      fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" });
    return [line, l];
  });
  /* x labels: as many as fit without touching (first and last always) */
  const xl = [], lw = (s) => UI.measure(s, 15, UI.F.regular);
  const every = Math.max(1, Math.ceil(n / Math.max(1, Math.floor(pw / (Math.max(...pts.map((p) => lw(p.label))) + 18)))));
  pts.forEach((p, i) => {
    if (!p.label || (i % every && i !== n - 1) || (i !== n - 1 && n - 1 - i < every && i)) return;
    const w = lw(p.label), x = Math.min(Math.max(X(i) - w / 2, x0 - 6), W - pad - w);
    xl.push([i, UI.text(card, p.label, { left: x + "px", top: (base + 12) + "px", fontSize: "15px", fontFamily: UI.F.regular, color: T.ink3 })]);
  });

  /* line + area (svg over the whole card) */
  const sv = K.svgBox(W, H, card, { left: "0px", top: "0px" });
  const xy = pts.map((p, i) => [X(i), Y(p.v.num)]);
  const seg = xy.slice(1).map((q, i) => Math.hypot(q[0] - xy[i][0], q[1] - xy[i][1]));
  const cum = [0]; seg.forEach((s) => cum.push(cum[cum.length - 1] + s));
  const total = cum[n - 1];
  const dPath = xy.map((q, i) => (i ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1)).join(" ");
  const defs = K.svg("defs", {}, sv.svg);
  const gr = K.svg("linearGradient", { id: "lcfill", x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
  K.svg("stop", { offset: "0", "stop-color": T.accent, "stop-opacity": 0.18 }, gr);
  K.svg("stop", { offset: "1", "stop-color": T.accent, "stop-opacity": 0 }, gr);
  const clip = K.svg("clipPath", { id: "lcclip" }, defs);
  const clipR = K.svg("rect", { x: 0, y: 0, width: x0, height: H }, clip);
  K.svg("path", { d: dPath + ` L${x1} ${base} L${x0} ${base} Z`, fill: "url(#lcfill)", "clip-path": "url(#lcclip)" }, sv.svg);
  const line = K.svg("path", { d: dPath, fill: "none", stroke: T.accent, "stroke-width": 4, "stroke-linecap": "round", "stroke-linejoin": "round",
    "stroke-dasharray": `${total} ${total}`, "stroke-dashoffset": total }, sv.svg);
  line.style.filter = "drop-shadow(0 0 8px rgba(244,222,25,.45))";
  const dots = xy.map((q, i) => K.svg("circle", { cx: q[0], cy: q[1], r: i === n - 1 ? 7 : 4.5, fill: i === n - 1 ? T.accent : "#121317",
    stroke: T.accent, "stroke-width": 2.5, opacity: 0 }, sv.svg));

  /* riding tag */
  const tagTxtMax = show(Math.max(Math.abs(lo0), Math.abs(hi0)) * (lo0 < 0 ? -1 : 1));
  const tagSz = UI.fitSize(tagTxtMax, 220, 26, 16, UI.F.bold), tagH = Math.round(tagSz * 1.6);
  const tagW = Math.ceil(Math.max(UI.measure(tagTxtMax, tagSz, UI.F.bold), UI.measure(show(hi0), tagSz, UI.F.bold)) * 1.08) + 28;   // tabular figures run wider than the canvas measure
  const tag = UI.el({ left: "0px", top: "0px", width: tagW + "px", height: tagH + "px", borderRadius: (tagH / 2) + "px", background: T.accent,
    boxShadow: "0 0 24px rgba(244,222,25,.35), 0 8px 18px rgba(0,0,0,.35)" }, card);
  const tagTxt = UI.text(tag, show(pts[0].v.num), { left: "0px", top: "0px", width: tagW + "px", height: tagH + "px", lineHeight: tagH + "px", textAlign: "center",
    fontSize: tagSz + "px", color: "#111", fontVariantNumeric: "tabular-nums" });
  const call = has(S.callout) ? UI.label(card, S.callout, 0, 0, { size: 15, color: T.accent }) : null;
  const callW = call ? UI.measure(String(S.callout).toUpperCase(), 15, UI.F.bold, 0.14) : 0;
  const place = (k) => {                            // k in point units (0..n-1)
    const i = Math.min(n - 2, Math.floor(k)), f = k - i;
    const x = xy[i][0] + (xy[i + 1][0] - xy[i][0]) * f, y = xy[i][1] + (xy[i + 1][1] - xy[i][1]) * f;
    const v = pts[i].v.num + (pts[i + 1].v.num - pts[i].v.num) * f;
    line.setAttribute("stroke-dashoffset", String(total - (cum[i] + seg[i] * f)));
    clipR.setAttribute("width", String(Math.max(0, x)));
    const tx = Math.min(Math.max(x - tagW / 2, pad - 8), W - pad + 8 - tagW);
    /* the tag sits on the side the line is not coming from: below a falling line, above a rising one */
    const above = y - tagH - 16, below = y + 16, falling = xy[i + 1][1] > xy[i][1];
    const ty = falling ? (below + tagH <= base - 6 ? below : above) : (above >= top + 8 ? above : below);
    tag.style.left = tx + "px"; tag.style.top = ty + "px";
    tagTxt.textContent = show(v);
    if (call) { call.style.left = Math.max(pad, tx - 12 - callW) + "px"; call.style.top = (ty + (tagH - 17) / 2) + "px"; }
    dots.forEach((d, j) => d.setAttribute("opacity", j <= k + 1e-6 ? 1 : 0));
  };
  place(0);

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  UI.enter(tl, title, t.inAt + 0.1, "mask", { d: 0.5 });
  if (unitEl) UI.enter(tl, unitEl, t.inAt + 0.18, "rise", { d: 0.45, dy: 8 });
  tl.set(divider, { scaleX: 0 }, 0);
  tl.fromTo(divider, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.12);
  grid.forEach(([l, lab], k) => {
    tl.set(l, { scaleX: 0 }, 0);
    tl.fromTo(l, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.15 + k * 0.05);
    UI.enter(tl, lab, t.inAt + 0.2 + k * 0.05, "rise", { d: 0.4, dy: 6 });
  });
  xl.forEach(([, e], k) => UI.enter(tl, e, t.inAt + 0.25 + k * 0.03, "rise", { d: 0.4, dy: 6 }));
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.4, hasBeats ? 0 : t.imp - 0.2);
  const bt = UI.beats(n, first, hasBeats ? t.exitAt - 0.6 : Math.min(t.exitAt - 0.6, first + Math.min(2.4, 0.3 * (n - 1))));
  const st = { k: 0 };
  UI.enter(tl, tag, bt[0] - 0.15, "scale", { d: 0.4, from: 0.9 });
  if (call) UI.enter(tl, call, bt[n - 1] + 0.1, "rise", { d: 0.4, dy: 6 });
  for (let i = 0; i < n - 1; i++) {
    tl.fromTo(st, { k: i }, { k: i + 1, duration: Math.max(0.12, bt[i + 1] - bt[i]), ease: hasBeats ? "power2.inOut" : "none", immediateRender: false,
      onUpdate: () => place(st.k) }, bt[i]);
  }
  UI.drift(tl, G, bt[n - 1] + 0.4, t.exitAt);
  UI.leave(tl, card);
};
