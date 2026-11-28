/* sc_trans_burn: transition (film burn / light-leak flash). Spec: {cut?, from?: left|right}
   Warm light (the accent warmed with a touch of the red, never pure red) blooms in from one edge:
   soft glows grow and brighten into a near-white warm wash that hides the frame at `cut` (default:
   the middle), then the wash thins out toward the far edge.  The glows sit over the wash (depth).  Transparent at start and end. */
SKINS.sc_trans_burn = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const right = S.from === "right";
  const root = UI.full().g;
  const warm = `color-mix(in srgb, ${T.accent} 72%, ${T.red})`, hot = `color-mix(in srgb, ${T.accent} 35%, #fff)`;
  /* the wash: a warm-white sheet, brightest on the burn side, that hides the cut */
  const wash = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0,
    background: `radial-gradient(ellipse 120% 140% at ${right ? 100 : 0}% 55%, color-mix(in srgb, ${T.accent} 12%, #fff) 0%, ${hot} 45%, ${warm} 100%)` }, root);
  /* glows: [x, y, w, h, colour, peak opacity, lag] (x mirrored for from=right) */
  const G = [[-300, 120, 1500, 1100, warm, 0.85, 0], [200, -260, 1300, 900, hot, 0.8, 0.12], [-100, 520, 1200, 800, warm, 0.7, 0.2]];
  G.forEach(([x, y, w, h, c, peak, lag]) => {
    const g = UI.el({ left: (right ? 1920 - x - w : x) + "px", top: y + "px", width: w + "px", height: h + "px", borderRadius: "50%",
      background: `radial-gradient(closest-side, ${c}, transparent)`, opacity: 0, transformOrigin: right ? "100% 50%" : "0 50%" }, root);
    tl.fromTo(g, { opacity: 0, scale: 0.6, x: 0 }, { opacity: peak, scale: 1.6, x: right ? -260 : 260, duration: mid - lag * mid, ease: "power2.in", immediateRender: false }, lag * mid);
    tl.to(g, { opacity: 0, x: right ? -900 : 900, duration: end - mid, ease: "power2.out" }, mid);
    tl.set(g, { opacity: 0 }, 0);
  });
  tl.fromTo(wash, { opacity: 0 }, { opacity: 0.97, duration: mid * 0.55, ease: "power2.in", immediateRender: false }, mid * 0.45);
  tl.to(wash, { opacity: 0, duration: end - mid, ease: "power2.out" }, mid + 0.02);
  tl.set(wash, { opacity: 0 }, 0);
};
