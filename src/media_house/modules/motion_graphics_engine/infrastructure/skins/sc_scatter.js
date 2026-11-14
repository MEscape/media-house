/* sc_scatter: a 2x2 map of two measures per item, full screen. Spec:
   {x: {label, unit}, y: {label, unit}, points: [{name, x, y, group?}],
    groups?: {"<key>": "<label>" | {label}}, quadrants?: [tl, tr, bl, br], title?, eyebrow?, beats?}
   Axes draw with nice ticks, the mean cross splits the map into quadrants, points land one by one
   on the beats (guide lines drop to both axes), labels avoid each other, and finally each group is
   wrapped in a soft tinted hull with its name.  One accent: the first group; others cool neutrals. */
SKINS.sc_scatter = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };   // from-state holds until the tween starts
  const num = (v) => { const p = UI.parse(v); return p ? p.num : NaN; };
  const pts = (S.points || []).map((p) => p && { name: String(p.name == null ? "" : p.name), x: num(p.x), y: num(p.y), group: p.group == null ? "" : String(p.group) })
    .filter((p) => p && isFinite(p.x) && isFinite(p.y)).slice(0, 12);
  const ax = S.x || {}, ay = S.y || {};
  const decOf = (arr) => Math.min(2, Math.max(0, ...arr.map((v) => (Number.isInteger(v) ? 0 : (String(v).split(".")[1] || "").length))));
  const dx = decOf(pts.map((p) => p.x)), dy = decOf(pts.map((p) => p.y));

  /* groups: order from spec.groups, then first appearance */
  const gKeys = Object.keys(S.groups || {});
  pts.forEach((p) => { if (p.group && !gKeys.includes(p.group)) gKeys.push(p.group); });
  const gLabel = (k) => { const v = (S.groups || {})[k]; return v == null ? k : typeof v === "string" ? v : String(v.label || k); };
  const TINTS = [T.accent, "#9DB8FF", "#E4E7EE", "#B9A8F2", "#7FD1C4", "#F0B48A"];
  const tint = (k) => (gKeys.length ? TINTS[Math.max(0, gKeys.indexOf(k)) % TINTS.length] : T.accent);
  const hex2 = (c, a) => c + Math.round(a * 255).toString(16).padStart(2, "0");

  /* nice domain + ticks */
  const nice = (lo, hi) => {
    if (!(hi > lo)) { hi = lo + 1; lo = Math.max(0, lo - 1); }
    { const m = (hi - lo) * 0.08; lo = lo >= 0 ? Math.max(0, lo - m) : lo - m; hi += m; }   // points never sit on an axis
    if (lo >= 0 && lo < 0.45 * hi) lo = 0;
    const raw = (hi - lo) / 5, mag = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / mag;
    const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * mag;
    const a = Math.floor(lo / step) * step, b = Math.ceil(hi / step) * step;
    const ticks = []; for (let v = a; v <= b + step * 1e-6; v += step) ticks.push(+v.toFixed(6));
    return { a, b, step, ticks, dec: step < 1 ? (String(+step.toFixed(6)).split(".")[1] || "").length : 0 };
  };
  const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
  const DX = nice(Math.min(...xs), Math.max(...xs, 1e-9));
  const DY = nice(Math.min(...ys), Math.max(...ys, 1e-9));

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);

  /* header + legend */
  const X = 136, head = [];
  let y = 88;
  if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X, y, { size: 22, color: T.accent })); y += 40; }
  if (S.title) { const ts = UI.fitSize(String(S.title), 1100, 52, 30, UI.F.bold); head.push(UI.text(cam, S.title, { left: X + "px", top: y + "px", fontSize: ts + "px" })); y += ts * 1.2; }
  const legend = [];
  if (gKeys.length && S.legend === true) {
    let lx = 1920 - X; const ly = S.title || S.eyebrow ? 96 : 92;
    gKeys.slice().reverse().forEach((k) => {
      const s = gLabel(k).toUpperCase(), w = UI.measure(s, 18, UI.F.bold, 0.12);
      lx -= w; const g = UI.el({ left: (lx - 26) + "px", top: ly + "px", width: (w + 26) + "px", height: "28px" }, cam);
      UI.el({ left: "0px", top: "7px", width: "14px", height: "14px", borderRadius: "50%", background: tint(k) }, g);
      UI.text(g, s, { left: "26px", top: "2px", fontSize: "18px", letterSpacing: "0.12em", color: T.ink2 });
      legend.unshift(g); lx -= 26 + 36;
    });
  }

  /* plot rect */
  const PL = 290, PR = 1920 - 150, PT = Math.max(232, y + 72), PB = 1080 - 150;
  const PW = PR - PL, PH = PB - PT;
  const sx = (v) => PL + (v - DX.a) / (DX.b - DX.a) * PW, sy = (v) => PB - (v - DY.a) / (DY.b - DY.a) * PH;
  const grid = [], tickEls = [];
  DY.ticks.forEach((v, i) => {
    grid.push(UI.hairline(cam, PL, sy(v), PW, { color: i === 0 ? "rgba(255,255,255,.4)" : T.line2 }));
    tickEls.push(UI.text(cam, UI.fmt(v, DY.dec), { left: (PL - 116) + "px", width: "96px", textAlign: "right", top: (sy(v) - 14) + "px", fontSize: "22px",
      fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" }));
  });
  DX.ticks.forEach((v, i) => {
    const l = UI.el({ left: sx(v) + "px", top: PT + "px", width: "1px", height: PH + "px", background: i === 0 ? "rgba(255,255,255,.4)" : T.line2, transformOrigin: "50% 100%" }, cam);
    grid.push(l);
    tickEls.push(UI.text(cam, UI.fmt(v, DX.dec), { left: (sx(v) - 60) + "px", width: "120px", textAlign: "center", top: (PB + 14) + "px", fontSize: "22px",
      fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" }));
  });
  const axLab = (a) => String(a.label || "").toUpperCase() + (a.unit ? "  (" + a.unit + ")" : "");
  const xl = UI.text(cam, axLab(ax), { left: (PR - 900) + "px", width: "900px", textAlign: "right", top: (PB + 58) + "px", fontSize: UI.fitSize(axLab(ax), 900, 22, 14, UI.F.bold, 0.12) + "px",
    letterSpacing: "0.12em", color: T.ink2 });
  const yl = UI.text(cam, axLab(ay), { left: (PL - 116) + "px", top: (PT - 58) + "px", fontSize: UI.fitSize(axLab(ay), 1000, 22, 14, UI.F.bold, 0.12) + "px",
    letterSpacing: "0.12em", color: T.ink2 });
  const yArrow = UI.el({ left: (PL - 1) + "px", top: (PT - 20) + "px", width: "2px", height: "20px", background: "rgba(255,255,255,.4)" }, cam);

  /* mean cross = the 2x2 split */
  const mx = xs.reduce((a, b) => a + b, 0) / Math.max(1, xs.length), my = ys.reduce((a, b) => a + b, 0) / Math.max(1, ys.length);
  const dash = (css) => UI.el(Object.assign({ backgroundImage: "linear-gradient(90deg, rgba(255,255,255,.34) 50%, transparent 50%)", backgroundSize: "14px 2px" }, css), cam);
  const crossH = dash({ left: PL + "px", top: (sy(my) - 1) + "px", width: PW + "px", height: "2px", transformOrigin: "0 50%" });
  const crossV = UI.el({ left: (sx(mx) - 1) + "px", top: PT + "px", width: "2px", height: PH + "px", transformOrigin: "50% 100%",
    backgroundImage: "linear-gradient(180deg, rgba(255,255,255,.34) 50%, transparent 50%)", backgroundSize: "2px 14px" }, cam);
  const quads = [];
  (S.quadrants || []).slice(0, 4).forEach((q, i) => {
    if (!q) return;
    const right = i % 2 === 1, bottom = i >= 2, s = String(q).toUpperCase();
    quads.push(UI.text(cam, s, { left: (right ? PR - 520 - 16 : PL + 16) + "px", width: "520px", textAlign: right ? "right" : "left", top: (bottom ? PB - 40 : PT + 14) + "px",
      fontSize: UI.fitSize(s, 520, 18, 12, UI.F.bold, 0.12) + "px", letterSpacing: "0.12em", color: T.ink4 }));
  });

  /* points + labels with simple collision avoidance */
  const R = 14, boxes = pts.map((p) => ({ x: sx(p.x) - R - 6, y: sy(p.y) - R - 6, w: 2 * R + 12, h: 2 * R + 12 }));
  const hit = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  const nameSz = pts.length > 8 ? 22 : 26;
  const P2 = pts.map((p, i) => {
    const cx = sx(p.x), cy = sy(p.y), c = tint(p.group);
    const dOf = (v) => (Number.isInteger(v) ? 0 : Math.min(2, (String(v).split(".")[1] || "").length));
    const vline = UI.fmt(p.x, dOf(p.x)) + (ax.unit ? " " + ax.unit : "") + "  ·  " + UI.fmt(p.y, dOf(p.y)) + (ay.unit ? " " + ay.unit : "");
    const w = Math.max(UI.measure(p.name, nameSz, UI.F.bold), UI.measure(vline, 18, UI.F.regular)) + 4, h = nameSz * 1.2 + 24;
    /* candidates: right / left of the dot, then stepped up or down (with a leader), then above / below */
    const cands = [];
    [0, -1, 1, -2, 2, -3, 3].forEach((st) => {
      const oy = st * (h * 0.75 + 8);
      cands.push([cx + R + 14 + Math.abs(st) * 10, cy - h / 2 + oy, "left", Math.abs(st)]);
      cands.push([cx - R - 14 - w - Math.abs(st) * 10, cy - h / 2 + oy, "right", Math.abs(st) + 0.2]);
    });
    cands.push([cx - w / 2, cy - R - 12 - h, "center", 0.6], [cx - w / 2, cy + R + 12, "center", 0.7]);
    let best = cands[0], bestScore = 1e9;
    cands.forEach((cd) => {
      const b = { x: cd[0], y: cd[1], w, h };
      let sc = cd[3] * 3;
      if (b.x < PL + 4 || b.x + b.w > 1920 - 48 || b.y < PT - 40 || b.y + b.h > PB - 4) sc += 1000;
      boxes.forEach((o, j) => { if (j !== i && hit(b, o)) sc += 60; });
      if (sc < bestScore) { bestScore = sc; best = cd; }
    });
    /* a leader from the dot to a displaced label */
    let leader = null;
    if (best[3] >= 1) {
      const lx = best[2] === "left" ? best[0] - 6 : best[0] + w + 6, ly = best[1] + nameSz * 0.62;
      const ddx = lx - cx, ddy = ly - cy, len = Math.hypot(ddx, ddy) - R - 4;
      leader = UI.el({ left: cx + "px", top: cy + "px", width: Math.max(0, len) + "px", height: "1.5px", background: "rgba(255,255,255,.45)", transformOrigin: "0 50%",
        transform: `rotate(${Math.atan2(ddy, ddx)}rad) translateX(${R + 4}px)` }, cam);
    }
    boxes.push({ x: best[0], y: best[1], w, h });
    const guideX = UI.el({ left: (cx - 0.5) + "px", top: cy + "px", width: "1px", height: (PB - cy) + "px", background: hex2(c, 0.5), transformOrigin: "50% 0" }, cam);
    const guideY = UI.el({ left: PL + "px", top: (cy - 0.5) + "px", width: (cx - PL) + "px", height: "1px", background: hex2(c, 0.5), transformOrigin: "100% 50%" }, cam);
    const halo = UI.el({ left: (cx - R * 2.2) + "px", top: (cy - R * 2.2) + "px", width: (R * 4.4) + "px", height: (R * 4.4) + "px", borderRadius: "50%",
      background: `radial-gradient(closest-side, ${hex2(c, 0.35)}, transparent)` }, cam);
    const dot = UI.el({ left: (cx - R) + "px", top: (cy - R) + "px", width: (2 * R) + "px", height: (2 * R) + "px", borderRadius: "50%", background: c, boxSizing: "border-box",
      border: "3px solid rgba(12,13,16,.9)", boxShadow: `0 0 0 2px ${hex2(c, 0.55)}, 0 6px 16px rgba(0,0,0,.45)` }, cam);
    const lab = UI.el({ left: best[0] + "px", top: best[1] + "px", width: w + "px", height: h + "px" }, cam);
    UI.text(lab, p.name, { left: "0px", top: "0px", width: w + "px", textAlign: best[2], fontSize: nameSz + "px" });
    UI.text(lab, vline, { left: "0px", top: (nameSz * 1.2) + "px", width: w + "px", textAlign: best[2], fontSize: "18px", fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" });
    return { p, cx, cy, dot, halo, lab, guideX, guideY, leader };
  });

  /* group hulls (rounded, tinted, dashed edge) */
  const hulls = gKeys.map((k) => {
    const m = P2.filter((q) => q.p.group === k); if (!m.length) return null;
    const pd = 46, x0 = Math.min(...m.map((q) => q.cx)) - pd, x1 = Math.max(...m.map((q) => q.cx)) + pd;
    const y0 = Math.min(...m.map((q) => q.cy)) - pd, y1 = Math.max(...m.map((q) => q.cy)) + pd;
    const c = tint(k), hw = x1 - x0, hh = y1 - y0;
    const h = UI.el({ left: x0 + "px", top: y0 + "px", width: hw + "px", height: hh + "px", borderRadius: Math.min(hw, hh) / 2 + "px", boxSizing: "border-box",
      background: hex2(c, 0.10), boxShadow: `0 0 0 1px ${hex2(c, 0.10)}, 0 0 40px ${hex2(c, 0.08)}` }, cam);
    cam.insertBefore(h, crossH);
    const s = gLabel(k).toUpperCase(), sz = 17, lw = UI.measure(s, sz, UI.F.bold, 0.12) + 24;
    const lbx = Math.min(Math.max(PL + 8, x0 + hw / 2 - lw / 2), 1920 - 40 - lw), lby = Math.max(PT - 30, y0 - 34);
    const tag = UI.chip(cam, s, lbx, lby, { size: sz, bg: "rgba(16,17,20,.92)", color: c, line: hex2(c, 0.6), padX: 12 });
    return { h, tag };
  }).filter(Boolean);

  /* ---------- choreography ---------- */
  FT(cam, { scale: 1 }, { scale: 1.04, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  legend.forEach((g, i) => UI.enter(tl, g, t.inAt + 0.2 + i * 0.07, "rise", { d: 0.5, dy: 8 }));
  grid.forEach((g, i) => {
    const vert = g.style.height !== "1px";
    FT(g, vert ? { scaleY: 0 } : { scaleX: 0 }, Object.assign(vert ? { scaleY: 1 } : { scaleX: 1 }, { duration: 0.9, ease: "expo.out", immediateRender: false }), t.inAt + 0.1 + i * 0.03);
  });
  tickEls.forEach((e) => UI.enter(tl, e, t.inAt + 0.35, "rise", { d: 0.5, dy: 6 }));
  [xl, yl].forEach((e) => UI.enter(tl, e, t.inAt + 0.3, "mask", { d: 0.6 }));
  UI.enter(tl, yArrow, t.inAt + 0.3, "rise", { d: 0.4, dy: 6 });
  FT(crossH, { scaleX: 0 }, { scaleX: 1, duration: 1, ease: "expo.out", immediateRender: false }, t.inAt + 0.5);
  FT(crossV, { scaleY: 0 }, { scaleY: 1, duration: 1, ease: "expo.out", immediateRender: false }, t.inAt + 0.55);
  quads.forEach((q) => UI.enter(tl, q, t.inAt + 0.7, "rise", { d: 0.5, dy: 6 }));
  const first = Math.max(t.imp, t.inAt + 0.6);
  const hullT = hulls.length ? 0.9 : 0;
  const bt = UI.beats(P2.length, first, Math.max(first, t.exitAt - 1.0 - hullT));
  P2.forEach((q, i) => {
    const b = bt[i];
    FT(q.dot, { opacity: 0, scale: 0.3 }, { opacity: 1, scale: 1, duration: 0.5, ease: "back.out(1.5)", immediateRender: false }, b);
    tl.set(q.dot, { opacity: 0 }, 0);
    FT(q.halo, { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, b);
    tl.set(q.halo, { opacity: 0 }, 0);
    FT(q.guideX, { scaleY: 0, opacity: 1 }, { scaleY: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, b + 0.05);
    FT(q.guideY, { scaleX: 0, opacity: 1 }, { scaleX: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, b + 0.05);
    tl.set([q.guideX, q.guideY], { opacity: 0 }, 0);
    tl.to([q.guideX, q.guideY], { opacity: 0.25, duration: 0.6, ease: "power2.out" }, b + 0.7);
    UI.enter(tl, q.lab, b + 0.1, "rise", { d: 0.5, dy: 8 });
    if (q.leader) UI.enter(tl, q.leader, b + 0.1, "mask", { d: 0.4 });
  });
  const hAt = (bt.length ? bt[bt.length - 1] : first) + 0.55;
  hulls.forEach((h, i) => {
    FT(h.h, { opacity: 0, scale: 0.94 }, { opacity: 1, scale: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, hAt + i * 0.12);
    tl.set(h.h, { opacity: 0 }, 0);
    UI.enter(tl, h.tag, hAt + i * 0.12 + 0.1, "rise", { d: 0.45, dy: 6 });
  });
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
