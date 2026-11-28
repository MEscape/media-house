/* sc_step_tracker: a generic step tracker (e.g. Vitrine -> Prospekt -> Verkauf). Spec:
   {steps: [label | {label, sub?}], current?, title?, beats?}
   Nodes sit evenly on a track; a progress line runs from node to node on the beats, each reached
   node fills in the accent with a drawn tick, the current one (1-based `current`, default the
   last) gets one soft ring.  Steps after `current` stay open.  Generic, no carrier look. */
SKINS.sc_step_tracker = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const steps = (S.steps || []).map((s) => (s && typeof s === "object" ? { label: String(s.label == null ? "" : s.label).trim(), sub: String(s.sub || "").trim() }
    : { label: String(s == null ? "" : s).trim(), sub: "" })).filter((s) => s.label || s.sub).slice(0, 6);
  const n = Math.max(1, steps.length);
  const cur = Math.min(n, Math.max(1, S.current != null && isFinite(Number(S.current)) ? Math.round(Number(S.current)) : n));
  const title = S.title ? String(S.title).trim() : "";
  const wrap = (s, size, fam, w, maxLines) => {
    const out = []; let c = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = c ? c + " " + wd : wd;
      if (c && UI.measure(nx, size, fam) > w) { out.push(c); c = wd; } else c = nx;
    }
    if (c) out.push(c);
    if (out.length > maxLines) { let l = out.slice(maxLines - 1).join(" "); while (l.length > 1 && UI.measure(l + "…", size, fam) > w) l = l.slice(0, -1).trimEnd(); out.splice(maxLines - 1, out.length, l + "…"); }
    return out.map((l) => { while (l.length > 1 && UI.measure(l, size, fam) > w) l = l.slice(0, -2) + "…"; return l; });
  };
  const W = 1690, pad = 40, cw = (W - pad * 2) / n, lw = cw - 28, ND = 34;
  /* one label size for all steps: largest at which every label fits two lines */
  let ls = 26;
  while (ls > 16 && steps.some((s) => wrap(s.label, ls, UI.F.bold, lw, 99).length > 2 || s.label.split(/\s+/).some((w) => UI.measure(w, ls, UI.F.bold) > lw))) ls -= 1;
  const llh = Math.round(ls * 1.2), lines = steps.map((s) => wrap(s.label, ls, UI.F.bold, lw, 2));
  const maxL = Math.max(1, ...lines.map((l) => l.length)), hasSub = steps.some((s) => s.sub);
  const top = title ? 70 : 30;
  const H = top + ND + 16 + maxL * llh + (hasSub ? 6 + 24 : 0) + 26;
  const R = UI.room(W, H, "center", "bottom"), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let lab = null;
  if (title) {
    let s = title; while (s.length > 1 && UI.measure(s.toUpperCase() + "…", 20, UI.F.bold, 0.14) > W - pad * 2) s = s.slice(0, -1).trimEnd();
    lab = UI.label(card, s === title ? s : s + "…", pad, 26, { size: 20, color: T.ink2 });
  }
  const cy = top + ND / 2, xs = steps.map((_, i) => pad + cw * (i + 0.5));
  const x0 = xs[0] || W / 2, x1 = xs[xs.length - 1] || W / 2;
  UI.el({ left: x0 + "px", top: (cy - 2) + "px", width: Math.max(0, x1 - x0) + "px", height: "4px", borderRadius: "2px", background: T.line }, card);
  const prog = UI.el({ left: x0 + "px", top: (cy - 2) + "px", width: Math.max(0, x1 - x0) + "px", height: "4px", borderRadius: "2px", background: T.accent, transformOrigin: "0 50%" }, card);
  const nodes = steps.map((s, i) => {
    const x = xs[i], reached = i < cur;
    const ring = UI.el({ left: (x - ND / 2) + "px", top: (cy - ND / 2) + "px", width: ND + "px", height: ND + "px", borderRadius: "50%", boxSizing: "border-box",
      background: T.surfaceSolid, border: `2px solid ${T.ink4}` }, card);
    const fill = UI.el({ left: (x - ND / 2) + "px", top: (cy - ND / 2) + "px", width: ND + "px", height: ND + "px", borderRadius: "50%", background: T.accent, opacity: 0 }, card);
    const sv = K.svg("svg", { width: ND, height: ND, viewBox: "0 0 24 24" }, fill);
    const tick = K.svg("path", { d: "M7 12.5l3.3 3.3 6.7-7.3", fill: "none", stroke: "#111", "stroke-width": 2.6, "stroke-linecap": "round", "stroke-linejoin": "round",
      pathLength: 1, "stroke-dasharray": "1 2", "stroke-dashoffset": 1 }, sv);
    const halo = UI.el({ left: (x - ND / 2) + "px", top: (cy - ND / 2) + "px", width: ND + "px", height: ND + "px", borderRadius: "50%", boxSizing: "border-box",
      border: `2px solid ${T.accent}`, opacity: 0 }, card);
    const txt = UI.el({ left: (x - cw / 2) + "px", top: (cy + ND / 2 + 16) + "px", width: cw + "px", height: (maxL * llh + 40) + "px" }, card);
    const tEls = lines[i].map((l, k) => UI.text(txt, l, { left: "0px", width: cw + "px", textAlign: "center", top: (k * llh) + "px", fontSize: ls + "px",
      lineHeight: llh + "px", color: reached ? T.ink2 : T.ink3 }));
    if (s.sub) {
      let sb = s.sub; while (sb.length > 1 && UI.measure(sb, 19, UI.F.regular) > lw) sb = sb.slice(0, -2) + "…";
      UI.text(txt, sb, { left: "0px", width: cw + "px", textAlign: "center", top: (lines[i].length * llh + 6) + "px", fontSize: "19px", lineHeight: "24px",
        fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" });
    }
    return { ring, fill, tick, halo, txt, tEls, reached };
  });

  /* choreography: card rises, nodes and labels set left to right, then progress runs on the beats */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (lab) UI.enter(tl, lab, t.inAt + 0.1, "mask", { d: 0.5 });
  nodes.forEach((nd, i) => {
    UI.enter(tl, nd.ring, t.inAt + 0.15 + i * 0.07, "scale", { d: 0.45, from: 0.6 });
    UI.enter(tl, nd.txt, t.inAt + 0.2 + i * 0.07, "rise", { d: 0.5, dy: 10 });
  });
  tl.set(prog, { scaleX: 0 }, 0);
  const at = UI.beats(cur, Math.max(t.imp - 0.1, t.inAt + 0.3 + n * 0.07), t.exitAt - 0.7);
  nodes.forEach((nd, i) => {
    if (!nd.reached) return;
    const b = at[i];
    if (i > 0) tl.fromTo(prog, { scaleX: (i - 1) / Math.max(1, n - 1) }, { scaleX: i / Math.max(1, n - 1), duration: Math.min(0.5, Math.max(0.2, b - at[i - 1] - 0.05)),
      ease: "power2.inOut", immediateRender: false }, b - Math.min(0.5, Math.max(0.2, b - at[i - 1] - 0.05)));
    tl.fromTo(nd.fill, { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.4)", immediateRender: false }, b);
    tl.fromTo(nd.tick, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, b + 0.12);
    const isCur = i === cur - 1;
    nd.tEls.forEach((e) => tl.to(e, { color: T.ink, duration: 0.3 }, b));
    if (isCur) tl.fromTo(nd.halo, { opacity: 0.9, scale: 1 }, { opacity: 0, scale: 1.9, duration: 0.8, ease: "expo.out", immediateRender: false }, b + 0.15);
    else nd.tEls.forEach((e) => tl.to(e, { color: T.ink2, duration: 0.3 }, at[cur - 1] != null ? at[cur - 1] : b + 0.4));
  });
  UI.leave(tl, card);
};
