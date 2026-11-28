/* sc_sankey: quantities flowing from sources to parts, band widths = amounts, full screen. Spec:
   {flows: [{from, to, value}], unit?, current?: <node label>, title?, eyebrow?, beats?}
   Nodes are the labels named in the flows; their column is their depth (a budget -> categories
   -> products works as well as one source split into parts).  Each node is a slim bar as tall as
   its amount; bands join them with their width.  Columns reveal left to right on the beats, the
   bands sweep across.  Flows touching `current` are lit in the accent. */
SKINS.sc_sankey = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const flows = (S.flows || []).filter((f) => f && has(f.from) && has(f.to) && String(f.from) !== String(f.to) && has(f.value) && UI.parse(f.value) && UI.parse(f.value).num > 0)
    .slice(0, 24).map((f) => ({ a: String(f.from), b: String(f.to), v: UI.parse(f.value) }));
  if (!flows.length) return;
  const unit = has(S.unit) ? String(S.unit) : (flows[0].v.suf || "");
  const dec = Math.max(...flows.map((f) => f.v.dec)), money = unit === "€" || unit === "EUR";
  const show = (v) => UI.fmt(v, money && dec ? 2 : dec, v >= 10000) + (unit ? " " + unit : "");
  /* nodes, depth (longest path from a source; cycles cut), values */
  const names = []; flows.forEach((f) => { [f.a, f.b].forEach((x) => { if (!names.includes(x)) names.push(x); }); });
  const depth = {}; names.forEach((x) => { depth[x] = 0; });
  for (let k = 0; k < names.length; k++) flows.forEach((f) => { if (depth[f.b] < depth[f.a] + 1 && depth[f.a] + 1 < names.length) depth[f.b] = depth[f.a] + 1; });
  const nCol = Math.min(5, Math.max(...names.map((x) => depth[x])) + 1);
  names.forEach((x) => { depth[x] = Math.min(depth[x], nCol - 1); });
  const vin = {}, vout = {};
  names.forEach((x) => { vin[x] = 0; vout[x] = 0; });
  flows.forEach((f) => { vout[f.a] += f.v.num; vin[f.b] += f.v.num; });
  const val = (x) => Math.max(vin[x], vout[x]);
  const cols = Array.from({ length: nCol }, (_, c) => names.filter((x) => depth[x] === c));
  const cur = has(S.current) ? String(S.current) : "";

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
    y += 24;
  }
  const top = Math.max(y + 16, 110), bottom = 1080 - 90, availH = bottom - top;
  const nodeGap = 28, bw = 18;
  const k = Math.min(...cols.map((c) => (Math.min(availH, 540 + nodeGap * (c.length - 1)) - nodeGap * (c.length - 1)) / (c.reduce((a, x) => a + val(x), 0) || 1)));   // calm mass: bands never fill the frame
  const LW = 300, RW = 300;
  const xL = X + LW, xR = X + W - RW - bw;
  const colX = (c) => (nCol === 1 ? xL : xL + (xR - xL) * c / (nCol - 1));
  const pos = {};
  cols.forEach((c, ci) => {
    const h = c.reduce((a, x) => a + val(x), 0) * k + nodeGap * (c.length - 1);
    let yy = top + (availH - h) / 2;
    c.forEach((x) => { pos[x] = { x: colX(ci), y: yy, h: Math.max(3, val(x) * k), oy: 0, iy: 0 }; yy += val(x) * k + nodeGap; });
  });
  /* bands: per gap a layer so each column's bands sweep in together */
  const layers = Array.from({ length: Math.max(1, nCol - 1) }, (_, li) => {
    const box = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px" }, cam);
    return { box, sv: K.svgBox(1920, 1080, box, { left: "0px", top: "0px" }).svg, li };
  });
  const sorted = flows.slice().sort((p, q) => (pos[p.a].y - pos[q.a].y) || (pos[p.b].y - pos[q.b].y));
  const bandEls = [];
  sorted.forEach((f) => {
    const A = pos[f.a], B = pos[f.b], h = f.v.num * k;
    const ya = A.y + A.oy, yb = B.y + B.iy; A.oy += h; B.iy += h;
    const xa = A.x + bw, xb = B.x, mx = (xa + xb) / 2;
    const d = `M${xa} ${ya} C${mx} ${ya} ${mx} ${yb} ${xb} ${yb} L${xb} ${yb + h} C${mx} ${yb + h} ${mx} ${ya + h} ${xa} ${ya + h} Z`;
    const lit = cur && (f.a === cur || f.b === cur);
    const L = layers[Math.min(layers.length - 1, Math.max(0, depth[f.a]))];
    bandEls.push({ el: K.svg("path", { d, fill: lit ? T.accent : "#FFFFFF", "fill-opacity": lit ? 0.5 : 0.12 }, L.sv), lit });
  });
  bandEls.filter((b) => b.lit).forEach((b) => b.el.parentNode.appendChild(b.el));   // lit bands on top
  /* nodes + labels */
  const nodeEls = names.map((x) => {
    const p = pos[x], ci = depth[x], lit = x === cur, last = ci === nCol - 1 && nCol > 1;
    const bar = UI.el({ left: p.x + "px", top: p.y + "px", width: bw + "px", height: p.h + "px", borderRadius: "4px",
      background: lit ? T.accent : "rgba(255,255,255,.88)", transformOrigin: "50% 0" }, cam);
    const vt = show(val(x)), lw = ci === 0 || last ? LW - 32 : 240;
    const ls = 24, vs = 17;   // one size for every node; long names end in an ellipsis
    const bh = ls * 1.2 + vs * 1.25, cy = p.y + p.h / 2;
    const left = ci === 0 && nCol > 1;
    const g = UI.el({ left: (left ? p.x - 20 - lw : p.x + bw + 18) + "px", top: (cy - bh / 2) + "px", width: lw + "px", height: bh + "px" }, cam);
    UI.text(g, x, { left: "0px", top: "0px", width: lw + "px", textAlign: left ? "right" : "left", fontSize: ls + "px", color: lit ? T.accent : T.ink,
      overflow: "hidden", textOverflow: "ellipsis", textShadow: "0 2px 10px rgba(0,0,0,.6)" });
    UI.text(g, vt, { left: "0px", top: (ls * 1.2) + "px", width: lw + "px", textAlign: left ? "right" : "left", fontSize: vs + "px", fontFamily: UI.F.regular,
      color: T.ink2, fontVariantNumeric: "tabular-nums", textShadow: "0 2px 10px rgba(0,0,0,.6)" });
    return { bar, g, ci };
  });

  /* choreography */
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  FT(cam, { scale: 1 }, { scale: 1.03, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.imp - 0.2, t.inAt + 0.3);
  const bt = UI.beats(nCol, first, hasBeats ? t.exitAt - 0.9 : Math.min(t.exitAt - 0.9, first + 0.6 * (nCol - 1)));
  nodeEls.forEach((nd) => {
    FT(nd.bar, { scaleY: 0 }, { scaleY: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, bt[nd.ci]);
    UI.enter(tl, nd.g, bt[nd.ci] + 0.15, "rise", { d: 0.5, dy: 8 });
  });
  layers.forEach((L) => UI.enter(tl, L.box, bt[L.li] + 0.1, "mask", { d: Math.max(0.45, Math.min(0.9, (bt[L.li + 1] || bt[L.li] + 0.6) - bt[L.li])), ease: "power2.inOut" }));
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
