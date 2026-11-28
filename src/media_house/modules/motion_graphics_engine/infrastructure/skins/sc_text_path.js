/* sc_text_path: a line of type that flows along a gentle curve, leaving a short trail.
   Spec: {text, label?, beats?}
   text: the exact words (one line on the curve, fitted, best <= 8 words); label: small eyebrow.
   A hairline guide draws itself, the words stream in along it from the left (two fading echoes
   trail behind them) and settle; on exit they flow on and off the far end.  beats: [when the
   words should have settled]. */
SKINS.sc_text_path = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const text = (S.text == null ? "" : String(S.text)).trim().replace(/\s+/g, " ");
  const label = S.label ? String(S.label).trim().toUpperCase() : "";
  const W = 1690, H = 238, fam = UI.F.bold;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  /* the curve: a calm rise across the band (cubic), and the guide 0.3 em below it */
  const d = "M 40 196 C 520 214, 1020 120, 1650 78";
  const sv = K.svgBox(W, H, G, { left: "0px", top: "0px" });
  const uid = "tp" + Math.round((P.seed || 7) * 1000 + text.length);
  const path = K.svg("path", { id: uid, d, fill: "none", stroke: "none" }, sv.svg);
  const len = path.getTotalLength ? path.getTotalLength() : 1640;
  const size = UI.fitSize(text, len * 0.9, 88, 30, fam, 0.0);
  let shown = text;
  while (shown.length > 1 && UI.measure(shown + (shown === text ? "" : "…"), size, fam) > len * 0.94) shown = shown.slice(0, -1).trimEnd();
  if (shown !== text) shown += "…";
  const tw = UI.measure(shown, size, fam);
  const guide = K.svg("path", { d, fill: "none", stroke: "rgba(255,255,255,.5)", "stroke-width": 2, "stroke-linecap": "round",
    transform: `translate(0 ${Math.round(size * 0.3)})`, "stroke-dasharray": len, "stroke-dashoffset": len }, sv.svg);
  const dot = K.svg("circle", { r: 6, fill: T.accent, cx: 0, cy: 0, opacity: 0 }, sv.svg);
  const mk = (op, sh) => {
    const tx = K.svg("text", { "font-size": size, fill: T.ink, opacity: op, style: `font-family:${fam};letter-spacing:0;` + (sh ? "filter:drop-shadow(0 2px 10px rgba(0,0,0,.55));" : "") }, sv.svg);
    const tp = K.svg("textPath", { href: "#" + uid, startOffset: -tw }, tx);
    tp.textContent = shown;
    return { tx, tp };
  };
  const echo2 = mk(0.14, false), echo1 = mk(0.28, false), main = mk(1, true);
  let lab = null, bar = null;
  if (label) {
    bar = UI.el({ left: "40px", top: "18px", width: "28px", height: "3px", background: T.accent, transformOrigin: "0 50%" }, G);
    lab = UI.label(G, label, 80, 9, { size: 20, color: T.ink });
    lab.style.textShadow = "0 1px 12px rgba(0,0,0,.6)";
  }
  /* motion: offsets are tweened on proxies and written to the textPaths */
  const b = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const start = t.inAt + 0.1, settle = Math.min(Math.max(b.length ? b[0] : t.imp + 0.45, start + 0.7), t.exitAt - 0.6);
  const rest = 0;   // left-aligned on the curve
  const flow = (o, lag, fade) => {
    const st = { v: -tw };
    tl.fromTo(st, { v: -tw }, { v: rest, duration: settle - start, ease: "expo.out", immediateRender: false,
      onUpdate: () => o.tp.setAttribute("startOffset", st.v) }, start + lag);
    tl.set(st, { v: -tw, onComplete: () => o.tp.setAttribute("startOffset", -tw) }, 0);
    const out = { v: rest };
    tl.fromTo(out, { v: rest }, { v: len + 20, duration: t.ex + 0.1, ease: "power2.in", immediateRender: false,
      onUpdate: () => o.tp.setAttribute("startOffset", out.v) }, t.exitAt - 0.1 + lag * 0.5);
    if (fade) { tl.to(o.tx, { opacity: 0, duration: 0.5, ease: "power2.out" }, settle - 0.1 + lag); tl.set(o.tx, { opacity: fade }, 0); }
  };
  flow(echo2, 0.12, 0.14); flow(echo1, 0.06, 0.28); flow(main, 0, 0);
  tl.fromTo(guide, { attr: { "stroke-dashoffset": len } }, { attr: { "stroke-dashoffset": 0 }, duration: 0.9, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.set(guide, { attr: { "stroke-dashoffset": len } }, 0);
  /* the accent dot rides at the head of the words, then rests at the end of the line */
  const head = { v: 0 };
  const place = () => { const p = path.getPointAtLength(Math.max(0, Math.min(len, head.v))); dot.setAttribute("cx", p.x); dot.setAttribute("cy", p.y + size * 0.3); };
  tl.fromTo(head, { v: 0 }, { v: Math.min(len, rest + tw + 18), duration: settle - start, ease: "expo.out", immediateRender: false, onUpdate: place }, start);
  tl.set(head, { v: 0, onComplete: place }, 0);
  tl.fromTo(dot, { opacity: 0 }, { opacity: 1, duration: 0.2, immediateRender: false }, start);
  tl.set(dot, { opacity: 0 }, 0);
  if (lab) {
    tl.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, t.inAt);
    tl.set(bar, { scaleX: 0 }, 0);
    UI.enter(tl, lab, t.inAt + 0.06, "mask", { d: 0.5 });
  }
  [guide, dot, bar, lab].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt));
  tl.to(main.tx, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt + 0.02);
};
