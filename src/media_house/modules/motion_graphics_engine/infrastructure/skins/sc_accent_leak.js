/* sc_accent_leak: transparent accent layer over the footage. Spec: {from?: left|right, beats?}
   A warm light leak: two large soft glows (the accent warmed with a touch of the red, and a
   pale gold) enter from one edge and drift slowly across the upper frame; a thin anamorphic
   streak rides high along the top (clear of faces) and flares once on the beat (default: the impact).  No ground; the
   footage stays visible.  Fades in on the entry, out at the exit. */
SKINS.sc_accent_leak = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.45);
  const right = S.from === "right", dir = right ? -1 : 1;
  const root = UI.full().g;
  const layer = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0 }, root);
  const warm = `color-mix(in srgb, ${T.accent} 70%, ${T.red})`, gold = `color-mix(in srgb, ${T.accent} 45%, #fff)`;
  const X = (x, w) => (right ? 1920 - x - w : x);
  const g1 = UI.el({ left: X(-620, 1400) + "px", top: "-380px", width: "1400px", height: "1100px", borderRadius: "50%",
    background: `radial-gradient(closest-side, ${warm}, transparent)`, opacity: 0.5 }, layer);
  const g2 = UI.el({ left: X(-240, 900) + "px", top: "-120px", width: "900px", height: "640px", borderRadius: "50%",
    background: `radial-gradient(closest-side, ${gold}, transparent)`, opacity: 0.42 }, layer);
  /* the streak: a thin horizontal line of light with a soft halo */
  const streak = UI.el({ left: X(-200, 1300) + "px", top: "112px", width: "1300px", height: "3px",
    background: `linear-gradient(90deg, transparent, ${gold} 30%, #fff 50%, ${gold} 70%, transparent)`, opacity: 0.35,
    boxShadow: `0 0 18px 4px color-mix(in srgb, ${T.accent} 30%, transparent)` }, layer);
  tl.fromTo(layer, { opacity: 0 }, { opacity: 1, duration: 0.7, ease: "power2.out", immediateRender: false }, t.inAt);
  /* slow drift across the hold */
  const span = t.d - t.inAt;
  tl.fromTo(g1, { x: 0 }, { x: dir * 760, duration: span, ease: "sine.inOut", immediateRender: false }, t.inAt);
  tl.fromTo(g2, { x: 0, y: 0 }, { x: dir * 1100, y: 60, duration: span, ease: "sine.inOut", immediateRender: false }, t.inAt);
  tl.fromTo(streak, { x: 0 }, { x: dir * 900, duration: span, ease: "sine.inOut", immediateRender: false }, t.inAt);
  /* the flare: streak and the small glow brighten once, then settle */
  const at = UI.beats(1, Math.max(t.imp, t.inAt + 0.3), t.exitAt - 0.6)[0];
  tl.to(streak, { opacity: 0.85, scaleY: 1.6, duration: 0.22, ease: "power2.out" }, at);
  tl.to(streak, { opacity: 0.35, scaleY: 1, duration: 0.8, ease: "power2.inOut" }, at + 0.22);
  tl.to(g2, { opacity: 0.62, duration: 0.22, ease: "power2.out" }, at);
  tl.to(g2, { opacity: 0.42, duration: 0.8, ease: "power2.inOut" }, at + 0.22);
  tl.to(layer, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
