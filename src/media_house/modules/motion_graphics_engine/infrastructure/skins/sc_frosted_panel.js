/* sc_frosted_panel: a translucent frosted-glass panel beside the speaker, used with restraint.
   Spec: {title, eyebrow?, lines?: [..], beats?}
   A lighter glass than the standard panel (tinted, top highlight, fine edge) with a darkened core
   that keeps the type legible on any picture; one soft sheen crosses it on the impact.  The title
   wraps to two lines; lines (up to 5, two lines each) build on their beats with an accent dot.
   Note: the frame is composited after rendering, so the glass tints but does not blur the video. */
SKINS.sc_frosted_panel = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const title = String(S.title == null ? "" : S.title).trim();
  const eyebrow = S.eyebrow != null ? String(S.eyebrow).trim() : "";
  const items = (Array.isArray(S.lines) ? S.lines : []).map((s) => String(s == null ? "" : s).trim()).filter(Boolean).slice(0, 5);
  const wrap = (s, size, fam, w, max) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    const cut = out.length > max; out.length = Math.min(out.length, max);
    return out.map((l, i) => { let x = l + (cut && i === out.length - 1 ? "…" : "");
      while (x.length > 1 && UI.measure(x, size, fam) > w) x = x.slice(0, -2) + "…"; return x; });
  };

  const W = 560, pad = 36, iw = W - pad * 2;
  const tSize = UI.measure(title, 44, UI.F.bold) <= iw * 2 ? 44 : 36, tLh = Math.round(tSize * 1.16);
  const tLines = wrap(title, tSize, UI.F.bold, iw, 2);
  const lSize = 24, lLh = 33, lw = iw - 26;
  const lay = items.map((s) => wrap(s, lSize, UI.F.regular, lw, 2));
  let y = pad + (eyebrow ? 38 : 0);
  const tY = y; y += tLines.length * tLh;
  const lY = y + (lay.length ? 24 : 0);
  y = lY + lay.reduce((a, ls) => a + ls.length * lLh + 14, 0) - (lay.length ? 14 : 0);
  const H = y + pad;
  const R = UI.room(W, H), G = R.g;
  /* glass: dark core (legibility), light tint gradient, top highlight, fine bright edge */
  const glass = UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", borderRadius: T.r.xl + "px", overflow: "hidden",
    boxShadow: T.shadowSoft, backdropFilter: "blur(18px)" }, G);
  UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", background: T.surface, opacity: 0.62 }, glass);
  UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", background: `linear-gradient(155deg, ${T.line} 0%, ${T.raised} 45%, rgba(255,255,255,0) 100%)` }, glass);
  UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", borderRadius: T.r.xl + "px", boxSizing: "border-box", border: `1px solid ${T.ink4}`,
    boxShadow: `inset 0 1px 0 ${T.ink3}` }, glass);
  const sheen = UI.el({ left: "-260px", top: "-40px", width: "200px", height: (H + 80) + "px", transform: "rotate(14deg)", opacity: 0,
    background: "linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,.10), rgba(255,255,255,0))" }, glass);
  let eyeEl = null;
  if (eyebrow) eyeEl = UI.label(glass, wrap(eyebrow.toUpperCase(), 18, UI.F.bold, iw, 1)[0], pad, pad, { size: 18, color: T.accent });
  const tEls = tLines.map((l, i) => UI.text(glass, l, { left: pad + "px", top: (tY + i * tLh) + "px", fontSize: tSize + "px", lineHeight: tLh + "px", letterSpacing: "-0.01em" }));
  let ly = lY;
  const lEls = lay.map((ls) => {
    const g = UI.el({ left: pad + "px", top: ly + "px", width: iw + "px", height: (ls.length * lLh) + "px" }, glass);
    UI.el({ left: "0px", top: (lLh / 2 - 4) + "px", width: "8px", height: "8px", borderRadius: "50%", background: T.accent }, g);
    ls.forEach((l, i) => UI.text(g, l, { left: "26px", top: (i * lLh) + "px", lineHeight: lLh + "px", fontSize: lSize + "px", fontFamily: UI.F.regular, color: T.ink2 }));
    ly += ls.length * lLh + 14;
    return g;
  });

  /* choreography: the glass fades up from a soft scale, type follows, lines on their beats */
  tl.fromTo(glass, { opacity: 0, scale: 0.97, y: 14 }, { opacity: 1, scale: 1, y: 0, duration: 0.65, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.set(glass, { opacity: 0 }, 0);
  if (eyeEl) UI.enter(tl, eyeEl, t.inAt + 0.1, "mask", { d: 0.5 });
  tEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.16 + i * 0.08, "maskUp", { d: 0.55 }));
  tl.fromTo(sheen, { opacity: 1, x: 0 }, { opacity: 1, x: W + 320, duration: 1.1, ease: "power2.inOut", immediateRender: false }, t.imp);
  tl.set(sheen, { opacity: 0 }, 0);
  const bt = UI.beats(lEls.length, t.imp + 0.15, t.exitAt - 0.6);
  lEls.forEach((e, i) => UI.enter(tl, e, bt[i], "rise", { d: 0.45, dy: 10 }));
  UI.drift(tl, G, t.imp + 0.5, t.exitAt);
  UI.leave(tl, glass);
};
