/* sc_route: a route that draws itself from stop to stop (trim path), full screen. Spec:
   {stops: [label | {label, sub?, x?, y?}], title?, eyebrow?, beats?}
   x, y (0..1, optional) place a stop in the drawing area; otherwise the stops sit evenly on a
   calm zig-zag.  A dotted guide shows the whole way; the accent line with a soft glow runs
   segment by segment (beats = the moments the speech reaches stop 1, 2, 3 ...), a head dot
   leads it, and each stop lights and shows its label as the line arrives.  2-6 stops. */
SKINS.sc_route = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const stops = (S.stops || []).map((s) => (s && typeof s === "object" ? { label: String(s.label == null ? "" : s.label).trim(), sub: String(s.sub || "").trim(),
    x: s.x, y: s.y } : { label: String(s == null ? "" : s).trim(), sub: "" })).filter((s) => s.label).slice(0, 6);
  const n = stops.length;
  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 55%" }, root);

  /* header */
  const X = 136, head = [];
  let y = 88;
  if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X, y, { size: 22, color: T.accent })); y += 40; }
  if (S.title) {
    /* up to two lines; the second ends in an ellipsis if the title runs longer */
    const s = String(S.title), mw = 1920 - X * 2, ts = UI.fitSize(s, mw, 56, 40, UI.F.bold);
    const lines = []; let c = "";
    for (const wd of s.split(/\s+/).filter(Boolean)) { const nx = c ? c + " " + wd : wd; if (c && UI.measure(nx, ts, UI.F.bold) > mw) { lines.push(c); c = wd; } else c = nx; }
    if (c) lines.push(c);
    if (lines.length > 2) { let l = lines.slice(1).join(" "); while (l.length > 1 && UI.measure(l + "…", ts, UI.F.bold) > mw) l = l.slice(0, -1).trimEnd(); lines.splice(1, lines.length, l + "…"); }
    lines.forEach((l) => { head.push(UI.text(cam, l, { left: X + "px", top: y + "px", fontSize: ts + "px", lineHeight: Math.round(ts * 1.15) + "px", letterSpacing: "-0.01em" })); y += Math.round(ts * 1.15); });
    y += ts * 0.05;
  }
  /* drawing area and stop positions */
  const ax = 230, aw = 1920 - ax * 2, ay = Math.max(y + 150, 380), ah = 1080 - 170 - ay;
  const pts = stops.map((s, i) => {
    const fx = s.x != null && isFinite(Number(s.x)) ? Math.min(1, Math.max(0, Number(s.x))) : (n <= 1 ? 0.5 : i / (n - 1));
    const fy = s.y != null && isFinite(Number(s.y)) ? Math.min(1, Math.max(0, Number(s.y))) : (n <= 2 ? 0.5 : (i % 2 ? (n >= 5 ? 0.3 : 0.18) : (n >= 5 ? 0.7 : 0.82)));
    return [ax + fx * aw, ay + fy * ah];
  });
  /* Catmull-Rom -> cubic segments */
  const segs = [];
  for (let i = 0; i + 1 < n; i++) {
    const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(n - 1, i + 2)], k = 0.2;
    segs.push([p1, [p1[0] + (p2[0] - p0[0]) * k, p1[1] + (p2[1] - p0[1]) * k], [p2[0] - (p3[0] - p1[0]) * k, p2[1] - (p3[1] - p1[1]) * k], p2]);
  }
  const bez = (s, u) => { const v = 1 - u; return [0, 1].map((j) => v * v * v * s[0][j] + 3 * v * v * u * s[1][j] + 3 * v * u * u * s[2][j] + u * u * u * s[3][j]); };
  const table = (s) => { const L = [0]; let prev = s[0]; for (let k = 1; k <= 48; k++) { const p = bez(s, k / 48); L.push(L[k - 1] + Math.hypot(p[0] - prev[0], p[1] - prev[1])); prev = p; } return L; };
  const atFrac = (s, L, f) => { const goal = f * L[48]; let k = 1; while (k < 48 && L[k] < goal) k++; const a = L[k - 1], b = L[k]; return bez(s, (k - 1 + (b > a ? (goal - a) / (b - a) : 0)) / 48); };
  const d = (s) => `M${s[0][0]} ${s[0][1]}C${s[1][0]} ${s[1][1]} ${s[2][0]} ${s[2][1]} ${s[3][0]} ${s[3][1]}`;

  const sv = K.svgBox(1920, 1080, cam, { left: "0px", top: "0px" });
  const guide = segs.map((s) => K.svg("path", { d: d(s), fill: "none", stroke: "rgba(255,255,255,.30)", "stroke-width": 3, "stroke-linecap": "round", "stroke-dasharray": "0.1 14" }, sv.svg));
  const lit = K.svgBox(1920, 1080, cam, { left: "0px", top: "0px" });
  lit.box.style.filter = `drop-shadow(0 0 10px ${T.accent}88)`;
  const lines = segs.map((s) => K.svg("path", { d: d(s), fill: "none", stroke: T.accent, "stroke-width": 6, "stroke-linecap": "round", pathLength: 1,
    "stroke-dasharray": "1 2", "stroke-dashoffset": 1 }, lit.svg));
  const tables = segs.map(table);
  /* stops: ring + dot, label card above or below */
  const nodes = pts.map((p, i) => {
    const g = UI.el({ left: (p[0] - 22) + "px", top: (p[1] - 22) + "px", width: "44px", height: "44px" }, cam);
    UI.el({ left: "0px", top: "0px", width: "44px", height: "44px", borderRadius: "50%", background: T.surfaceSolid, border: `2px solid ${T.ink4}`, boxSizing: "border-box" }, g);
    const on = UI.el({ left: "0px", top: "0px", width: "44px", height: "44px", borderRadius: "50%", background: T.surfaceSolid, border: `3px solid ${T.accent}`, boxSizing: "border-box", opacity: 0 }, g);
    UI.el({ left: "13px", top: "13px", width: "18px", height: "18px", borderRadius: "50%", background: T.accent }, on);
    const s = stops[i], maxW = Math.min(420, n > 1 ? aw / (n - 1) * 1.15 : 600);
    const ls = UI.fitSize(s.label, maxW - 48, 36, 22, UI.F.bold);
    let lt = s.label; while (lt.length > 1 && UI.measure(lt, ls, UI.F.bold) > maxW - 48) lt = lt.slice(0, -2) + "…";
    let st = s.sub; while (st.length > 1 && UI.measure(st, 24, UI.F.regular) > maxW - 48) st = st.slice(0, -2) + "…";
    const cw = Math.ceil(Math.max(UI.measure(lt, ls, UI.F.bold), st ? UI.measure(st, 24, UI.F.regular) : 0)) + 48, ch = 26 + Math.round(ls * 1.2) + (st ? 32 : 0) + 22;
    const above = n <= 2 ? true : p[1] < ay + ah / 2 ? true : false;
    const cx = Math.min(1920 - 64 - cw, Math.max(64, p[0] - cw / 2)), cy = above ? p[1] - 40 - ch : p[1] + 40;
    const card = UI.panel(cam, cx, cy, cw, ch, { r: T.r.lg });
    UI.text(card, lt, { left: "24px", top: "24px", fontSize: ls + "px", lineHeight: Math.round(ls * 1.2) + "px" });
    if (st) UI.text(card, st, { left: "24px", top: (24 + Math.round(ls * 1.2) + 4) + "px", fontSize: "24px", lineHeight: "28px", fontFamily: UI.F.regular, color: T.ink2,
      fontVariantNumeric: "tabular-nums" });
    return { g, on, card, above };
  });
  const headDot = UI.el({ left: "-11px", top: "-11px", width: "22px", height: "22px", borderRadius: "50%", background: T.accent,
    boxShadow: `0 0 0 6px ${T.accent}33, 0 0 18px ${T.accent}aa`, opacity: 0 }, cam);

  /* ---------- choreography ---------- */
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  FT(cam, { scale: 1 }, { scale: 1.03, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  guide.forEach((g, i) => UI.enter(tl, g, t.inAt + 0.15 + i * 0.05, "rise", { d: 0.5, dy: 0 }));
  nodes.forEach((nd, i) => UI.enter(tl, nd.g, t.inAt + 0.2 + i * 0.06, "scale", { d: 0.45, from: 0.6 }));
  const at = UI.beats(n, Math.max(t.imp, t.inAt + 0.5), t.exitAt - 0.6);
  const arrive = (i, b) => {
    FT(nodes[i].on, { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.4)", immediateRender: false }, b);
    UI.enter(tl, nodes[i].card, b + 0.05, "rise", { d: 0.5, dy: nodes[i].above ? 10 : -10 });
  };
  if (n) arrive(0, at[0]);
  if (n > 1) {
    const p0 = pts[0];
    headDot.style.transform = `translate(${p0[0]}px, ${p0[1]}px)`;
    tl.to(headDot, { opacity: 1, duration: 0.25 }, at[0]);
    segs.forEach((s, i) => {
      const dur = Math.min(1.3, Math.max(0.35, at[i + 1] - at[i] - 0.05)), st = { f: 0 }, start = at[i + 1] - dur;
      tl.fromTo(st, { f: 0 }, { f: 1, duration: dur, ease: "power2.inOut", immediateRender: false,
        onUpdate: () => { lines[i].setAttribute("stroke-dashoffset", String(1 - st.f)); const q = atFrac(s, tables[i], st.f); headDot.style.transform = `translate(${q[0]}px, ${q[1]}px)`; } }, start);
      arrive(i + 1, at[i + 1]);
    });
    tl.to(headDot, { opacity: 0, duration: 0.3 }, at[n - 1] + 0.1);
  }
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
