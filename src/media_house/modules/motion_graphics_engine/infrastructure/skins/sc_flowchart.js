/* sc_flowchart: a procedure as steps, an optional yes/no question and its branches, full screen.
   Spec:
   {steps?: [text, ...], question?, branches?: [{label, text, current?}], title?, eyebrow?, beats?}
   Steps run left to right as numbered glass cards joined by arrows; the question card (accent
   edge) forks into the branches stacked on the right, each edge carrying its answer (`label`).
   The current branch is lit (accent edge + path), the others stay calm.  Every card enters on its
   beat in reading order: steps, question, branches. */
SKINS.sc_flowchart = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const wrap = (s, size, fam, maxW) => {
    const words = String(s || "").split(/\s+/).filter(Boolean), out = [];
    let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam) > maxW) { out.push(cur); cur = w; } else cur = nx; }
    if (cur) out.push(cur);
    return out;
  };
  const setType = (s, maxW, max, min, maxLines, fam) => {
    let size = max, lines = wrap(s, size, fam, maxW);
    while (size > min && (lines.length > maxLines || lines.some((l) => UI.measure(l, size, fam) > maxW))) { size -= 1; lines = wrap(s, size, fam, maxW); }
    if (lines.length > maxLines) { lines = lines.slice(0, maxLines); lines[maxLines - 1] = lines[maxLines - 1].replace(/\s*\S*$/, "") + " …"; }
    return { size, lines };
  };
  const steps = (S.steps || []).filter(has).map(String).slice(0, 4);
  const q = has(S.question) ? String(S.question) : "";
  const brs = (S.branches || []).filter((b) => b && has(b.text)).slice(0, 3).map((b) => ({ label: has(b.label) ? String(b.label) : "", text: String(b.text), cur: !!b.current }));
  if (!steps.length && !q && !brs.length) return;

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
  }
  const top = Math.max(y + 40, 120), bottom = 1080 - 96, cy = (top + bottom) / 2;
  const nc = steps.length + (q ? 1 : 0) + (brs.length ? 1 : 0), gapX = brs.length ? 76 : 64;
  const brGap = brs.length ? 150 : 0;                    // the fork needs room for its answer chips
  const cw = Math.min(400, (W - gapX * (nc - 1) - brGap) / nc);
  const totalW = cw * nc + gapX * (nc - 1) + brGap, x0 = X + (W - totalW) / 2;
  const colX = (i) => x0 + i * (cw + gapX) + (brs.length && i === nc - 1 ? brGap : 0);
  const nodeH = cw < 300 ? 220 : 176;
  const sv = K.svgBox(1920, 1080, cam, { left: "0px", top: "0px" });
  const narrowAll = cw < 300, ipAll = narrowAll ? 20 : 28;
  const mwOf = (num) => cw - (num && !narrowAll ? 76 : ipAll) - ipAll;
  const brH = brs.length ? Math.min(nodeH, (bottom - top - 32 * (brs.length - 1)) / brs.length) : nodeH;
  const brLines = brH >= 150 ? (narrowAll ? 4 : 3) : 2, minSz = narrowAll ? 15 : 17;
  const common = Math.min(30, ...steps.map((x) => setType(x, mwOf(true), 30, minSz, narrowAll ? 4 : 3, UI.F.bold).size),
    ...(q ? [setType(q, mwOf(false), 30, minSz, narrowAll ? 4 : 3, UI.F.bold).size] : []),
    ...brs.map((b) => setType(b.text, mwOf(false), 30, minSz, brLines, UI.F.bold).size));   // one type size for every card
  const card = (x, yy, h, s, o) => {
    const p = UI.panel(cam, x, yy, cw, h, { r: 14, line: o.line });
    if (o.bar) UI.el({ left: "0px", top: "16px", width: "4px", height: (h - 32) + "px", borderRadius: "2px", background: o.bar }, p);
    const narrow = cw < 300, ip = narrow ? 20 : 28;      // narrow cards: the number sits above the text
    const tx = o.num && !narrow ? 76 : ip, ty0 = o.num && narrow ? 60 : 0, mw = cw - tx - ip;
    const tt = setType(s, mw, common, minSz, o.lines || (narrow ? 4 : 3), UI.F.bold), lh = tt.size * 1.22;
    const g = UI.el({ left: tx + "px", top: (ty0 + (h - ty0 - lh * tt.lines.length) / 2) + "px", width: mw + "px", height: (lh * tt.lines.length) + "px" }, p);
    tt.lines.forEach((l, k) => UI.text(g, l, { left: "0px", top: (k * lh) + "px", fontSize: tt.size + "px", lineHeight: lh + "px", color: o.ink || T.ink }));
    if (o.num) {
      const c = UI.el({ left: (narrow ? ip : 24) + "px", top: (narrow ? 18 : h / 2 - 18) + "px", width: "36px", height: "36px", borderRadius: "18px", background: T.raised,
        border: `1px solid ${T.line}`, boxSizing: "border-box" }, p);
      UI.text(c, o.num, { left: "0px", top: "0px", width: "34px", height: "34px", lineHeight: "34px", textAlign: "center", fontSize: "18px", color: T.ink2 });
    }
    return p;
  };
  const arrow = (d, x, yy, col, w) => {
    const p = K.svg("path", { d, fill: "none", stroke: col, "stroke-width": w || 3, "stroke-linecap": "round" }, sv.svg);
    const len = p.getTotalLength ? p.getTotalLength() : 200;
    p.setAttribute("stroke-dasharray", `${len} ${len}`); p.setAttribute("stroke-dashoffset", String(len));
    const head2 = K.svg("path", { d: `M${x - 13} ${yy - 8} L${x} ${yy} L${x - 13} ${yy + 8}`, fill: "none", stroke: col, "stroke-width": w || 3,
      "stroke-linecap": "round", "stroke-linejoin": "round", opacity: 0 }, sv.svg);
    return { p, len, head: head2 };
  };
  const seq = [];                                    // reading order: {el, edge?}
  let ci = 0, prevR = null;
  steps.forEach((s, i) => {
    const x = colX(ci++), el = card(x, cy - nodeH / 2, nodeH, s, { num: String(i + 1) });
    const edge = prevR != null ? arrow(`M${prevR + 10} ${cy} L${x - 12} ${cy}`, x - 10, cy, "rgba(255,255,255,.5)") : null;
    seq.push({ el, edge }); prevR = x + cw;
  });
  if (q) {
    const x = colX(ci++), el = card(x, cy - nodeH / 2, nodeH, q, { line: T.accent, bar: T.accent });
    const edge = prevR != null ? arrow(`M${prevR + 10} ${cy} L${x - 12} ${cy}`, x - 10, cy, "rgba(255,255,255,.5)") : null;
    seq.push({ el, edge }); prevR = x + cw;
  }
  if (brs.length) {
    const x = colX(ci), nb = brs.length, bh = brH, span = nb * bh + 32 * (nb - 1);
    brs.forEach((b, i) => {
      const by = cy - span / 2 + i * (bh + 32), bcy = by + bh / 2;
      const el = card(x, by, bh, b.text, { line: b.cur ? T.accent : undefined, lines: brLines });
      const sx = prevR != null ? prevR + 10 : x - 120, maxTail = Math.max(40, x - sx - 80);
      const col = b.cur ? T.accent : "rgba(255,255,255,.38)";
      /* the answer chip sits on a straight tail before the card; the fork bends before it */
      let chip = null, tail = 40;
      if (b.label) {
        const s2 = b.label.toUpperCase(), size = UI.fitSize(s2, maxTail - 72, 18, 11, UI.F.bold, 0.12);
        chip = UI.chip(cam, b.label, 0, 0, { size, bg: b.cur ? T.accent : T.surfaceSolid, color: b.cur ? "#111" : T.ink2, line: b.cur ? null : T.line });
        tail = Math.min(maxTail, chip._w + 72);
        chip.style.left = (x - 36 - chip._w) + "px"; chip.style.top = (bcy - chip._h / 2) + "px";
      }
      const ex = x - tail, mx = (sx + ex) / 2;
      const edge = arrow(`M${sx} ${cy} C${mx} ${cy} ${mx} ${bcy} ${ex} ${bcy} L${x - 12} ${bcy}`, x - 10, bcy, col, b.cur ? 4 : 3);
      if (b.cur) edge.p.style.filter = "drop-shadow(0 0 8px rgba(244,222,25,.35))";
      seq.push({ el, edge, chip });
    });
  }

  /* choreography */
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  FT(cam, { scale: 1 }, { scale: 1.03, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  const n = seq.length, hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.imp - 0.2, t.inAt + 0.25);
  const bt = UI.beats(n, first, hasBeats ? t.exitAt - 0.8 : Math.min(t.exitAt - 0.8, first + 0.45 * (n - 1)));
  seq.forEach((s, i) => {
    const at = bt[i];
    if (s.edge) {
      FT(s.edge.p, { attr: { "stroke-dashoffset": s.edge.len } }, { attr: { "stroke-dashoffset": 0 }, duration: 0.4, ease: "power2.inOut", immediateRender: false }, at - 0.3);
      FT(s.edge.head, { attr: { opacity: 0 } }, { attr: { opacity: 1 }, duration: 0.15, immediateRender: false }, at + 0.05);
    }
    if (s.chip) UI.enter(tl, s.chip, at - 0.1, "scale", { d: 0.35, from: 0.85 });
    UI.enter(tl, s.el, at, "rise", { d: 0.55, dy: 14 });
  });
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
