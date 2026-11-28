/* sc_bubble: a clean speech or thought bubble beside the speaker. Spec:
   {text, kind?: "speech" | "thought", who?, beats?}
   One dark-glass shape (hairline, soft shadow, no outline): speech = rounded box with a tail
   toward the speaker; thought = rounded box with two small circles leading to the speaker.  The
   bubble opens from the tail, the words appear one after another (beats: optional word-group
   moments, else a calm reading pace), `who` sits small above the text. */
SKINS.sc_bubble = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const text = String(S.text == null ? "" : S.text).trim(), who = S.who ? String(S.who).trim() : "";
  const thought = String(S.kind || "").toLowerCase() === "thought";
  const right = P.side !== "left";              // the part is right of the speaker: tail points left
  const wrap = (s, size, fam, w) => {
    const out = []; let c = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = c ? c + " " + wd : wd;
      if (c && UI.measure(nx, size, fam) > w) { out.push(c); c = wd; } else c = nx;
    }
    if (c) out.push(c);
    return out;
  };
  const W = 560, padX = thought ? 44 : 36, maxTxt = W - padX * 2;
  let size = 44;
  const fits = (z) => wrap(text, z, UI.F.bold, maxTxt).length <= (z > 32 ? 4 : 6) && !text.split(/\s+/).some((w) => UI.measure(w, z, UI.F.bold) > maxTxt);
  while (size > 26 && !fits(size)) size -= 2;
  let lines = wrap(text, size, UI.F.bold, maxTxt);
  if (lines.length > 6) {
    let l = lines.slice(5).join(" "); while (l.length > 1 && UI.measure(l + "…", size, UI.F.bold) > maxTxt) l = l.slice(0, -1).trimEnd();
    lines = [...lines.slice(0, 5), l + "…"];
  }
  if (!lines.length) lines = [""];
  const lh = Math.round(size * 1.22);
  let whoS = who; while (whoS.length > 1 && UI.measure(whoS.toUpperCase() + "…", 18, UI.F.bold, 0.14) > maxTxt) whoS = whoS.slice(0, -1).trimEnd();
  if (whoS !== who) whoS += "…";
  const whoH = who ? 36 : 0;
  const tw = Math.max(...lines.map((l) => UI.measure(l, size, UI.F.bold)), who ? UI.measure(whoS.toUpperCase(), 18, UI.F.bold, 0.14) : 0);
  const bw = Math.round(Math.min(W, Math.max(280, tw + padX * 2 + 4))), bh = Math.round((thought ? 36 : 30) * 2 + whoH + lines.length * lh);
  const tailH = thought ? 70 : 52, H = bh + tailH;
  const R = UI.room(W, H, null, "center"), G = R.g;
  const x0 = right ? 0 : W - bw;                // the bubble sits on the speaker's side of the room
  const box = UI.el({ left: x0 + "px", top: "0px", width: bw + "px", height: H + "px", filter: "drop-shadow(0 14px 28px rgba(0,0,0,.40)) drop-shadow(0 2px 4px rgba(0,0,0,.25))" }, G);
  const sv = K.svg("svg", { width: bw, height: H, viewBox: `0 0 ${bw} ${H}`, overflow: "visible" }, box);
  const g = K.svg("g", { transform: right ? "" : `translate(${bw} 0) scale(-1 1)` }, sv);
  const r = thought ? Math.min(bh / 2, 44) : 26;
  const style = { fill: T.surface, stroke: T.line, "stroke-width": 1.2 };
  let tip;
  if (thought) {
    K.svg("rect", Object.assign({ x: 0.5, y: 0.5, width: bw - 1, height: bh - 1, rx: r, ry: r }, style), g);
    [[52, bh + 22, 13], [24, bh + 54, 8]].forEach((c) => K.svg("circle", Object.assign({ cx: c[0], cy: c[1], r: c[2] }, style), g));
    tip = [24, bh + 54];
  } else {
    const a = 54, b = 104, tx = 10, ty = bh + tailH - 4;   // tail base on the bottom edge, tip toward the speaker
    const d = `M${r} 0.5H${bw - r}A${r - 0.5} ${r - 0.5} 0 0 1 ${bw - 0.5} ${r}V${bh - r}A${r - 0.5} ${r - 0.5} 0 0 1 ${bw - r} ${bh - 0.5}` +
      `H${b}L${tx} ${ty}L${a} ${bh - 0.5}H${r}A${r - 0.5} ${r - 0.5} 0 0 1 0.5 ${bh - r}V${r}A${r - 0.5} ${r - 0.5} 0 0 1 ${r} 0.5Z`;
    K.svg("path", Object.assign({ d, "stroke-linejoin": "round" }, style), g);
    tip = [tx, ty];
  }
  const ox = right ? tip[0] : bw - tip[0];
  box.style.transformOrigin = `${ox}px ${tip[1]}px`;
  const ty0 = (thought ? 36 : 30);
  const whoEl = who ? UI.label(box, whoS, padX, ty0 - 4, { size: 18, color: T.accent }) : null;
  /* words as spans so they can appear one by one */
  const words = [];
  lines.forEach((l, k) => {
    const row = UI.text(box, "", { left: padX + "px", top: (ty0 + whoH + k * lh) + "px", fontSize: size + "px", lineHeight: lh + "px" });
    l.split(" ").forEach((wd, j) => {
      const sp = document.createElement("span"); sp.textContent = (j ? " " : "") + wd; sp.style.display = "inline"; row.appendChild(sp); words.push(sp);
    });
  });

  /* choreography: the bubble opens from its tail, words follow at a reading pace */
  const open = t.inAt;
  tl.fromTo(box, { opacity: 0, scale: 0.9 }, { opacity: 1, scale: 1, duration: 0.55, ease: "expo.out", immediateRender: false }, open);
  tl.set(box, { opacity: 0 }, 0);
  if (whoEl) UI.enter(tl, whoEl, open + 0.1, "mask", { d: 0.45 });
  const n = words.length, w0 = open + 0.18;
  const b = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const span = Math.min(Math.max(0.3, n * 0.11), Math.max(0.3, t.exitAt - 0.8 - w0));
  words.forEach((sp, i) => {
    const at = b.length ? Math.min(t.exitAt - 0.6, Math.max(w0, b[Math.min(b.length - 1, Math.floor(i * b.length / n))] + (i % Math.max(1, Math.ceil(n / b.length))) * 0.06))
      : w0 + span * (n <= 1 ? 0 : i / (n - 1));
    tl.fromTo(sp, { opacity: 0 }, { opacity: 1, duration: 0.22, ease: "power1.out", immediateRender: false }, at);
    tl.set(sp, { opacity: 0 }, 0);
  });
  UI.drift(tl, G, open + 0.8, t.exitAt);
  UI.leave(tl, box);
};
