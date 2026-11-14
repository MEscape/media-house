/* sc_spectrum: two poles, items placed between them. Spec:
   {left, right, items: [{name, pos}], current?, title?, beats?}
   `left`/`right` are the poles: a string ("Teppich (viele kleine Schüsse)": the bracket becomes the
   pole's sub line) or {label, sub}.  pos 0..1 runs from `left` to `right`; `current` is a name or a
   1-based position in `items` (or `current: true` on an item).  Set as a vertical scale (left pole
   on top) so long names have room: dots on the axis, names beside them, nudged apart with a leader
   when positions crowd.  Items land in order on their beats; the current item lands last. */
SKINS.sc_spectrum = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const pole = (v) => {
    if (v && typeof v === "object") return { label: String(v.label || v.name || ""), sub: String(v.sub || "") };
    const m = /^(.*?)\s*\((.*)\)\s*$/.exec(String(v || ""));
    return m ? { label: m[1], sub: m[2] } : { label: String(v || ""), sub: "" };
  };
  const A = pole(S.left), B = pole(S.right);
  const items = (S.items || []).filter((it) => it && has(it.name)).map((it, i) => ({ name: String(it.name), pos: Math.min(1, Math.max(0, Number(it.pos) || 0)), i, flag: it.current === true }));
  let ci = items.findIndex((it) => it.flag);
  if (ci < 0 && has(S.current)) {
    const c = String(S.current).trim();
    if (/^\d+$/.test(c)) { const k = Number(c); ci = k >= 1 && k <= items.length ? k - 1 : (k === 0 && items.length ? 0 : -1); }
    else ci = items.findIndex((it) => it.name.trim().toLowerCase() === c.toLowerCase());
  }
  const n = items.length;
  const W = 480, pad = 32, inner = W - pad * 2;
  const head = has(S.title) ? 64 : 0;
  const axisX = pad + 14, textX = pad + 56, textW = W - pad - textX;
  const poleBlock = (p) => 30 + (p.sub ? 26 : 0);
  const gapMin = n > 6 ? 30 : 36;
  const yA = 28 + head + poleBlock(A) + 28;
  const axisH = Math.max(320, (n - 1) * gapMin + 24);
  const yB = yA + axisH;
  const H = yB + 28 + poleBlock(B) + 24;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let titleEl = null;
  if (head) {
    const tt = String(S.title).toUpperCase(), ts = UI.fitSize(tt, inner, 20, 14, UI.F.bold, 0.14);
    titleEl = UI.label(card, tt, pad, 32, { size: ts, color: T.ink2, w: inner });
    Object.assign(titleEl.style, { overflow: "hidden", textOverflow: "ellipsis" });
  }

  /* poles */
  function poleEl(p, y, capY) {
    const g = UI.el({ left: "0px", top: y + "px", width: W + "px", height: poleBlock(p) + "px" }, card);
    const ls = UI.fitSize(p.label, textW, 26, 16, UI.F.bold);
    UI.text(g, p.label, { left: textX + "px", top: "0px", fontSize: ls + "px", width: textW + "px", overflow: "hidden", textOverflow: "ellipsis" });
    if (p.sub) {
      const ss = UI.fitSize(p.sub, textW, 17, 13, UI.F.regular);
      UI.text(g, p.sub, { left: textX + "px", top: "33px", fontSize: ss + "px", fontFamily: UI.F.regular, color: T.ink3, width: textW + "px", overflow: "hidden", textOverflow: "ellipsis" });
    }
    UI.el({ left: (axisX - 9) + "px", top: (capY - y - 1) + "px", width: "18px", height: "2px", background: T.ink2, borderRadius: "1px" }, g);   // end cap on the axis
    return g;
  }
  const poleA = poleEl(A, 28 + head, yA);
  const poleB = poleEl(B, yB + 28, yB);
  const axis = UI.el({ left: (axisX - 2) + "px", top: yA + "px", width: "4px", height: axisH + "px", borderRadius: "2px",
    background: "linear-gradient(180deg, rgba(255,255,255,.55), rgba(255,255,255,.12) 50%, rgba(255,255,255,.55))", transformOrigin: "50% 0" }, card);
  /* faint quarter marks */
  const marks = [0.25, 0.5, 0.75].map((f) => UI.el({ left: (axisX + 6) + "px", top: (yA + f * axisH) + "px", width: "8px", height: "1px", background: T.ink4 }, card));

  /* items: desired y from pos, then relaxed to keep labels apart */
  const order = items.map((it, k) => k).sort((a, b) => items[a].pos - items[b].pos || a - b);
  const want = items.map((it) => yA + it.pos * axisH);
  const ly = want.slice();
  for (let j = 1; j < order.length; j++) ly[order[j]] = Math.max(ly[order[j]], ly[order[j - 1]] + gapMin);
  const lo = yA + 2, hi = yB - 2;
  if (order.length) {
    const over = ly[order[order.length - 1]] - hi;
    if (over > 0) for (let j = order.length - 1; j >= 0; j--) { const lim = j === order.length - 1 ? hi : ly[order[j + 1]] - gapMin; ly[order[j]] = Math.min(ly[order[j]], lim); }
    for (let j = 0; j < order.length; j++) ly[order[j]] = Math.max(ly[order[j]], j ? ly[order[j - 1]] + gapMin : lo);
  }
  const sv = K.svgBox(W, H, card, { left: "0px", top: "0px" });
  const els = items.map((it, k) => {
    const cur = k === ci, y = want[k], yl = ly[k];
    const d = cur ? 18 : 10;
    const dot = UI.el({ left: (axisX - d / 2) + "px", top: (y - d / 2) + "px", width: d + "px", height: d + "px", borderRadius: "50%",
      background: cur ? T.accent : "#D9DADD", boxShadow: cur ? "0 0 0 6px rgba(244,222,25,.18), 0 4px 10px rgba(0,0,0,.4)" : "0 2px 6px rgba(0,0,0,.4)" }, card);
    const x0 = axisX + d / 2 + 6, x1 = textX - 10;
    const lead = K.svg("path", { d: `M${x0} ${y} L${x0 + 14} ${y} L${x1 - 10} ${yl} L${x1} ${yl}`, fill: "none", stroke: cur ? "rgba(244,222,25,.7)" : "rgba(255,255,255,.28)", "stroke-width": 1.25 }, sv.svg);
    const fs = cur ? 26 : (n > 6 ? 19 : 22);
    const ls = UI.fitSize(it.name, textW, fs, 14, cur ? UI.F.bold : UI.F.regular);
    const name = UI.text(card, it.name, { left: textX + "px", top: (yl - ls * 0.62) + "px", fontSize: ls + "px", fontFamily: cur ? UI.F.bold : UI.F.regular,
      color: cur ? T.ink : T.ink2, width: textW + "px", overflow: "hidden", textOverflow: "ellipsis" });
    let ring = null;
    if (cur) ring = UI.el({ left: (axisX - 20) + "px", top: (y - 20) + "px", width: "40px", height: "40px", borderRadius: "50%", border: `2px solid ${T.accent}`, boxSizing: "border-box", opacity: 0 }, card);
    return { dot, lead, name, ring, cur };
  });

  /* choreography: poles, the axis draws, items land in order (current last), a single soft ring */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (titleEl) UI.enter(tl, titleEl, t.inAt + 0.08, "mask", { d: 0.5 });
  UI.enter(tl, poleA, t.inAt + 0.1, "rise", { d: 0.5, dy: 10 });
  tl.set(axis, { scaleY: 0 }, 0);
  tl.fromTo(axis, { scaleY: 0 }, { scaleY: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt + 0.14);
  UI.enter(tl, poleB, t.inAt + 0.3, "rise", { d: 0.5, dy: 10 });
  marks.forEach((m, k) => UI.enter(tl, m, t.inAt + 0.3 + k * 0.05, "rise", { d: 0.4, dy: 0 }));
  const seq = items.map((it, k) => k).filter((k) => k !== ci);
  if (ci >= 0) seq.push(ci);
  const hasBeats = (S.beats || []).length > 0;
  let starts;
  if (hasBeats) starts = UI.beats(seq.length, t.inAt + 0.35, t.exitAt - 0.8);
  else {
    starts = seq.map((k, j) => t.inAt + 0.4 + j * 0.12);
    if (ci >= 0 && seq.length > 1) starts[seq.length - 1] = Math.min(t.exitAt - 0.8, Math.max(t.imp, starts[seq.length - 2] + 0.35));
  }
  seq.forEach((k, j) => {
    const e = els[k], at = starts[j];
    UI.enter(tl, e.dot, at, "scale", { d: 0.45, from: 0.3 });
    tl.set(e.lead, { opacity: 0 }, 0); tl.to(e.lead, { opacity: 1, duration: 0.3, ease: "power2.out" }, at + 0.05);
    UI.enter(tl, e.name, at + 0.04, "slide", { d: 0.5, dx: -12 });
    if (e.ring) tl.fromTo(e.ring, { opacity: 0.9, scale: 0.5 }, { opacity: 0, scale: 1.5, duration: 0.8, ease: "expo.out", immediateRender: false }, at + 0.05);
  });
  if (ci >= 0) els.forEach((e) => { if (!e.cur) tl.to(e.name, { color: T.ink3, duration: 0.4, ease: "power2.out" }, starts[seq.length - 1] + 0.1); });
  UI.drift(tl, G, starts[starts.length - 1] + 0.4 || t.imp + 0.4, t.exitAt);
  UI.leave(tl, card);
};
