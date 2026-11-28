/* sc_pen_reveal: a line that writes itself low in the frame, then a pen stroke marks a word.
   Spec: {text, emphasis?, eyebrow?, beats?}
   The line (one or two measured lines, Poppins) is uncovered left to right behind a pen nib (an
   accent point riding the writing edge), as if written in one stroke; then a smooth accent stroke
   draws under the `emphasis` word (or the whole last line).  A soft shadow field keeps it legible,
   no box.  beats[0]: when the writing starts, beats[1]: when the stroke draws. */
SKINS.sc_pen_reveal = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const text = String(S.text == null ? "" : S.text).trim().replace(/\s+/g, " ");
  const eyebrow = S.eyebrow != null && String(S.eyebrow).trim() ? String(S.eyebrow).trim().toUpperCase() : "";
  const W = 1690, H = 238, inner = W - 64;
  const G = UI.room(W, H, "left", "bottom").g;
  const words = text.split(" ").filter(Boolean);
  const eyeH = eyebrow ? 36 : 0;
  let size = UI.fitSize(text, inner, 84, 36, UI.F.bold), lines = [text];
  if (size < 60 && words.length > 1) {
    let best = null;
    for (let k = 1; k < words.length; k++) {
      const a = words.slice(0, k).join(" "), b = words.slice(k).join(" ");
      const sz = Math.min(UI.fitSize(a, inner, 72, 30, UI.F.bold), UI.fitSize(b, inner, 72, 30, UI.F.bold), Math.floor((H - eyeH - 30) / 2 / 1.14));
      if (!best || sz > best.sz) best = { sz, lines: [a, b] };
    }
    if (best.sz > size) { size = best.sz; lines = best.lines; }
  }
  const lh = Math.round(size * 1.14), top0 = H - eyeH - lines.length * lh - 22;
  const lw = lines.map((l) => Math.min(inner, UI.measure(l, size, UI.F.bold)));
  const maxW = Math.max(...lw, eyebrow ? UI.measure(eyebrow, 22, UI.F.bold, 0.16) + 40 : 0);
  const shadow = "0 2px 20px rgba(0,0,0,.45), 0 1px 3px rgba(0,0,0,.35)";
  UI.el({ left: "-80px", top: (top0 - 40) + "px", width: (maxW + 300) + "px", height: (eyeH + lines.length * lh + 100) + "px",
    background: "radial-gradient(closest-side, rgba(0,0,0,.42), rgba(0,0,0,.18) 60%, rgba(0,0,0,0))" }, G);
  const all = [];
  let eye = null;
  if (eyebrow) {
    eye = UI.text(G, eyebrow, { left: "32px", top: top0 + "px", fontSize: "22px", letterSpacing: "0.16em", color: T.ink2, lineHeight: "24px", textShadow: shadow });
    all.push(eye);
  }
  const ly = top0 + eyeH;
  const lineEls = lines.map((l, i) => {
    const e = UI.text(G, l, { left: "32px", top: (ly + i * lh) + "px", fontSize: size + "px", lineHeight: lh + "px", letterSpacing: "-0.01em", textShadow: shadow,
      width: inner + "px", overflow: "hidden", textOverflow: "ellipsis" });
    all.push(e); return e;
  });
  const nib = UI.el({ left: "0px", top: "0px", width: "14px", height: "14px", borderRadius: "50%", background: T.accent, boxShadow: `0 0 16px ${T.accent}AA`, opacity: 0 }, G);
  all.push(nib);
  /* the stroke under the emphasis word (fallback: the last line) */
  const norm = (s) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
  let sl = lines.length - 1, sx = 32, sw = lw[sl];
  if (S.emphasis != null && String(S.emphasis).trim()) {
    const want = norm(String(S.emphasis));
    lines.forEach((l, i) => {
      const ws = l.split(" "); let x = 32;
      ws.forEach((w) => { if (norm(w) === want) { sl = i; sx = x; sw = UI.measure(w, size, UI.F.bold); } x += UI.measure(w + " ", size, UI.F.bold); });
    });
  }
  const sy = ly + sl * lh + lh * 0.98, sv = K.svgBox(sw + 40, 40, G, { left: (sx - 16) + "px", top: (sy - 16) + "px" });
  const path = K.svg("path", { d: `M8 ${22} C ${sw * 0.3} 12, ${sw * 0.7} 26, ${sw + 24} 14`, fill: "none", stroke: T.accent, "stroke-width": Math.max(5, size * 0.09),
    "stroke-linecap": "round" }, sv.svg);
  all.push(sv.box);
  const plen = sw * 1.2 + 60;
  path.setAttribute("stroke-dasharray", plen); path.setAttribute("stroke-dashoffset", plen);

  /* choreography: write each line behind the nib, then the stroke */
  const bt = UI.beats(2, t.inAt, t.exitAt - 0.6);
  const w0 = (S.beats || []).length ? bt[0] : t.inAt;
  const total = Math.min(Math.max(0.6, text.length * 0.045), Math.max(0.6, t.exitAt - w0 - 1.2));
  if (eye) UI.enter(tl, eye, Math.max(0, w0 - 0.2), "rise", { d: 0.45, dy: 8 });
  let at = w0;
  tl.set(nib, { opacity: 0 }, 0);
  lineEls.forEach((e, i) => {
    const d = total * (lw[i] / lw.reduce((a, b) => a + b, 0));
    tl.set(e, { clipPath: "inset(-20% 100% -20% 0)" }, 0);
    tl.to(e, { clipPath: "inset(-20% 0% -20% 0)", duration: d, ease: "power1.inOut" }, at);
    const ny = ly + i * lh + lh * 0.72;
    tl.set(nib, { x: 26, y: ny, opacity: 1 }, at);
    tl.to(nib, { x: 26 + lw[i], duration: d, ease: "power1.inOut" }, at);
    at += d + 0.05;
  });
  tl.to(nib, { opacity: 0, duration: 0.2, ease: "power2.in" }, at);
  const sAt = (S.beats || []).length > 1 ? Math.max(bt[1], at) : at + 0.15;
  tl.to(path, { attr: { "stroke-dashoffset": 0 }, duration: 0.5, ease: "power2.inOut" }, sAt);
  all.forEach((e) => { if (e !== nib) UI.leave(tl, e); });
};
